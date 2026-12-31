"""Pure formatting, operand, annotation, and graph helpers for ST export."""

from __future__ import annotations

import heapq
import re
from decimal import Decimal
from typing import Any

from open_zba.fbd_st_common import (
    _BARE_NUMBER_RE,
    _CAM_KEY_RE,
    _COLON_HHMMSS_RE,
    _COLON_MMSS_RE,
    _IEC_TIME_BODY_RE,
    _PARAM_ORDER,
    _PREFIX_RE,
    _RESERVED_WORDS,
    _safe_comment,
    _scalar_text,
)
from open_zba.model import BlockNode, ConnectionEdge, Diagram, rtf_to_plain_text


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
