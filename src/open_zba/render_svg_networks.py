"""FBD network partitioning and overview renderers."""

from __future__ import annotations

from collections import defaultdict, deque
from dataclasses import replace

from open_zba.model import BlockNode, ConnectionEdge, Diagram, Position
from open_zba.render_svg_base import (
    _SANS,
    _SINK_OPCODES,
    _SOURCE_HUB_OPCODES,
    HEADER_HEIGHT,
    MAX_CANVAS_HEIGHT,
    MAX_CANVAS_WIDTH,
    _block_box_height,
    _block_box_width,
    _esc,
    _fallback_card,
    _short,
    _svg_header,
    _svg_open,
)
from open_zba.render_svg_fbd import _layout_and_draw_fbd_fragment


def _sink_title(by_id: dict[str, BlockNode], net_ids: set[str], net_num: int) -> str:
    """Pick a concise TIA/STEP 7-style banner title for an FBD Network."""
    sinks = [by_id[bid] for bid in net_ids if bid in by_id and by_id[bid].opcode in _SINK_OPCODES]
    if not sinks:
        sinks = sorted(
            (by_id[bid] for bid in net_ids if bid in by_id),
            key=lambda b: (b.id,),
        )
    if not sinks:
        return f"Network {net_num}"
    sinks.sort(key=lambda b: (0 if b.opcode in _SINK_OPCODES else 1, b.id))
    primary = sinks[0]
    if primary.name and primary.name != primary.id:
        return f"Network {net_num}: {primary.id} ({_short(primary.name, 36)})"
    return f"Network {net_num}: {primary.id}"

def partition_fbd_networks(diagram: Diagram, *, max_component_blocks: int = 24) -> list[tuple[str, Diagram]]:
    """Partition an FBD diagram into numbered, self-contained FBD Networks.

    Cuts ``is_cut=True`` edges and excludes source-only hub blocks (``I``, ``AI``,
    ``NI``, ``NAI``, ``CLOCK``, ``HI``, ``LO``, ``KEY``) from merging components,
    cloning referenced inputs cleanly onto the left of each network that uses them.
    Components exceeding ``max_component_blocks`` are further split by primary sink
    cones (depth <= 4).
    """
    by_id: dict[str, BlockNode] = {}
    for blk in diagram.blocks:
        if blk.id not in by_id:
            by_id[blk.id] = blk
    if not by_id:
        return []

    non_cut_edges = [
        c
        for c in diagram.connections
        if not c.is_cut and c.source_block != c.target_block and c.source_block in by_id and c.target_block in by_id
    ]
    incoming: dict[str, list[ConnectionEdge]] = {}
    outgoing: dict[str, list[ConnectionEdge]] = {}
    for c in non_cut_edges:
        incoming.setdefault(c.target_block, []).append(c)
        outgoing.setdefault(c.source_block, []).append(c)

    hub_ids = {bid for bid, b in by_id.items() if b.opcode in _SOURCE_HUB_OPCODES}
    core_ids = [bid for bid in by_id if bid not in hub_ids]

    adj: dict[str, set[str]] = {bid: set() for bid in core_ids}
    for c in non_cut_edges:
        if c.source_block in adj and c.target_block in adj:
            adj[c.source_block].add(c.target_block)
            adj[c.target_block].add(c.source_block)

    visited: set[str] = set()
    raw_components: list[set[str]] = []
    for bid in core_ids:
        if bid in visited:
            continue
        comp: set[str] = set()
        stack = [bid]
        visited.add(bid)
        while stack:
            cur = stack.pop()
            comp.add(cur)
            for nb in adj.get(cur, ()):
                if nb not in visited:
                    visited.add(nb)
                    stack.append(nb)
        raw_components.append(comp)

    # Sort components deterministically by top-left position, then smallest block id
    def _comp_key(comp_set: set[str]) -> tuple[int, int, str]:
        pts = [(by_id[b].position.y, by_id[b].position.x) for b in comp_set if by_id[b].position is not None]
        if pts:
            min_pt = min(pts)
            return (min_pt[0], min_pt[1], min(comp_set))
        return (10**9, 10**9, min(comp_set))

    raw_components.sort(key=_comp_key)

    # Split oversized components (> max_component_blocks) by primary sink cones (depth <= 4)
    net_sets: list[set[str]] = []
    for comp in raw_components:
        if len(comp) <= max_component_blocks:
            net_sets.append(comp)
            continue
        sinks = sorted(
            [
                bid
                for bid in comp
                if by_id[bid].opcode in _SINK_OPCODES
                or not any(e.target_block in comp for e in outgoing.get(bid, ()))
            ]
        )
        assigned: set[str] = set()
        for sid in sinks:
            if sid in assigned and by_id[sid].opcode not in _SINK_OPCODES:
                continue
            cone: set[str] = {sid}
            frontier = [(sid, 0)]
            while frontier:
                cur, depth = frontier.pop(0)
                if depth >= 4:
                    continue
                for e in incoming.get(cur, ()):
                    src_id = e.source_block
                    if src_id in comp and src_id not in cone:
                        cone.add(src_id)
                        frontier.append((src_id, depth + 1))
            net_sets.append(cone)
            assigned |= cone
        # Residual unassigned blocks in chunks of <= max_component_blocks
        leftover = sorted(comp - assigned)
        for i in range(0, len(leftover), max_component_blocks):
            net_sets.append(set(leftover[i : i + max_component_blocks]))

    # Build self-contained Diagram objects with cloned source hubs / cross-network stubs on the left
    timers_by = {}
    for t in diagram.timers:
        timers_by.setdefault(t.block_id, []).append(t)
    counters_by = {}
    for c in diagram.counters:
        counters_by.setdefault(c.block_id, []).append(c)
    pids_by = {}
    for p in diagram.pids:
        pids_by.setdefault(p.block_id, []).append(p)
    msgs_by = {}
    for m in diagram.messages:
        msgs_by.setdefault(m.block_id, []).append(m)

    networks: list[tuple[str, Diagram]] = []
    for idx, net_ids in enumerate(net_sets, start=1):
        net_title = _sink_title(by_id, net_ids, idx)
        # Find all external non-cut inputs feeding into net_ids (source hubs or cross-network blocks)
        ext_refs: list[str] = []
        seen_ext: set[str] = set()
        for bid in sorted(net_ids):
            for e in incoming.get(bid, ()):
                if e.source_block not in net_ids and e.source_block not in seen_ext:
                    seen_ext.add(e.source_block)
                    ext_refs.append(e.source_block)

        core_blocks = [by_id[b] for b in sorted(net_ids)]
        pts = [(b.position.x, b.position.y) for b in core_blocks if b.position is not None]
        if pts:
            min_core_x = min(p[0] for p in pts)
            min_core_y = min(p[1] for p in pts)
        else:
            min_core_x, min_core_y = 220, 0

        cloned_inputs: list[BlockNode] = []
        for eidx, eid in enumerate(ext_refs):
            orig = by_id[eid]
            stub_pos = Position(x=max(0, min_core_x - 200), y=min_core_y + eidx * 100)
            cloned_inputs.append(
                BlockNode(
                    id=orig.id,
                    opcode=orig.opcode,
                    name=orig.name or orig.id,
                    comment=orig.comment,
                    position=stub_pos,
                    params=orig.params,
                )
            )

        all_net_ids = net_ids | seen_ext
        net_conns = [
            e
            for e in non_cut_edges
            if e.target_block in net_ids and e.source_block in all_net_ids
        ]
        net_diag = Diagram(
            name=net_title,
            kind="fbd",
            blocks=cloned_inputs + core_blocks,
            connections=net_conns,
            timers=[t for bid in all_net_ids for t in timers_by.get(bid, ())],
            counters=[c for bid in all_net_ids for c in counters_by.get(bid, ())],
            pids=[p for bid in all_net_ids for p in pids_by.get(bid, ())],
            messages=[m for bid in all_net_ids for m in msgs_by.get(bid, ())],
        )
        networks.append((net_title, net_diag))
    return networks

def _pack_network_diagram_compact(net_diag: Diagram) -> Diagram:
    """Repack a partitioned FBD network compactly by topological column and relative y."""
    if not net_diag.blocks:
        return net_diag

    by_id = {b.id: b for b in net_diag.blocks}
    adj: dict[str, list[str]] = {b.id: [] for b in net_diag.blocks}
    rev_adj: dict[str, list[str]] = {b.id: [] for b in net_diag.blocks}
    in_deg: dict[str, int] = {b.id: 0 for b in net_diag.blocks}
    cut_pairs: set[tuple[str, str]] = {
        (cc.source_block, cc.target_block) for cc in net_diag.cut_connectors
    }
    for c in net_diag.connections:
        if c.is_cut:
            cut_pairs.add((c.source_block, c.target_block))
        if c.source_block in by_id and c.target_block in by_id and c.source_block != c.target_block:
            adj[c.source_block].append(c.target_block)
            rev_adj[c.target_block].append(c.source_block)
            in_deg[c.target_block] += 1

    in_deg_orig = dict(in_deg)
    depth: dict[str, int] = {b.id: 0 for b in net_diag.blocks}
    q = deque(bid for bid, deg in in_deg.items() if deg == 0)
    while q:
        u = q.popleft()
        for v in adj[u]:
            depth[v] = max(depth[v], depth[u] + 1)
            in_deg[v] -= 1
            if in_deg[v] == 0:
                q.append(v)

    for bid, deg in in_deg.items():
        if deg > 0:
            depth[bid] = max((depth[u] + 1 for u in rev_adj[bid] if in_deg[u] == 0), default=1)

    max_col = max(depth.values(), default=0)
    if max_col > 0:
        for bid in by_id:
            if not adj[bid] and in_deg_orig[bid] > 0:
                depth[bid] = max_col

    cols: dict[int, list[BlockNode]] = defaultdict(list)
    for b in net_diag.blocks:
        cols[depth[b.id]].append(b)
    for col_blocks in cols.values():
        col_blocks.sort(
            key=lambda b: (
                b.position.y if b.position else 0,
                b.position.x if b.position else 0,
                b.id,
            )
        )

    sorted_cols = sorted(cols)
    col_max_w = {
        c: max((_block_box_width(b, (b.opcode or "BLK").upper()) for b in cols[c]), default=124)
        for c in sorted_cols
    }
    col_x: dict[int, int] = {}
    cur_x = 20
    for idx, c in enumerate(sorted_cols):
        col_x[c] = cur_x
        if idx + 1 < len(sorted_cols):
            next_c = sorted_cols[idx + 1]
            has_cut = any(
                depth.get(s) == c and depth.get(t) == next_c
                for s, t in cut_pairs
            )
            cur_x += col_max_w[c] + (96 if has_cut else 64)

    new_blocks: list[BlockNode] = []
    for c in sorted_cols:
        cur_y = 20
        for b in cols[c]:
            bw = _block_box_width(b, (b.opcode or "BLK").upper())
            bh = _block_box_height(bw, 74, b.comment or b.name or "")
            new_blocks.append(replace(b, position=Position(x=col_x[c], y=cur_y)))
            cur_y += bh + 24

    return replace(net_diag, blocks=new_blocks)

def render_fbd_networks_svg(diagram: Diagram, *, title: str = "") -> str:
    """Render an FBD diagram split into numbered, banner-headed FBD Network cards."""
    label = title or diagram.name or "FBD Networks"
    nets = partition_fbd_networks(diagram)
    if not nets:
        return _fallback_card(
            title=label,
            badge="NETS",
            heading="No FBD Networks Extracted",
            detail="Diagram contains 0 convertible FBD blocks.",
        )

    banner_h = 28
    card_gap = 18
    cur_y = HEADER_HEIGHT + 16
    max_w = 760
    card_parts: list[str] = []
    for net_title, net_diag in nets:
        packed_diag = _pack_network_diagram_compact(net_diag)
        frag, frag_w, frag_bottom = _layout_and_draw_fbd_fragment(
            packed_diag,
            offset_y=cur_y + banner_h + 24,
            pad_x=36,
            pad_y_bottom=26,
            include_comments=False,
        )
        if frag_bottom + card_gap > MAX_CANVAS_HEIGHT - 12:
            break
        max_w = max(max_w, frag_w)
        card_parts.append(
            (net_title, cur_y, frag_bottom, frag)
        )
        cur_y = frag_bottom + card_gap

    w = min(MAX_CANVAS_WIDTH, max_w)
    h = min(MAX_CANVAS_HEIGHT, max(220, cur_y + 8))
    parts = [_svg_open(w, h, css_class="logic-svg fbd-svg fbd-nets-svg"), _svg_header(w, label, "NETS")]
    for net_title, top_y, bot_y, frag in card_parts:
        parts.append(
            f'<g class="fbd-net">'
            f'<rect x="12" y="{top_y}" width="{w - 24}" height="{max(banner_h + 60, bot_y - top_y)}" '
            'fill="var(--svg-bg, #FFFFFF)" stroke="var(--svg-box-stroke, #CBD5E1)" stroke-width="1"/>'
            f'<rect x="12" y="{top_y}" width="{w - 24}" height="{banner_h}" '
            'fill="var(--svg-box-hdr, #E8EDF3)" stroke="var(--svg-box-stroke, #CBD5E1)" stroke-width="1"/>'
            f'<text x="22" y="{top_y + 18}" font-family="{_esc(_SANS)}" font-size="12" '
            f'font-weight="700" fill="var(--svg-var-lbl, #1E242B)">{_esc(_short(net_title, 96))}</text>'
            f'{frag}</g>'
        )
    parts.append("</svg>")
    return "".join(parts)
