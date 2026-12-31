"""KOP-specific network extraction for ladder translation."""

from __future__ import annotations

from open_zba.fbd_lad_common import (
    COIL_OPCODES,
    SOURCE_ONLY_OPCODES,
    LadExpr,
    LadNetwork,
    _build_contact,
    _dedupe_edges,
    _param_badge,
    _pin_display_name,
    _primary_pin_name,
)
from open_zba.model import ConnectionEdge, Diagram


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
