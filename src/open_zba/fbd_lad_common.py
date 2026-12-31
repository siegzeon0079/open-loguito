"""Shared ladder expressions and block formatting helpers."""

from __future__ import annotations

from collections import deque
from dataclasses import dataclass, field

from open_zba.model import BlockNode, ConnectionEdge, Diagram, rtf_to_plain_text

SOURCE_ONLY_OPCODES: frozenset[str] = frozenset(
    {
        "I",
        "AI",
        "NI",
        "NAI",
        "CLOCK",
        "HI",
        "LO",
        "KEY",
        "TD_KEY",
        "CKEY",
        "ANALOG_CONTACT",
        "UDF_IN",
    }
)

COIL_OPCODES: frozenset[str] = frozenset(
    {"Q", "M", "X", "NQ", "AQ", "NAQ", "AM", "COIL", "ANALOG_COIL", "UDF_OUT"}
)

KOP_OPCODES: frozenset[str] = frozenset(
    {"POWER_RAIL", "CONTACT", "NC_CONTACT", "COIL", "ANALOG_COIL", "ANALOG_CONTACT"}
)

PURE_GATE_OPCODES: frozenset[str] = frozenset(
    {"AND", "AND&", "OR", "NOT", "NOR", "NAND", "NAND&"}
)

MAX_INLINE_DEPTH = 3

_IO_ADDR_OPCODES: frozenset[str] = frozenset(
    {"I", "Q", "M", "AI", "AQ", "AM", "NI", "NQ", "NAI", "NAQ", "X", "KEY", "TD_KEY", "CKEY"}
)

@dataclass(frozen=True, slots=True)
class ContactTerm:
    """A single NO or NC contact referencing a block/bit operand."""

    block_id: str
    label: str
    opcode: str
    negated: bool = False

@dataclass(frozen=True, slots=True)
class LadExpr:
    """Recursive boolean contact expression for an IEC LAD rung."""

    kind: str  # "contact" | "series" | "parallel" | "true"
    contact: ContactTerm | None = None
    children: tuple[LadExpr, ...] = ()

@dataclass(frozen=True, slots=True)
class LadNetwork:
    """A single numbered IEC 61131-3 Ladder network."""

    number: int
    title: str
    target_id: str
    target_opcode: str
    target_name: str
    target_comment: str
    target_kind: str  # "coil" | "fb"
    param_badge: str = ""
    expr: LadExpr | None = None
    extra_pins: tuple[tuple[str, LadExpr], ...] = field(default_factory=tuple)
    primary_pin: str = "EN"

def _safe_scalar(val: object) -> str:
    if isinstance(val, (str, int, float, bool)):
        return str(val)
    return ""

def format_params_badge(blk: BlockNode) -> str:
    """Format compact inline badge from ``blk.params`` (scalar-only)."""
    p = blk.params or {}
    op = (blk.opcode or "").upper()
    if op in ("CTUD", "CTU") and ("on" in p or "off" in p):
        on_v = p.get("on")
        off_v = p.get("off")
        if on_v is not None and off_v not in (None, 0, on_v):
            return f"ON={on_v} OFF={off_v}"
        if on_v is not None:
            return f"ON={on_v}"
    if op in ("AMPLIFIER", "AAMP") and ("gain" in p or "offset" in p):
        g = p.get("gain", 1.0)
        o = p.get("offset", 0)
        base = f"G={float(g):.2f} O={o}" if isinstance(g, (int, float)) else f"G={g} O={o}"
        s = p.get("sensor")
        return f"{base} {s}" if s else base
    if op == "PI" and any(k in p for k in ("sp", "kc", "ti")):
        parts = []
        if "sp" in p:
            parts.append(f"SP={p['sp']}")
        if "kc" in p:
            parts.append(f"KC={p['kc']}")
        if "ti" in p:
            parts.append(f"TI={p['ti']}")
        return " ".join(parts)
    if op == "ATHR" and ("on" in p or "off" in p):
        parts = []
        if "on" in p:
            parts.append(f"ON={p['on']}")
        if "off" in p:
            parts.append(f"OFF={p['off']}")
        return " ".join(parts)
    if op == "ACMP" and ("on" in p or "off" in p):
        parts = []
        if "on" in p:
            parts.append(f"ΔON={p['on']}")
        if "off" in p:
            parts.append(f"ΔOFF={p['off']}")
        return " ".join(parts)
    if op == "AMUX":
        vals = [str(p[f"v{i}"]) for i in range(1, 5) if f"v{i}" in p]
        if vals:
            return f"V={','.join(vals)}"
    if op == "AMATH" and "formula" in p:
        return str(p["formula"])
    if op in ("TON", "TOF", "TONR", "TON/TOF", "TP") and "time" in p:
        return f"T={p['time']}"
    if op == "MSG" and any(k in p for k in ("msg", "prio", "ack")):
        parts = []
        if "msg" in p:
            parts.append(f"MSG#{p['msg']}")
        if "prio" in p:
            parts.append(f"P{p['prio']}")
        if p.get("ack") is True:
            parts.append("ACK")
        return " ".join(parts)
    if op == "CLOCK":
        cams = [str(v) for k, v in p.items() if k.startswith("cam") and v]
        if cams:
            return f"{cams[0]} +{len(cams) - 1}" if len(cams) > 1 else cams[0]
    return ""

def _param_badge(diagram: Diagram, blk: BlockNode) -> str:
    p_badge = format_params_badge(blk)
    if p_badge:
        return p_badge[:24]
    for t in diagram.timers:
        if t.block_id and t.block_id == blk.id:
            s = _safe_scalar(t.param_time)
            return f"T={s[:12]}" if s else ""
    for c in diagram.counters:
        if c.block_id and c.block_id == blk.id:
            if c.on_threshold not in (None, ""):
                on_s = _safe_scalar(c.on_threshold)
                off_s = _safe_scalar(c.off_threshold)
                if off_s and off_s != "0" and off_s != on_s:
                    return f"ON={on_s[:6]} OFF={off_s[:6]}"
                return f"ON={on_s[:10]}"
            s = _safe_scalar(c.count)
            return f"C={s[:12]}" if s else ""
    for p in diagram.pids:
        if p.block_id and p.block_id == blk.id:
            s = _safe_scalar(p.setpoint)
            return f"SP={s[:12]}" if s else ""
    for m in diagram.messages:
        if m.block_id and m.block_id == blk.id:
            plain = rtf_to_plain_text(m.message_line_rtf).strip()
            return plain[:24] if plain else f"MSG#{_safe_scalar(m.text_id)}"
    return ""

def _contact_label(blk: BlockNode) -> str:
    if blk.name and blk.name != blk.id:
        if (blk.opcode or "").upper() in _IO_ADDR_OPCODES:
            return f"{blk.id} · {blk.name}"
        return blk.name
    return blk.id

def _dedupe_edges(connections: list[ConnectionEdge]) -> list[ConnectionEdge]:
    """Deduplicate logical edges by ``(src, dst, dst_pin, negate)``."""
    seen: set[tuple[str, str, str, bool]] = set()
    out: list[ConnectionEdge] = []
    for c in connections:
        if not c.source_block or not c.target_block:
            continue
        if c.source_block == c.target_block:
            continue
        key = (c.source_block, c.target_block, c.target_pin, bool(c.negate))
        if key in seen:
            continue
        seen.add(key)
        out.append(c)
    return out

def _topo_order(blocks: list[BlockNode], edges: list[ConnectionEdge]) -> list[BlockNode]:
    """Return blocks in Kahn topological order, breaking cycles stably."""
    by_id = {b.id: b for b in blocks}
    indeg: dict[str, int] = {b.id: 0 for b in blocks}
    adj: dict[str, list[str]] = {b.id: [] for b in blocks}
    for e in edges:
        if e.source_block in by_id and e.target_block in by_id:
            adj[e.source_block].append(e.target_block)
            indeg[e.target_block] += 1

    queue = deque(b.id for b in blocks if indeg[b.id] == 0)
    ordered_ids: list[str] = []
    visited: set[str] = set()
    while queue:
        uid = queue.popleft()
        if uid in visited:
            continue
        visited.add(uid)
        ordered_ids.append(uid)
        for vid in adj.get(uid, ()):
            indeg[vid] -= 1
            if indeg[vid] == 0:
                queue.append(vid)

    # Append any remaining nodes belonging to feedback cycles in stable order
    for b in blocks:
        if b.id not in visited:
            ordered_ids.append(b.id)
    return [by_id[bid] for bid in ordered_ids]

def _primary_pin_name(opcode: str) -> str:
    op = (opcode or "").upper()
    if op in ("TON", "TOF", "TON/TOF", "TONR", "TP", "WIPE", "STAIR", "APULSE", "SPULSE"):
        return "IN"
    if op in ("RS", "PULSE"):
        return "S"
    if op in ("CTU", "CTUD"):
        return "CU"
    if op in ("R_TRIG", "F_TRIG", "AND_EDGE", "NAND_EDGE"):
        return "CLK"
    return "EN"

def _pin_display_name(opcode: str, raw_pin: str, idx: int) -> str:
    clean = (raw_pin or "").strip()
    if clean and clean.isalpha() and len(clean) <= 6:
        return clean
    if opcode == "RS":
        return ("S", "R")[idx] if idx < 2 else f"IN{idx + 1}"
    if opcode in ("TON", "TOF", "TON/TOF", "TONR", "TP"):
        return ("Trg", "R", "T")[idx] if idx < 3 else f"IN{idx + 1}"
    if opcode in ("CTU", "CTUD"):
        return ("R", "Cnt", "Dir")[idx] if idx < 3 else f"IN{idx + 1}"
    if opcode == "MSG":
        return "EN" if idx == 0 else f"IN{idx + 1}"
    if idx == 0:
        return "EN"
    return f"IN{idx + 1}"

def _build_contact(blk: BlockNode, negated: bool) -> LadExpr:
    return LadExpr(
        kind="contact",
        contact=ContactTerm(
            block_id=blk.id,
            label=_contact_label(blk),
            opcode=blk.opcode,
            negated=negated,
        ),
    )
