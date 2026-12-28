"""Clean-room LOGO! FBD/KOP/UDF to IEC 61131-3 Structured Text lowering."""

from __future__ import annotations

import heapq
import re
from dataclasses import dataclass, field
from decimal import Decimal
from pathlib import Path
from typing import Any

from open_zba.model import BlockNode, ConnectionEdge, Diagram, ProjectDossier, rtf_to_plain_text

Project = ProjectDossier

_KOP_CONTACT_OPCODES = frozenset({"CONTACT", "NC_CONTACT", "ANALOG_CONTACT"})
_KOP_COIL_OPCODES = frozenset({"COIL", "ANALOG_COIL"})
_KOP_OPCODES = _KOP_CONTACT_OPCODES | _KOP_COIL_OPCODES | {"POWER_RAIL"}

_INPUT_BOOL_OPCODES = frozenset({"I", "NI", "KEY", "TD_KEY", "CKEY", "UDF_IN"})
_INPUT_INT_OPCODES = frozenset({"AI", "NAI"})
_OUTPUT_BOOL_OPCODES = frozenset({"Q", "NQ", "UDF_OUT", "X"})
_OUTPUT_INT_OPCODES = frozenset({"AQ", "NAQ"})
_MARKER_BOOL_OPCODES = frozenset({"M"})
_MARKER_INT_OPCODES = frozenset({"AM"})
_TRUE_CONST_OPCODES = frozenset({"HI", "HIGH"})
_FALSE_CONST_OPCODES = frozenset({"LO", "LOW"})
_SOURCE_ONLY_OPCODES = (
    _INPUT_BOOL_OPCODES
    | _INPUT_INT_OPCODES
    | _TRUE_CONST_OPCODES
    | _FALSE_CONST_OPCODES
    | {"POWER_RAIL"}
)

_GATE_OPCODES = frozenset(
    {
        "AND",
        "AND&",
        "OR",
        "NOR",
        "XOR",
        "NOT",
        "NAND",
        "NAND&",
    }
)
_ANALOG_OPCODES = frozenset({"AMPLIFIER", "ACMP", "AMUX", "AMATH", "ATHR", "PI"})
_BOOL_ANALOG_OPCODES = frozenset({"ACMP", "ATHR"})

_FB_OPCODES = frozenset(
    {
        "TON",
        "TOF",
        "TP",
        "TONR",
        "TON/TOF",
        "PULSE",
        "CTUD",
        "CTU",
        "RS",
        "SR",
        "SHREG",
        "WIPE",
        "APULSE",
        "TEXT",
        "HOURS",
        "STOPW",
    }
)
_TIMER_OPCODES = frozenset({"TON", "TOF", "TP", "TONR", "TON/TOF"})
_COUNTER_OPCODES = frozenset({"CTUD", "CTU"})
_BISTABLE_OPCODES = frozenset({"RS", "SR"})

_RESERVED_WORDS = frozenset(
    {
        "AND",
        "ARRAY",
        "AT",
        "BEGIN",
        "BOOL",
        "BY",
        "BYTE",
        "CASE",
        "DO",
        "ELSE",
        "ELSIF",
        "END_CASE",
        "END_FOR",
        "END_FUNCTION",
        "END_FUNCTION_BLOCK",
        "END_IF",
        "END_PROGRAM",
        "END_REPEAT",
        "END_STRUCT",
        "END_VAR",
        "END_WHILE",
        "EXIT",
        "FALSE",
        "FOR",
        "FUNCTION",
        "FUNCTION_BLOCK",
        "IF",
        "INT",
        "MOD",
        "NOT",
        "OF",
        "OR",
        "PROGRAM",
        "REAL",
        "REPEAT",
        "RETURN",
        "STRING",
        "STRUCT",
        "THEN",
        "TIME",
        "TO",
        "TRUE",
        "TYPE",
        "VAR",
        "VAR_INPUT",
        "VAR_OUTPUT",
        "WHILE",
        "WORD",
        "XOR",
    }
)

_PIN_ALIASES: dict[str, dict[str, str]] = {
    "TON": {"TRG": "IN", "EN": "IN", "T": "PT", "TIME": "PT", "RESET": "R"},
    "TOF": {"TRG": "IN", "EN": "IN", "T": "PT", "TIME": "PT", "RESET": "R"},
    "TP": {"TRG": "IN", "EN": "IN", "T": "PT", "TIME": "PT", "RESET": "R"},
    "TONR": {"TRG": "IN", "EN": "IN", "T": "PT", "TIME": "PT", "RESET": "R"},
    "TON/TOF": {"TRG": "IN", "EN": "IN", "T": "PT", "TIME": "PT", "RESET": "R"},
    "CTUD": {"CNT": "CU", "DIR": "CD", "RESET": "R", "LOAD": "LD", "ON": "PV"},
    "CTU": {"CNT": "CU", "RESET": "R", "ON": "PV"},
    "RS": {"SET": "S", "RESET": "R1", "R": "R1"},
    "SR": {"SET": "S1", "RESET": "R", "R1": "R"},
}
_PIN_DEFAULTS: dict[str, tuple[str, ...]] = {
    "TON": ("IN", "PT", "R"),
    "TOF": ("IN", "PT", "R"),
    "TP": ("IN", "PT", "R"),
    "TONR": ("IN", "PT", "R"),
    "TON/TOF": ("IN", "PT", "R"),
    "CTUD": ("CU", "CD", "R", "LD", "PV"),
    "CTU": ("CU", "R", "PV"),
    "RS": ("S", "R1"),
    "SR": ("S1", "R"),
}
_OUTPUT_PINS: dict[str, str] = {
    "TON": "Q",
    "TOF": "Q",
    "TP": "Q",
    "TONR": "Q",
    "TON/TOF": "Q",
    "PULSE": "Q",
    "CTUD": "QU",
    "CTU": "Q",
    "RS": "Q1",
    "SR": "Q1",
    "SHREG": "Q",
    "WIPE": "Q",
    "APULSE": "Q",
    "TEXT": "Q",
    "HOURS": "Q",
    "STOPW": "Q",
}

_CAM_KEY_RE = re.compile(r"^cam(\d+)$", re.IGNORECASE)
_PREFIX_RE = re.compile(r"^([A-Za-z_]+)")
_PARAM_ORDER = (
    "time",
    "on",
    "off",
    "start",
    "gain",
    "offset",
    "sensor",
    "sp",
    "kc",
    "ti",
    "formula",
    "v1",
    "v2",
    "v3",
    "v4",
)


@dataclass(slots=True)
class _Symbol:
    name: str
    section: str
    type_name: str
    annotations: list[str] = field(default_factory=list)

    def add_annotation(self, text: str) -> None:
        clean = _safe_comment(text, max_len=160)
        if clean and clean not in self.annotations:
            self.annotations.append(clean)


def _scalar_text(value: Any) -> str:
    """Return scalar values as text without ever calling ``str()`` on wrappers."""
    if isinstance(value, bool):
        return "TRUE" if value else "FALSE"
    if isinstance(value, (int, float)):
        return str(value)
    if isinstance(value, str):
        if not value or "JSerObject(" in value:
            return ""
        return value.strip()
    return ""


def _safe_comment(value: Any, *, max_len: int = 160) -> str:
    text = _scalar_text(value)
    if not text:
        return ""
    text = text.replace("\r", " ").replace("\n", " ").replace("\t", " ")
    text = text.replace("(*", "( *").replace("*)", "* )")
    text = re.sub(r"\s+", " ", text).strip()
    if len(text) > max_len:
        text = text[: max_len - 3].rstrip() + "..."
    return text


def _sanitize_ident(raw: Any, fallback: str = "V") -> str:
    text = _scalar_text(raw)
    text = re.sub(r"[^A-Za-z0-9_]", "_", text)
    text = re.sub(r"_+", "_", text).strip("_")
    if not text:
        text = fallback
    if text[0].isdigit():
        text = f"V_{text}"
    if text.upper() in _RESERVED_WORDS:
        text = f"V_{text}"
    return text


def _opcode(block: BlockNode) -> str:
    return (block.opcode or "").strip().upper()


def _fb_type_name(opcode: str) -> str:
    raw = (opcode or "").strip().upper()
    if raw == "AND_EDGE":
        return "R_TRIG"
    if raw == "NAND_EDGE":
        return "F_TRIG"
    if not raw:
        return "FB"
    cleaned = re.sub(r"[^A-Za-z0-9_]", "_", raw)
    cleaned = re.sub(r"_+", "_", cleaned).strip("_")
    if not cleaned:
        return "FB"
    if cleaned[0].isdigit():
        cleaned = f"FB_{cleaned}"
    if cleaned.upper() in _RESERVED_WORDS:
        cleaned = f"FB_{cleaned}"
    return cleaned


def _is_udf_diagram(diagram: Diagram) -> bool:
    return any(_opcode(b) in ("UDF_IN", "UDF_OUT") for b in diagram.blocks)


def _diagram_name(diagram: Diagram, *, empty: bool = False) -> str:
    raw = diagram.name or ""
    if "(" in raw:
        raw = raw.split("(", 1)[0]
    fallback = "EmptyProgram" if empty else "MainProgram"
    return _sanitize_ident(raw.strip(), fallback=fallback)


def _compound_operand(block: BlockNode) -> str:
    name = _scalar_text(block.name)
    if name and "?" not in name:
        return name
    ident = _scalar_text(block.id)
    return ident or "V1"


def _prefix_of(raw: str) -> str:
    m = _PREFIX_RE.match(raw.strip())
    return m.group(1).upper() if m else ""


def _operand_section_type(raw: str, *, default_output: bool, analog: bool) -> tuple[str, str]:
    prefix = _prefix_of(raw)
    if prefix in ("I", "NI", "KEY", "TD_KEY", "CKEY"):
        return "VAR_INPUT", "BOOL"
    if prefix in ("AI", "NAI"):
        return "VAR_INPUT", "INT"
    if prefix in ("Q", "NQ", "X", "UDF_OUT"):
        return "VAR_OUTPUT", "BOOL"
    if prefix in ("AQ", "NAQ"):
        return "VAR_OUTPUT", "INT"
    if prefix == "M":
        return "VAR", "BOOL"
    if prefix == "AM":
        return "VAR", "INT"
    if default_output:
        return "VAR_OUTPUT", "INT" if analog else "BOOL"
    return "VAR_INPUT", "INT" if analog else "BOOL"


def _param_sort_key(key: str) -> tuple[Any, ...]:
    m = _CAM_KEY_RE.match(key)
    if m:
        return (1, int(m.group(1)), key.lower())
    lower = key.lower()
    if lower in _PARAM_ORDER:
        return (0, _PARAM_ORDER.index(lower), lower)
    return (2, 0, lower)


def _natural_ident_key(name: str) -> tuple[tuple[int, Any], ...]:
    parts = re.split(r"(\d+)", name.lower())
    return tuple((0, int(p)) if p.isdigit() else (1, p) for p in parts if p)


def _diagram_fallback_params(diagram: Diagram, block: BlockNode) -> dict[str, Any]:
    out: dict[str, Any] = {}
    for timer in diagram.timers:
        if timer.block_id == block.id and timer.param_time not in (None, ""):
            out["time"] = timer.param_time
            break
    for counter in diagram.counters:
        if counter.block_id == block.id:
            if counter.on_threshold not in (None, ""):
                out["on"] = counter.on_threshold
            if counter.off_threshold not in (None, ""):
                out["off"] = counter.off_threshold
            if counter.start_value not in (None, ""):
                out.setdefault("start", counter.start_value)
            break
    for pid in diagram.pids:
        if pid.block_id == block.id:
            if pid.setpoint not in (None, ""):
                out["sp"] = pid.setpoint
            if pid.loop_gain not in (None, ""):
                out["kc"] = pid.loop_gain
            if pid.integral_timer not in (None, ""):
                out["ti"] = pid.integral_timer
            break
    for msg in diagram.messages:
        if msg.block_id == block.id:
            plain = rtf_to_plain_text(msg.message_line_rtf).strip()
            if plain:
                out["text"] = plain
            break
    return out


def _effective_params(diagram: Diagram, block: BlockNode) -> dict[str, str]:
    merged: dict[str, str] = {}
    for source in (block.params or {}, _diagram_fallback_params(diagram, block)):
        for key, value in source.items():
            if not isinstance(key, str) or not key:
                continue
            text = _scalar_text(value)
            if not text:
                continue
            clean_key = re.sub(r"[^A-Za-z0-9_]", "_", key)
            if clean_key and clean_key not in merged:
                merged[clean_key] = text
    return merged


def _param_comment(params: dict[str, str]) -> str:
    if not params:
        return ""
    parts: list[str] = []
    for key in sorted(params, key=_param_sort_key):
        value = params[key]
        if key == "time" and value.strip()[:2].lower() == "t#":
            value = _timer_literal(value)
        parts.append(f"{key}={value}")
    return _safe_comment("; ".join(parts), max_len=240)


def _block_annotations(diagram: Diagram, block: BlockNode, symbol_name: str) -> list[str]:
    out: list[str] = []
    name = _safe_comment(block.name)
    if name and name not in (block.id, symbol_name):
        out.append(name)
    comment = _safe_comment(block.comment)
    if comment:
        out.append(comment)
    param_text = _param_comment(_effective_params(diagram, block))
    if param_text:
        out.append(param_text)
    return out


_IEC_TIME_BODY_RE = re.compile(r"(?i)^(?:\d+(?:\.\d+)?(?:ms|d|h|m|s))+$")
_COLON_MMSS_RE = re.compile(r"^(\d+):(\d+(?:\.\d+)?)$")
_COLON_HHMMSS_RE = re.compile(r"^(\d+):(\d+):(\d+(?:\.\d+)?)$")
_BARE_NUMBER_RE = re.compile(r"^\d+(?:\.\d+)?$")


def _format_time_parts(hours: int, minutes: int, seconds: Decimal) -> str:
    parts: list[str] = []
    if hours:
        parts.append(f"{hours}h")
    if minutes:
        parts.append(f"{minutes}m")
    if seconds or not parts:
        parts.append(f"{format(seconds, 'f')}s")
    return "T#" + "".join(parts)


def _timer_literal(value: str) -> str:
    """Normalize parser-emitted timer durations to valid IEC 61131-3 TIME literals."""
    raw = str(value).strip()
    if not raw:
        return "T#0s"
    body = raw[2:].strip() if raw[:2].lower() == "t#" else raw
    if not body:
        return "T#0s"
    if _IEC_TIME_BODY_RE.fullmatch(body):
        return f"T#{body}"

    match = _COLON_HHMMSS_RE.fullmatch(body)
    if match:
        hours = int(match.group(1))
        minutes = int(match.group(2))
        seconds = Decimal(match.group(3))
    else:
        match = _COLON_MMSS_RE.fullmatch(body)
        if not match:
            if _BARE_NUMBER_RE.fullmatch(body):
                return f"T#{body}s"
            return "T#0s"
        hours = 0
        minutes = int(match.group(1))
        seconds = Decimal(match.group(2))

    total_seconds = Decimal(hours * 3600 + minutes * 60) + seconds
    whole_hours = int(total_seconds // 3600)
    remainder = total_seconds - Decimal(whole_hours * 3600)
    whole_minutes = int(remainder // 60)
    whole_seconds = remainder - Decimal(whole_minutes * 60)
    return _format_time_parts(whole_hours, whole_minutes, whole_seconds)


def _dedupe_edges(connections: list[ConnectionEdge], by_id: dict[str, BlockNode]) -> list[ConnectionEdge]:
    seen: set[tuple[str, str, str, bool]] = set()
    out: list[ConnectionEdge] = []
    for edge in connections:
        if edge.source_block not in by_id or edge.target_block not in by_id:
            continue
        key = (
            edge.source_block,
            edge.target_block,
            _scalar_text(edge.target_pin),
            bool(edge.negate),
        )
        if key in seen:
            continue
        seen.add(key)
        out.append(edge)
    return out


def _topo_order(blocks: list[BlockNode], edges: list[ConnectionEdge]) -> list[BlockNode]:
    by_id = {b.id: b for b in blocks}
    indeg: dict[str, int] = {b.id: 0 for b in blocks}
    adj: dict[str, list[str]] = {b.id: [] for b in blocks}
    for edge in edges:
        if edge.source_block in by_id and edge.target_block in by_id:
            adj[edge.source_block].append(edge.target_block)
            indeg[edge.target_block] += 1

    heap = [bid for bid, deg in indeg.items() if deg == 0]
    heapq.heapify(heap)
    ordered: list[str] = []
    visited: set[str] = set()
    while heap:
        bid = heapq.heappop(heap)
        if bid in visited:
            continue
        visited.add(bid)
        ordered.append(bid)
        for nxt in adj.get(bid, ()):
            indeg[nxt] -= 1
            if indeg[nxt] == 0:
                heapq.heappush(heap, nxt)

    # Deterministic cycle break: append remaining feedback nodes sorted by block ID.
    for bid in sorted(by_id):
        if bid not in visited:
            ordered.append(bid)
    return [by_id[bid] for bid in ordered]


class _StLowerer:
    def __init__(self, diagram: Diagram) -> None:
        self.diagram = diagram
        self.by_id: dict[str, BlockNode] = {b.id: b for b in diagram.blocks}
        self.edges = _dedupe_edges(diagram.connections, self.by_id)
        self.incoming: dict[str, list[ConnectionEdge]] = {}
        for edge in self.edges:
            self.incoming.setdefault(edge.target_block, []).append(edge)

        self.symbols: dict[str, _Symbol] = {}
        self.symbol_by_lower: dict[str, _Symbol] = {}
        self.block_symbol: dict[str, str] = {}
        self.block_instance: dict[str, str] = {}
        self.kop_operand: dict[str, str] = {}

    def _ensure_symbol(
        self,
        raw_name: str,
        section: str,
        type_name: str,
        fallback: str = "V",
    ) -> _Symbol:
        base = _sanitize_ident(raw_name, fallback=fallback)
        existing = self.symbol_by_lower.get(base.lower())
        if existing is not None and existing.section == section and existing.type_name == type_name:
            return existing
        name = base
        suffix = 2
        while name.lower() in self.symbol_by_lower:
            name = f"{base}_{suffix}"
            suffix += 1
        sym = _Symbol(name=name, section=section, type_name=type_name)
        self.symbols[name] = sym
        self.symbol_by_lower[name.lower()] = sym
        return sym

    def _register(self, block: BlockNode, raw_name: str, section: str, type_name: str) -> _Symbol:
        sym = self._ensure_symbol(raw_name, section, type_name, fallback="V")
        for ann in _block_annotations(self.diagram, block, sym.name):
            sym.add_annotation(ann)
        return sym

    def _infer_udf_io_type(self, block: BlockNode, *, is_output: bool) -> str:
        analog_partners = (
            _INPUT_INT_OPCODES
            | _OUTPUT_INT_OPCODES
            | {"AMPLIFIER", "AMATH", "AMUX", "PI"}
        )
        for edge in self.edges:
            other_id = edge.source_block if is_output else edge.target_block
            if (edge.target_block if is_output else edge.source_block) != block.id:
                continue
            other = self.by_id.get(other_id)
            if other is not None and _opcode(other) in analog_partners:
                return "INT"
        return "BOOL"

    def _contact_instance_ref(self, raw_operand: str) -> str:
        base = _sanitize_ident(raw_operand, fallback="V").lower()
        for block_id, inst_name in self.block_instance.items():
            if inst_name.lower() != base:
                continue
            block = self.by_id.get(block_id)
            if block is None:
                return f"{inst_name}.Q"
            return f"{inst_name}.{self._output_pin(block, '')}"
        return ""

    def _register_block(self, block: BlockNode) -> None:
        op = _opcode(block)
        if not op and block.id not in self.by_id:
            return
        if op in ("POWER_RAIL",) or op in _TRUE_CONST_OPCODES or op in _FALSE_CONST_OPCODES:
            return

        if op in _KOP_CONTACT_OPCODES:
            raw = _compound_operand(block)
            instance_ref = self._contact_instance_ref(raw)
            if instance_ref:
                self.kop_operand[block.id] = instance_ref
                return
            base_name = _sanitize_ident(raw, fallback="V")
            existing = self.symbol_by_lower.get(base_name.lower())
            if existing is not None:
                for ann in _block_annotations(self.diagram, block, existing.name):
                    existing.add_annotation(ann)
                self.kop_operand[block.id] = existing.name
                return
            section, typ = _operand_section_type(
                raw, default_output=False, analog=op == "ANALOG_CONTACT"
            )
            sym = self._register(block, raw, section, typ)
            self.kop_operand[block.id] = sym.name
            return

        if op in _KOP_COIL_OPCODES:
            raw = _compound_operand(block)
            section, typ = _operand_section_type(
                raw, default_output=True, analog=op == "ANALOG_COIL"
            )
            sym = self._register(block, raw, section, typ)
            self.kop_operand[block.id] = sym.name
            self.block_symbol[block.id] = sym.name
            return

        if op in _INPUT_BOOL_OPCODES or op in _INPUT_INT_OPCODES:
            if op == "UDF_IN":
                typ = self._infer_udf_io_type(block, is_output=False)
            else:
                typ = "INT" if op in _INPUT_INT_OPCODES else "BOOL"
            sym = self._register(block, block.id, "VAR_INPUT", typ)
            self.block_symbol[block.id] = sym.name
            return

        if op in _OUTPUT_BOOL_OPCODES or op in _OUTPUT_INT_OPCODES:
            if op == "UDF_OUT":
                typ = self._infer_udf_io_type(block, is_output=True)
            else:
                typ = "INT" if op in _OUTPUT_INT_OPCODES else "BOOL"
            sym = self._register(block, block.id, "VAR_OUTPUT", typ)
            self.block_symbol[block.id] = sym.name
            return

        if op in _MARKER_BOOL_OPCODES or op in _MARKER_INT_OPCODES:
            typ = "INT" if op in _MARKER_INT_OPCODES else "BOOL"
            sym = self._register(block, block.id, "VAR", typ)
            self.block_symbol[block.id] = sym.name
            return

        if op == "CLOCK":
            sym = self._register(block, block.id, "VAR", "BOOL")
            self.block_symbol[block.id] = sym.name
            return

        if op in _FB_OPCODES or (op not in _GATE_OPCODES and op not in _ANALOG_OPCODES):
            sym = self._register(block, block.id, "VAR", _fb_type_name(op))
            self.block_instance[block.id] = sym.name
            return

        # Pure boolean gates and Tier 2 analog/math assignment results.
        if op in _ANALOG_OPCODES and op not in _BOOL_ANALOG_OPCODES:
            typ = "INT"
        else:
            typ = "BOOL"
        sym = self._register(block, block.id, "VAR", typ)
        self.block_symbol[block.id] = sym.name

    def register_declarations(self) -> None:
        ordered = sorted(self.by_id.values(), key=lambda b: b.id)
        for block in ordered:
            if _opcode(block) not in _KOP_CONTACT_OPCODES:
                self._register_block(block)
        for block in ordered:
            if _opcode(block) in _KOP_CONTACT_OPCODES:
                self._register_block(block)

    def _source_ref(self, block_id: str, source_pin: str = "", visiting: frozenset[str] = frozenset()) -> str:
        block = self.by_id.get(block_id)
        if block is None:
            return _sanitize_ident(block_id, fallback="UNKNOWN")
        op = _opcode(block)
        if op in _TRUE_CONST_OPCODES or op == "POWER_RAIL":
            return "TRUE"
        if op in _FALSE_CONST_OPCODES:
            return "FALSE"
        if op in _KOP_CONTACT_OPCODES:
            return self._contact_expr(block, visiting)
        if block_id in self.kop_operand:
            return self.kop_operand[block_id]
        if block_id in self.block_symbol:
            return self.block_symbol[block_id]
        if block_id in self.block_instance:
            return f"{self.block_instance[block_id]}.{self._output_pin(block, source_pin)}"
        return _sanitize_ident(block_id, fallback="UNKNOWN")

    def _output_pin(self, block: BlockNode, source_pin: str) -> str:
        op = _opcode(block)
        raw_pin = _scalar_text(source_pin)
        if raw_pin:
            pin = _sanitize_ident(raw_pin, fallback="")
            if pin:
                return pin.upper()
        return _OUTPUT_PINS.get(op, "Q")

    def _edge_expr(self, edge: ConnectionEdge, visiting: frozenset[str] = frozenset()) -> str:
        expr = self._source_ref(edge.source_block, _scalar_text(edge.source_pin), visiting)
        if edge.negate:
            return f"NOT ({expr})"
        return expr

    def _combine(self, op: str, exprs: list[str]) -> str:
        flat: list[str] = []
        seen: set[str] = set()
        for expr in exprs:
            if not expr or expr in seen:
                continue
            seen.add(expr)
            flat.append(expr)
        if not flat:
            return "TRUE" if op == "AND" else "FALSE"
        if len(flat) == 1:
            return flat[0]
        wrapped: list[str] = []
        for expr in flat:
            if " AND " in expr or " OR " in expr or " XOR " in expr:
                wrapped.append(f"({expr})")
            else:
                wrapped.append(expr)
        return f" {op} ".join(wrapped)

    def _and_expr(self, exprs: list[str]) -> str:
        return self._combine("AND", exprs)

    def _or_expr(self, exprs: list[str]) -> str:
        return self._combine("OR", exprs)

    def _xor_expr(self, exprs: list[str]) -> str:
        return self._combine("XOR", exprs)

    def _contact_expr(self, block: BlockNode, visiting: frozenset[str]) -> str:
        operand = self.kop_operand.get(block.id) or _sanitize_ident(
            _compound_operand(block), fallback="V"
        )
        term = f"NOT ({operand})" if _opcode(block) == "NC_CONTACT" else operand
        if block.id in visiting:
            return term
        ins = self.incoming.get(block.id, [])
        if not ins:
            return term
        next_visiting = visiting | {block.id}
        in_exprs = [self._edge_expr(edge, next_visiting) for edge in ins]
        base = self._or_expr(in_exprs)
        if base == "TRUE":
            return term
        if term == "TRUE":
            return base
        return self._and_expr([base, term])

    def _gate_expr(self, block: BlockNode) -> str:
        ins = self.incoming.get(block.id, [])
        in_exprs = [self._edge_expr(edge) for edge in ins]
        op = _opcode(block)
        if op in ("AND", "AND&"):
            return self._and_expr(in_exprs)
        if op == "OR":
            return self._or_expr(in_exprs)
        if op == "XOR":
            return self._xor_expr(in_exprs)
        if op == "NOT":
            inner = in_exprs[0] if in_exprs else "FALSE"
            return f"NOT ({inner})"
        if op in ("NAND", "NAND&"):
            return f"NOT ({self._and_expr(in_exprs)})"
        if op == "NOR":
            return f"NOT ({self._or_expr(in_exprs)})"
        return in_exprs[0] if in_exprs else "FALSE"

    def _input_exprs(self, block: BlockNode) -> list[str]:
        return [self._edge_expr(edge) for edge in self.incoming.get(block.id, [])]

    def _analog_expr(self, block: BlockNode, params: dict[str, str]) -> str:
        op = _opcode(block)
        ins = self._input_exprs(block)
        x = ins[0] if ins else "0"
        if op == "AMPLIFIER":
            gain = params.get("gain", "1")
            offset = params.get("offset", "0")
            return f"({x} * {gain}) + {offset}"
        if op == "ACMP":
            on_v = params.get("on", "0")
            return f"({x} >= {on_v})"
        if op == "ATHR":
            on_v = params.get("on", "0")
            return f"({x} >= {on_v})"
        if op == "AMUX":
            return params.get("v1", x)
        if op == "AMATH":
            return params.get("formula", params.get("v1", x))
        if op == "PI":
            kc = params.get("kc", "1")
            sp = params.get("sp", "0")
            return f"({x} * {kc}) + {sp}"
        return x

    def _pin_for_edge(self, op: str, edge: ConnectionEdge, idx: int) -> str:
        raw_pin = _scalar_text(edge.target_pin)
        mapping = _PIN_ALIASES.get(op, {})
        defaults = _PIN_DEFAULTS.get(op, ())
        if raw_pin.strip().isdigit():
            pin_idx = int(raw_pin.strip())
            if pin_idx < len(defaults):
                return defaults[pin_idx]
            return f"IN{pin_idx + 1}"
        if raw_pin:
            cleaned = _sanitize_ident(raw_pin, fallback="").upper()
            if cleaned:
                if cleaned in mapping:
                    return mapping[cleaned]
                return cleaned
        if idx < len(defaults):
            return defaults[idx]
        return f"IN{idx + 1}"

    def _call_statement(self, block: BlockNode, inst: str, params: dict[str, str]) -> str:
        op = _opcode(block)
        ins = self.incoming.get(block.id, [])
        args: list[tuple[str, str]] = []
        if op == "AND_EDGE":
            clk_expr = self._and_expr([self._edge_expr(e) for e in ins]) if ins else "FALSE"
            args.append(("CLK", clk_expr))
        elif op == "NAND_EDGE":
            clk_expr = f"NOT ({self._and_expr([self._edge_expr(e) for e in ins])})" if ins else "TRUE"
            args.append(("CLK", clk_expr))
        else:
            used: set[str] = set()
            for idx, edge in enumerate(ins):
                pin = self._pin_for_edge(op, edge, idx)
                if pin in used:
                    continue
                used.add(pin)
                args.append((pin, self._edge_expr(edge)))

        if op in _TIMER_OPCODES:
            if "IN" not in used:
                args.insert(0, ("IN", "FALSE"))
            if "PT" not in used:
                args.append(("PT", _timer_literal(params.get("time", "0s"))))
        elif op in _COUNTER_OPCODES and "PV" not in used:
            pv = params.get("on", params.get("start"))
            if pv:
                args.append(("PV", pv))

        if args:
            rendered = ", ".join(f"{name} := {expr}" for name, expr in args)
            call = f"{inst}({rendered});"
        else:
            call = f"{inst}();"
        comment = _param_comment(params)
        if comment:
            call = f"{call} (* {comment} *)"
        return call

    def _statement_for(self, block: BlockNode) -> list[str]:
        op = _opcode(block)
        params = _effective_params(self.diagram, block)
        if op in _TRUE_CONST_OPCODES or op in _FALSE_CONST_OPCODES or op == "POWER_RAIL":
            return []
        if op in _KOP_CONTACT_OPCODES or op in _SOURCE_ONLY_OPCODES:
            return []
        if op in ("M", "AM") and not self.incoming.get(block.id):
            return []
        if op == "CLOCK":
            name = self.block_symbol.get(block.id, _sanitize_ident(block.id))
            comment = _param_comment(params)
            if comment:
                return [f"(* CLOCK {name}: {comment} *)"]
            return []

        if op in _KOP_COIL_OPCODES:
            target = self.kop_operand.get(block.id) or self.block_symbol.get(block.id, "Q")
            ins = self.incoming.get(block.id, [])
            expr = self._or_expr([self._edge_expr(edge) for edge in ins]) if ins else "TRUE"
            return [f"{target} := {expr};"]

        if block.id in self.block_instance:
            inst = self.block_instance[block.id]
            return [self._call_statement(block, inst, params)]

        if op in ("Q", "AQ", "NQ", "NAQ", "UDF_OUT", "X") or op in ("M", "AM"):
            target = self.block_symbol.get(block.id, _sanitize_ident(block.id))
            ins = self.incoming.get(block.id, [])
            if not ins:
                return []
            exprs = [self._edge_expr(edge) for edge in ins]
            expr = self._or_expr(exprs) if len(exprs) > 1 else exprs[0]
            return [f"{target} := {expr};"]

        if op in _GATE_OPCODES:
            target = self.block_symbol.get(block.id, _sanitize_ident(block.id))
            expr = self._gate_expr(block)
            return [f"{target} := {expr};"]

        if op in _ANALOG_OPCODES:
            target = self.block_symbol.get(block.id, _sanitize_ident(block.id))
            expr = self._analog_expr(block, params)
            comment = _param_comment(params)
            suffix = f" (* {comment} *)" if comment else ""
            return [f"{target} := {expr};{suffix}"]

        if block.id in self.block_symbol:
            target = self.block_symbol[block.id]
            ins = self._input_exprs(block)
            expr = ins[0] if ins else "FALSE"
            return [f"{target} := {expr};"]
        return []

    def _var_section_lines(self, section: str) -> list[str]:
        syms = [s for s in self.symbols.values() if s.section == section]
        if not syms:
            return []
        lines = [section]
        for sym in sorted(syms, key=lambda s: _natural_ident_key(s.name)):
            ann = f" (* {'; '.join(sym.annotations)} *)" if sym.annotations else ""
            lines.append(f"    {sym.name} : {sym.type_name};{ann}")
        lines.append("END_VAR")
        return lines

    def render(self, *, include_header: bool = True) -> str:
        self.register_declarations()
        empty = not self.diagram.blocks
        name = _diagram_name(self.diagram, empty=empty)
        is_fb = _is_udf_diagram(self.diagram)
        body_lines: list[str] = []
        if not empty:
            ordered = _topo_order(self.diagram.blocks, self.edges)
            for block in ordered:
                body_lines.extend(self._statement_for(block))

        has_decls = any(
            s.section in ("VAR_INPUT", "VAR_OUTPUT", "VAR") for s in self.symbols.values()
        )
        lines: list[str] = []
        if include_header:
            lines.append("(* open-loguito IEC 61131-3 Structured Text *)")
            disp_name = _safe_comment(self.diagram.name) or name
            kind = _safe_comment(self.diagram.kind) or "fbd"
            lines.append(f"(* Diagram: {disp_name} (kind={kind}) *)")
        if empty:
            lines.append("(* Empty diagram: no blocks *)")
        if is_fb:
            lines.append(f"FUNCTION_BLOCK {name}")
        else:
            lines.append(f"PROGRAM {name}")

        if has_decls:
            lines.append("")
            for section in ("VAR_INPUT", "VAR_OUTPUT", "VAR"):
                section_lines = self._var_section_lines(section)
                if section_lines:
                    lines.extend(section_lines)

        lines.append("")
        if body_lines:
            lines.extend(f"    {line}" for line in body_lines)
        elif empty:
            lines.append("    (* No logic to lower *)")

        if is_fb:
            lines.append("END_FUNCTION_BLOCK")
        else:
            lines.append("END_PROGRAM")
        return "\n".join(lines).rstrip() + "\n"


def lower_diagram_to_st(diagram: Diagram) -> str:
    """Lower a single LOGO! ``Diagram`` into deterministic IEC 61131-3 ST text."""
    return _StLowerer(diagram).render(include_header=True)


def export_project_st(project: Project) -> str:
    """Lower all diagrams in a ``ProjectDossier`` into one deterministic ST export."""
    file_name = _safe_comment(Path(project.path).name if project.path else "project")
    version = project.version
    if version.major is not None and version.minor is not None:
        ver_text = f"{version.major}.{version.minor}"
    else:
        ver_text = "unknown"
    hardware = _safe_comment(project.hardware) or "unknown"
    format_id = _safe_comment(project.format_id) or "unknown"

    lines = [
        "(* open-loguito IEC 61131-3 Structured Text export *)",
        f"(* File: {file_name} *)",
        f"(* Format: {format_id}; Version: {ver_text}; Hardware: {hardware} *)",
        "",
    ]
    diagrams = project.diagrams or []
    if not diagrams:
        lines.append("(* No diagrams found in project *)")
        return "\n".join(lines).rstrip() + "\n"

    total = len(diagrams)
    for idx, diagram in enumerate(diagrams, start=1):
        banner_name = _safe_comment(diagram.name) or f"Diagram {idx}"
        lines.append("(* ============================================================ *)")
        lines.append(f"(* Diagram {idx} of {total}: {banner_name} *)")
        lines.append("(* ============================================================ *)")
        rendered = _StLowerer(diagram).render(include_header=False).rstrip()
        lines.extend(rendered.splitlines())
        lines.append("")
    return "\n".join(lines).rstrip() + "\n"
