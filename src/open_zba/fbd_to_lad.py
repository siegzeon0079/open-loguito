"""Clean-room LOGO! FBD to IEC 61131-3 LAD network translator."""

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


_IO_ADDR_OPCODES: frozenset[str] = frozenset(
    {"I", "Q", "M", "AI", "AQ", "AM", "NI", "NQ", "NAI", "NAQ", "X", "KEY", "TD_KEY", "CKEY"}
)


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


def _lower_kop_to_lad(diagram: Diagram) -> list[LadNetwork]:
    """Lower a native KOP (``.lld``) diagram into numbered IEC 61131-3 LAD networks."""
    by_id = {b.id: b for b in diagram.blocks}
    edges = _dedupe_edges(diagram.connections)
    incoming: dict[str, list[ConnectionEdge]] = {}
    for e in edges:
        if e.source_block in by_id and e.target_block in by_id:
            incoming.setdefault(e.target_block, []).append(e)

    def _combine(exprs: list[LadExpr], kind: str) -> LadExpr | None:
        flat = [ex for ex in exprs if ex.kind != "true"]
        if not flat:
            return LadExpr(kind="true") if exprs else None
        if len(flat) == 1:
            return flat[0]
        return LadExpr(kind=kind, children=tuple(flat))

    def walk_expr(block_id: str, visiting: frozenset[str], depth: int = 0) -> LadExpr | None:
        if block_id in visiting or depth > 16 or block_id not in by_id:
            return None
        blk = by_id[block_id]
        if blk.opcode == "POWER_RAIL":
            return LadExpr(kind="true")
        if blk.opcode in ("CONTACT", "NC_CONTACT", "ANALOG_CONTACT"):
            contact = _build_contact(blk, blk.opcode == "NC_CONTACT")
            ins = incoming.get(block_id, [])
            if not ins:
                return contact
            up_exprs = [
                ex
                for ie in ins
                if (ex := walk_expr(ie.source_block, visiting | {block_id}, depth + 1)) is not None
            ]
            if not up_exprs:
                return contact
            up = _combine(up_exprs, "parallel")
            if up is None or up.kind == "true":
                return contact
            if up.kind == "series":
                return LadExpr(kind="series", children=(*up.children, contact))
            return LadExpr(kind="series", children=(up, contact))
        return _build_contact(blk, False)

    networks: list[LadNetwork] = []
    for blk in diagram.blocks:
        if blk.opcode in ("POWER_RAIL", "CONTACT", "NC_CONTACT", "ANALOG_CONTACT") or blk.opcode in SOURCE_ONLY_OPCODES:
            continue
        ins = incoming.get(blk.id, [])
        is_coil = blk.opcode in COIL_OPCODES
        if not ins and is_coil:
            continue
        if not ins and not is_coil:
            continue
        badge = _param_badge(diagram, blk)
        if is_coil:
            up_exprs = [
                ex
                for ie in ins
                if (ex := walk_expr(ie.source_block, frozenset({blk.id}))) is not None
            ]
            primary = _combine(up_exprs, "parallel") or LadExpr(kind="true")
            extra_pins: tuple[tuple[str, LadExpr], ...] = ()
        else:
            p0 = walk_expr(ins[0].source_block, frozenset({blk.id})) or _build_contact(by_id[ins[0].source_block], bool(ins[0].negate))
            primary = p0
            pins: list[tuple[str, LadExpr]] = []
            for idx, ie in enumerate(ins[1:], start=1):
                pname = _pin_display_name(blk.opcode, ie.target_pin, idx)
                pe = walk_expr(ie.source_block, frozenset({blk.id})) or _build_contact(by_id[ie.source_block], bool(ie.negate))
                pins.append((pname, pe))
            extra_pins = tuple(pins)

        target_label = blk.name if blk.name and blk.name != blk.id else blk.id
        title_op = blk.opcode or "BLK"
        title = f"Network {len(networks) + 1}: {target_label} ({title_op})"
        networks.append(
            LadNetwork(
                number=len(networks) + 1,
                title=title,
                target_id=blk.id,
                target_opcode=title_op,
                target_name=blk.name or blk.id,
                target_comment=blk.comment,
                target_kind="coil" if is_coil else "fb",
                param_badge=badge,
                expr=primary,
                extra_pins=extra_pins,
                primary_pin=(
                    ins[0].target_pin.strip()
                    if ins and title_op.upper() in ("CTU", "CTUD") and ins[0].target_pin.strip()
                    else _primary_pin_name(title_op)
                ),
            )
        )
    return networks


def translate_fbd_to_lad(diagram: Diagram) -> list[LadNetwork]:
    """Lower any cleartext LOGO! FBD/KOP ``Diagram`` into IEC 61131-3 LAD networks.

    - Native KOP (``.lld``) diagrams containing ``POWER_RAIL`` / ``CONTACT`` /
      ``NC_CONTACT`` / ``COIL`` route directly through ``_lower_kop_to_lad()``.
    - Source-only blocks (``I``, ``AI``, ``CLOCK``, ``HI``, ``LO``) are never coils.
    - Cut connectors are visual-only and never block translation.
    - Feedback cycles break cleanly by referencing the target block bit as a contact.
    - Single-fanout pure gates (``AND``, ``OR``, ``NOT``, ``NOR``, ``NAND``) inline up
      to ``MAX_INLINE_DEPTH``; multi-fanout gates and ``XOR`` emit intermediate coils.
    """
    if not diagram.blocks:
        return []
    if any(b.opcode in KOP_OPCODES for b in diagram.blocks):
        return _lower_kop_to_lad(diagram)

    by_id = {b.id: b for b in diagram.blocks}
    edges = _dedupe_edges(diagram.connections)

    incoming: dict[str, list[ConnectionEdge]] = {}
    outgoing_count: dict[str, int] = {}
    for e in edges:
        if e.source_block not in by_id or e.target_block not in by_id:
            continue
        incoming.setdefault(e.target_block, []).append(e)
        outgoing_count[e.source_block] = outgoing_count.get(e.source_block, 0) + 1

    # Decide which pure gates get inlined into their single consumer
    inlined_ids: set[str] = set()
    for blk in diagram.blocks:
        if blk.opcode in PURE_GATE_OPCODES and outgoing_count.get(blk.id, 0) == 1:
            ins = incoming.get(blk.id, [])
            if ins:
                inlined_ids.add(blk.id)

    def expr_for_edge(edge: ConnectionEdge, depth: int, visiting: frozenset[str]) -> LadExpr:
        src = by_id[edge.source_block]
        neg = bool(edge.negate)
        if src.id in visiting or depth >= MAX_INLINE_DEPTH or src.id not in inlined_ids:
            return _build_contact(src, neg)

        ins = incoming.get(src.id, [])
        if not ins:
            return _build_contact(src, neg)

        next_vis = visiting | {src.id}
        op = src.opcode

        if op == "NOT" and len(ins) == 1:
            inner_e = ins[0]
            # Fold double negation cleanly when inner is a simple contact
            inner = expr_for_edge(inner_e, depth + 1, next_vis)
            if inner.kind == "contact" and inner.contact is not None:
                c = inner.contact
                return LadExpr(
                    kind="contact",
                    contact=ContactTerm(
                        block_id=c.block_id,
                        label=c.label,
                        opcode=c.opcode,
                        negated=(not c.negated) != neg,
                    ),
                )
            return _build_contact(src, neg)

        if op in ("AND", "AND&", "AND_EDGE") and not neg:
            children = tuple(expr_for_edge(ie, depth + 1, next_vis) for ie in ins)
            return children[0] if len(children) == 1 else LadExpr(kind="series", children=children)

        if op == "OR" and not neg:
            children = tuple(expr_for_edge(ie, depth + 1, next_vis) for ie in ins)
            return children[0] if len(children) == 1 else LadExpr(kind="parallel", children=children)

        # De Morgan lowering for NOR -> series of NC contacts, NAND -> parallel NC contacts
        if op == "NOR" and not neg:
            children = tuple(
                _negate_contact_or_ref(ie, by_id, expr_for_edge, depth + 1, next_vis)
                for ie in ins
            )
            return children[0] if len(children) == 1 else LadExpr(kind="series", children=children)

        if op in ("NAND", "NAND&", "NAND_EDGE") and not neg:
            children = tuple(
                _negate_contact_or_ref(ie, by_id, expr_for_edge, depth + 1, next_vis)
                for ie in ins
            )
            return children[0] if len(children) == 1 else LadExpr(kind="parallel", children=children)

        return _build_contact(src, neg)

    def _negate_contact_or_ref(
        ie: ConnectionEdge,
        lookup: dict[str, BlockNode],
        fn,
        depth: int,
        visiting: frozenset[str],
    ) -> LadExpr:
        sub = fn(ie, depth, visiting)
        if sub.kind == "contact" and sub.contact is not None:
            c = sub.contact
            return LadExpr(
                kind="contact",
                contact=ContactTerm(
                    block_id=c.block_id,
                    label=c.label,
                    opcode=c.opcode,
                    negated=not c.negated,
                ),
            )
        return _build_contact(lookup[ie.source_block], not bool(ie.negate))

    ordered = _topo_order(diagram.blocks, edges)
    networks: list[LadNetwork] = []
    for blk in ordered:
        # Inputs & constant sources never become coils or output networks
        if blk.opcode in SOURCE_ONLY_OPCODES:
            continue
        # Single-fanout pure gates were inlined into their consumer
        if blk.id in inlined_ids:
            continue

        ins = incoming.get(blk.id, [])
        if not ins and blk.opcode in COIL_OPCODES:
            continue
        if not ins and blk.opcode not in COIL_OPCODES:
            # Skip disconnected non-coil internal nodes
            continue
        if not ins and blk.opcode in ("M", "AM"):
            # Suppress 0-wire M/AM coils in LAD (matching ST)
            continue

        op_upper = (blk.opcode or "").upper()
        if op_upper in ("AND_EDGE", "NAND_EDGE"):
            target_opcode = "R_TRIG" if op_upper == "AND_EDGE" else "F_TRIG"
            target_kind = "fb"
            is_coil = False
        else:
            target_opcode = blk.opcode or "BLK"
            is_coil = blk.opcode in COIL_OPCODES or blk.opcode in PURE_GATE_OPCODES or blk.opcode == "XOR"
            target_kind = "coil" if is_coil else "fb"
        badge = _param_badge(diagram, blk)

        if not ins:
            primary_expr: LadExpr | None = LadExpr(kind="true")
            extra_pins: tuple[tuple[str, LadExpr], ...] = ()
        elif op_upper == "AND_EDGE":
            primary_expr = (
                expr_for_edge(ins[0], 0, frozenset({blk.id}))
                if len(ins) == 1
                else LadExpr(
                    kind="series",
                    children=tuple(expr_for_edge(ie, 0, frozenset({blk.id})) for ie in ins),
                )
            )
            extra_pins = ()
        elif op_upper == "NAND_EDGE":
            primary_expr = (
                _negate_contact_or_ref(ins[0], by_id, expr_for_edge, 0, frozenset({blk.id}))
                if len(ins) == 1
                else LadExpr(
                    kind="parallel",
                    children=tuple(
                        _negate_contact_or_ref(ie, by_id, expr_for_edge, 0, frozenset({blk.id}))
                        for ie in ins
                    ),
                )
            )
            extra_pins = ()
        elif is_coil:
            if len(ins) == 1:
                primary_expr = expr_for_edge(ins[0], 0, frozenset({blk.id}))
            elif blk.opcode == "OR":
                primary_expr = LadExpr(
                    kind="parallel",
                    children=tuple(expr_for_edge(ie, 0, frozenset({blk.id})) for ie in ins),
                )
            elif blk.opcode == "NOR":
                primary_expr = LadExpr(
                    kind="series",
                    children=tuple(
                        _negate_contact_or_ref(ie, by_id, expr_for_edge, 0, frozenset({blk.id}))
                        for ie in ins
                    ),
                )
            elif blk.opcode in ("NAND", "NAND&", "NAND_EDGE"):
                primary_expr = LadExpr(
                    kind="parallel",
                    children=tuple(
                        _negate_contact_or_ref(ie, by_id, expr_for_edge, 0, frozenset({blk.id}))
                        for ie in ins
                    ),
                )
            else:
                primary_expr = LadExpr(
                    kind="series",
                    children=tuple(expr_for_edge(ie, 0, frozenset({blk.id})) for ie in ins),
                )
            extra_pins = ()
        else:
            primary_expr = expr_for_edge(ins[0], 0, frozenset({blk.id}))
            pins: list[tuple[str, LadExpr]] = []
            for idx, ie in enumerate(ins[1:], start=1):
                pname = _pin_display_name(blk.opcode, ie.target_pin, idx)
                pins.append((pname, expr_for_edge(ie, 0, frozenset({blk.id}))))
            extra_pins = tuple(pins)

        label_name = blk.name if blk.name and blk.name != blk.id else ""
        title_suffix = f" — {label_name}" if label_name else ""
        title = f"Network {len(networks) + 1}: {blk.id} ({blk.opcode or 'BLK'}){title_suffix}"
        networks.append(
            LadNetwork(
                number=len(networks) + 1,
                title=title,
                target_id=blk.id,
                target_opcode=target_opcode,
                target_name=blk.name,
                target_comment=blk.comment,
                target_kind=target_kind,
                param_badge=badge,
                expr=primary_expr,
                extra_pins=extra_pins,
                primary_pin=(
                    ins[0].target_pin.strip()
                    if ins and target_opcode.upper() in ("CTU", "CTUD") and ins[0].target_pin.strip()
                    else _primary_pin_name(target_opcode)
                ),
            )
        )

    return networks
