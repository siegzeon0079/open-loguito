"""FBD-to-LAD network translation orchestration."""

from __future__ import annotations

from open_zba.fbd_lad_common import (
    COIL_OPCODES,
    KOP_OPCODES,
    MAX_INLINE_DEPTH,
    PURE_GATE_OPCODES,
    SOURCE_ONLY_OPCODES,
    ContactTerm,
    LadExpr,
    LadNetwork,
    _build_contact,
    _dedupe_edges,
    _param_badge,
    _pin_display_name,
    _primary_pin_name,
    _topo_order,
)
from open_zba.fbd_lad_kop import _lower_kop_to_lad
from open_zba.model import BlockNode, ConnectionEdge, Diagram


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
