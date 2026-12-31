"""FBD block positioning and wiring geometry."""

from __future__ import annotations

from open_zba.model import BlockNode, Diagram
from open_zba.render_svg_base import (
    MAX_CANVAS_HEIGHT,
    MAX_CANVAS_WIDTH,
    _snap_coords,
)


def _position_fbd_blocks(
    diagram: Diagram,
    unique_blocks: list[BlockNode],
    widths: dict[str, int],
    heights: dict[str, int],
    cols: int,
    max_bw: int,
    max_bh: int,
    pad_x: int,
    pad_y: int,
) -> dict[str, tuple[int, int]]:
    gap_x, gap_y = 76, 60
    positions: dict[str, tuple[int, int]] = {}
    real_pts = [
        (blk.position.x, blk.position.y)
        for blk in unique_blocks
        if blk.position is not None
    ]
    use_real = False
    if len(real_pts) >= 2:
        xs = [p[0] for p in real_pts]
        ys = [p[1] for p in real_pts]
        span_x = max(xs) - min(xs)
        span_y = max(ys) - min(ys)
        use_real = span_x > 10 or span_y > 10

    if use_real:
        min_x = min(p[0] for p in real_pts)
        min_y = min(p[1] for p in real_pts)
        max_rx = max(p[0] for p in real_pts)
        max_ry = max(p[1] for p in real_pts)
        target_w = max(760, min(MAX_CANVAS_WIDTH - pad_x * 2 - max_bw, 2200))
        target_h = max(360, min(MAX_CANVAS_HEIGHT - pad_y - 140 - max_bh, 1900))
        scale_x = min(2.2, target_w / max(1, max_rx - min_x)) if max_rx > min_x else 1.0
        scale_y = min(1.5, target_h / max(1, max_ry - min_y)) if max_ry > min_y else 1.0
        raw_coords: list[tuple[str, int, int]] = []
        for idx, blk in enumerate(unique_blocks):
            if blk.position is not None:
                gx = int(pad_x + (blk.position.x - min_x) * scale_x)
                gy = int(pad_y + (blk.position.y - min_y) * scale_y)
            else:
                col = idx % cols
                row = idx // cols
                gx = pad_x + col * (max_bw + gap_x)
                gy = pad_y + row * (max_bh + gap_y)
            raw_coords.append((blk.id, gx, gy))
        snap_x = _snap_coords([c[1] for c in raw_coords], tolerance=18)
        snap_y = _snap_coords([c[2] for c in raw_coords], tolerance=18)
        placed: list[tuple[int, int, int, int]] = []
        for bid, gx, gy in raw_coords:
            gx = snap_x[gx]
            gy = snap_y[gy]
            bw_cur = widths[bid]
            bh_cur = heights[bid]
            # Nudge downward if overlapping an already placed box
            for _ in range(14):
                hit = any(
                    gx < px + pw + 32
                    and gx + bw_cur + 32 > px
                    and gy < py + ph + 24
                    and gy + bh_cur + 24 > py
                    for px, py, pw, ph in placed
                )
                if not hit:
                    break
                gy += max_bh + 24
            gx = min(MAX_CANVAS_WIDTH - bw_cur - 20, max(16, gx))
            gy = min(MAX_CANVAS_HEIGHT - bh_cur - 48, max(pad_y, gy))
            placed.append((gx, gy, bw_cur, bh_cur))
            positions[bid] = (gx, gy)
        # Stage X-clearance relaxation: preserve clean horizontal gap for forward non-cut edges
        by_id = {b.id: b for b in unique_blocks}
        for _ in range(2):
            for conn in diagram.connections:
                if conn.is_cut or conn.source_block == conn.target_block:
                    continue
                sb = by_id.get(conn.source_block)
                db = by_id.get(conn.target_block)
                if not sb or not db or sb.position is None or db.position is None:
                    continue
                if db.position.x > sb.position.x + 20:
                    sx, sy = positions[sb.id]
                    dx, dy = positions[db.id]
                    min_dx = sx + widths[sb.id] + 44
                    if dx < min_dx and min_dx + widths[db.id] + 20 <= MAX_CANVAS_WIDTH:
                        positions[db.id] = (min_dx, dy)
            # Ensure facing cut-connector stubs have >= 96px clearance so labels never overlap
            for conn in diagram.connections:
                if not conn.is_cut or conn.source_block == conn.target_block:
                    continue
                if conn.source_block not in positions or conn.target_block not in positions:
                    continue
                sx, sy = positions[conn.source_block]
                dx, dy = positions[conn.target_block]
                if sy < dy + heights[conn.target_block] + 12 and dy < sy + heights[conn.source_block] + 12 and dx >= sx:
                    min_dx = sx + widths[conn.source_block] + 96
                    if dx < min_dx and min_dx + widths[conn.target_block] + 20 <= MAX_CANVAS_WIDTH:
                        positions[conn.target_block] = (min_dx, dy)
        # Generalized horizontal cascade de-overlap pass across all positioned blocks
        cut_pairs = {
            (c.source_block, c.target_block)
            for c in diagram.connections
            if c.is_cut and c.source_block != c.target_block
        }
        for _ in range(16):
            moved = False
            ordered_ids = sorted(
                positions.keys(),
                key=lambda bid: (positions[bid][0], positions[bid][1], bid),
            )
            for i in range(len(ordered_ids)):
                b1 = ordered_ids[i]
                x1, y1 = positions[b1]
                w1, h1 = widths[b1], heights[b1]
                for j in range(i + 1, len(ordered_ids)):
                    b2 = ordered_ids[j]
                    x2, y2 = positions[b2]
                    h2 = heights[b2]
                    if y1 < y2 + h2 + 8 and y2 < y1 + h1 + 8:
                        gap = 96 if (b1, b2) in cut_pairs else 32
                        min_x2 = x1 + w1 + gap
                        if x2 < min_x2 and min_x2 + widths[b2] + 20 <= MAX_CANVAS_WIDTH:
                            positions[b2] = (min_x2, y2)
                            moved = True
            if not moved:
                break
        # Deterministic top-to-bottom vertical cascade de-overlap pass
        for _ in range(16):
            moved = False
            ordered_ids = sorted(
                positions.keys(),
                key=lambda bid: (positions[bid][1], positions[bid][0], bid),
            )
            for i in range(len(ordered_ids)):
                b1 = ordered_ids[i]
                x1, y1 = positions[b1]
                w1, h1 = widths[b1], heights[b1]
                for j in range(i + 1, len(ordered_ids)):
                    b2 = ordered_ids[j]
                    x2, y2 = positions[b2]
                    w2 = widths[b2]
                    if x1 < x2 + w2 + 8 and x2 < x1 + w1 + 8:
                        min_y2 = y1 + h1 + 24
                        if y2 < min_y2 and min_y2 + heights[b2] + 24 <= MAX_CANVAS_HEIGHT:
                            positions[b2] = (x2, min_y2)
                            moved = True
            if not moved:
                break
    else:
        for idx, blk in enumerate(unique_blocks):
            col = idx % cols
            row = idx // cols
            gx = pad_x + col * (max_bw + gap_x)
            gy = pad_y + row * (max_bh + gap_y)
            positions[blk.id] = (gx, gy)
        # Vertical cascade de-overlap for fallback grid as well
        for _ in range(16):
            moved = False
            ordered_ids = sorted(
                positions.keys(),
                key=lambda bid: (positions[bid][1], positions[bid][0], bid),
            )
            for i in range(len(ordered_ids)):
                b1 = ordered_ids[i]
                x1, y1 = positions[b1]
                w1, h1 = widths[b1], heights[b1]
                for j in range(i + 1, len(ordered_ids)):
                    b2 = ordered_ids[j]
                    x2, y2 = positions[b2]
                    w2 = widths[b2]
                    if x1 < x2 + w2 + 8 and x2 < x1 + w1 + 8:
                        min_y2 = y1 + h1 + 24
                        if y2 < min_y2 and min_y2 + heights[b2] + 24 <= MAX_CANVAS_HEIGHT:
                            positions[b2] = (x2, min_y2)
                            moved = True
            if not moved:
                break

    return positions
