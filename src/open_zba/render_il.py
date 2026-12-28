"""Clean-room IEC 61131-3 Instruction List (IL) renderer for open-zba (pure stdlib)."""

from __future__ import annotations

import re
from collections import deque

from open_zba.fbd_to_lad import format_params_badge
from open_zba.model import BlockNode, ConnectionEdge, Diagram, ProjectDossier

_IDENT_RE = re.compile(r"[^A-Za-z0-9_]+")

_SOURCE_ONLY_OPCODES = frozenset(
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
        "POWER_RAIL",
        "ANALOG_CONTACT",
        "UDF_IN",
    }
)
_COIL_OPCODES = frozenset({"Q", "M", "AQ", "AM", "NQ", "NAQ", "X", "COIL", "ANALOG_COIL", "UDF_OUT"})
_KOP_CONTACT_OPCODES = frozenset({"CONTACT", "NC_CONTACT"})
_BOOL_LOGIC_OPCODES = frozenset({"AND", "AND&", "OR", "XOR", "NOT", "NAND", "NAND&", "NOR"})
_FB_OPCODES = frozenset(
    {
        "TON",
        "TOF",
        "TON/TOF",
        "TONR",
        "TP",
        "WIPE",
        "RS",
        "PULSE",
        "CTU",
        "CTUD",
        "AND_EDGE",
        "NAND_EDGE",
        "R_TRIG",
        "F_TRIG",
        "MSG",
        "PI",
        "AMPLIFIER",
        "ATHR",
        "ACMP",
        "AMUX",
        "AMATH",
        "ARAMP",
        "APULSE",
        "SPULSE",
        "STAIR",
        "FREQ",
        "RAND",
        "SHREG",
        "HOURS",
        "AVG",
        "MAX/MIN",
        "AFILT",
        "STOPW",
        "ASTRO",
    }
)


def _clean_text(val: object) -> str:
    if val is None or not isinstance(val, (str, int, float, bool)):
        return ""
    s = str(val).strip()
    if "JSerObject(" in s or "DE.siemens.ad." in s:
        return ""
    return s.replace("*)", "* )").replace("(*", "( *")


def _safe_ident(raw: str, fallback: str = "PROG") -> str:
    cleaned = _IDENT_RE.sub("_", (raw or "").strip()).strip("_")
    if not cleaned:
        return fallback
    if cleaned[0].isdigit():
        cleaned = f"P_{cleaned}"
    return cleaned


def _operand_for(blk: BlockNode | None, fallback_id: str) -> str:
    if blk is None:
        return _safe_ident(fallback_id, "VAR_0")
    raw_name = _clean_text(blk.name)
    bid = _safe_ident(blk.id, "B0")
    if raw_name and raw_name != blk.id and (blk.opcode or "").upper() not in _SOURCE_ONLY_OPCODES:
        return bid
    return bid


def _topo_order(blocks: list[BlockNode], edges: list[ConnectionEdge]) -> list[BlockNode]:
    by_id = {b.id: b for b in blocks}
    indeg: dict[str, int] = {b.id: 0 for b in blocks}
    adj: dict[str, list[str]] = {b.id: [] for b in blocks}
    for edge in edges:
        if edge.source_block in by_id and edge.target_block in by_id and edge.source_block != edge.target_block:
            adj[edge.source_block].append(edge.target_block)
            indeg[edge.target_block] += 1

    queue: deque[str] = deque(b.id for b in blocks if indeg[b.id] == 0)
    ordered: list[str] = []
    seen: set[str] = set()
    while queue:
        bid = queue.popleft()
        if bid in seen:
            continue
        seen.add(bid)
        ordered.append(bid)
        for nxt in adj.get(bid, []):
            indeg[nxt] -= 1
            if indeg[nxt] == 0:
                queue.append(nxt)

    for b in blocks:
        if b.id not in seen:
            ordered.append(b.id)
    return [by_id[bid] for bid in ordered]


def _block_comment_str(blk: BlockNode) -> str:
    parts: list[str] = []
    name = _clean_text(blk.name)
    if name and name != blk.id:
        parts.append(name)
    badge = _clean_text(format_params_badge(blk))
    if badge:
        parts.append(badge)
    comment = _clean_text(blk.comment)
    if comment and comment != name:
        parts.append(comment)
    return " | ".join(parts)


def render_diagram_il(diagram: Diagram) -> str:
    """Render a LOGO! FBD, KOP/LAD, or ``.lma`` UDF diagram as IEC 61131-3 IL."""
    is_udf = (diagram.kind or "").lower() == "udf" or any(
        (b.opcode or "").upper() in ("UDF_IN", "UDF_OUT") for b in diagram.blocks
    )
    unit_kw = "FUNCTION_BLOCK" if is_udf else "PROGRAM"
    end_kw = "END_FUNCTION_BLOCK" if is_udf else "END_PROGRAM"
    prog_name = _safe_ident(diagram.name or "LOGO_Logic", "LOGO_Logic")

    by_id = {b.id: b for b in diagram.blocks}
    incoming: dict[str, list[ConnectionEdge]] = {}
    for edge in diagram.connections:
        if edge.source_block in by_id and edge.target_block in by_id:
            incoming.setdefault(edge.target_block, []).append(edge)

    ordered = _topo_order(diagram.blocks, diagram.connections)

    lines: list[str] = [
        "(* open-loguito IEC 61131-3 Instruction List (IL) *)",
        f"{unit_kw} {prog_name}",
        "",
    ]

    # Emit compact VAR header for sources, coils, and FB instances
    var_lines: list[str] = []
    for blk in sorted(diagram.blocks, key=lambda b: b.id):
        op = (blk.opcode or "").upper()
        if op in ("POWER_RAIL",):
            continue
        sym = _safe_ident(blk.id, "B0")
        c = _block_comment_str(blk)
        c_sfx = f"  (* {c} *)" if c else ""
        if op in ("AI", "AQ", "AM", "NAI", "NAQ", "ANALOG_COIL", "ANALOG_CONTACT"):
            var_lines.append(f"    {sym} : INT;{c_sfx}")
        elif op in ("I", "Q", "M", "NI", "NQ", "X", "KEY", "TD_KEY", "CKEY", "UDF_IN", "UDF_OUT", "COIL"):
            var_lines.append(f"    {sym} : BOOL;{c_sfx}")
        elif op in ("AND_EDGE",):
            var_lines.append(f"    {sym} : R_TRIG;{c_sfx}")
        elif op in ("NAND_EDGE",):
            var_lines.append(f"    {sym} : F_TRIG;{c_sfx}")
        elif op in _FB_OPCODES:
            var_lines.append(f"    {sym} : {op};{c_sfx}")
        elif op in _BOOL_LOGIC_OPCODES:
            var_lines.append(f"    {sym} : BOOL;{c_sfx}")

    if var_lines:
        lines.append("VAR")
        lines.extend(var_lines)
        lines.append("END_VAR")
        lines.append("")

    # Emit IL body in topological order
    body_emitted = 0
    for blk in ordered:
        op = (blk.opcode or "").upper()
        if op in _SOURCE_ONLY_OPCODES or op in _KOP_CONTACT_OPCODES:
            continue
        ins = incoming.get(blk.id, [])
        if op in ("M", "AM") and not ins:
            continue
        target = _operand_for(blk, blk.id)
        meta = _block_comment_str(blk)
        if meta:
            lines.append(f"(* {target} [{op}]: {meta} *)")
        else:
            lines.append(f"(* {target} [{op}] *)")

        if not ins:
            if op in _COIL_OPCODES:
                lines.append("    LD    TRUE")
                lines.append(f"    ST    {target}")
                body_emitted += 1
            elif op in _FB_OPCODES:
                lines.append(f"    CAL   {target}")
                body_emitted += 1
            continue

        # Load first operand, resolving native KOP NC_CONTACT negation
        def _edge_negated(e: ConnectionEdge) -> bool:
            src_blk = by_id.get(e.source_block)
            is_nc = src_blk is not None and (src_blk.opcode or "").upper() == "NC_CONTACT"
            return bool(e.negate) ^ is_nc

        first = ins[0]
        first_src = _operand_for(by_id.get(first.source_block), first.source_block)
        first_neg = _edge_negated(first)
        if op in ("NOT", "NAND", "NAND&", "NOR", "NAND_EDGE"):
            lines.append(f"    {'LD' if first_neg else 'LDN':<5} {first_src}")
        else:
            lines.append(f"    {'LDN' if first_neg else 'LD':<5} {first_src}")

        for edge in ins[1:]:
            src_op = _operand_for(by_id.get(edge.source_block), edge.source_block)
            neg = _edge_negated(edge)
            if op == "OR":
                mnemonic = "ORN" if neg else "OR"
            elif op == "XOR":
                mnemonic = "XORN" if neg else "XOR"
            elif op in ("NOR", "NAND", "NAND&", "NAND_EDGE"):
                mnemonic = "OR" if neg else "ORN"
            else:
                mnemonic = "ANDN" if neg else "AND"
            lines.append(f"    {mnemonic:<5} {src_op}")

        if op == "RS":
            lines.append(f"    S     {target}")
            if len(ins) > 1:
                rst = ins[1]
                rst_op = _operand_for(by_id.get(rst.source_block), rst.source_block)
                lines.append(f"    {'LDN' if _edge_negated(rst) else 'LD'}    {rst_op}")
                lines.append(f"    R     {target}")
        elif op in _FB_OPCODES:
            lines.append(f"    CAL   {target}")
        else:
            lines.append(f"    ST    {target}")
        lines.append("")
        body_emitted += 1

    if body_emitted == 0:
        lines.append("(* No executable networks extracted *)")

    lines.append(end_kw)
    return "\n".join(lines) + "\n"


def export_project_il(dossier: ProjectDossier) -> str:
    """Export all diagrams in ``dossier`` as a combined IEC 61131-3 IL file."""
    chunks = [render_diagram_il(diag) for diag in dossier.diagrams]
    if not chunks:
        return "(* open-loguito IEC 61131-3 Instruction List (IL) *)\n(* No diagrams available *)\n"
    return "\n".join(chunks)
