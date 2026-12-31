"""Orthogonal FBD wire routing and SVG fragments."""

from __future__ import annotations

from open_zba.model import Diagram
from open_zba.render_svg_base import (
    _MONO,
    MAX_CANVAS_HEIGHT,
    MAX_CANVAS_WIDTH,
    _esc,
    _short,
)


def _draw_fbd_wires(
    diagram: Diagram,
    positions: dict[str, tuple[int, int]],
    widths: dict[str, int],
    heights: dict[str, int],
    pad_y: int,
) -> tuple[list[str], int, int, dict[str, list], dict[int, int]]:
    # Orthogonal wiring layer (behind boxes): deduped, cut stubs, column-safe trunks & inter-row channels
    seen_wires: set[tuple[str, str, str, bool]] = set()
    active_wires = []
    for conn in diagram.connections:
        if conn.source_block == conn.target_block:
            continue
        if conn.source_block not in positions or conn.target_block not in positions:
            continue
        wkey = (conn.source_block, conn.target_block, conn.target_pin, bool(conn.negate))
        if wkey in seen_wires:
            continue
        seen_wires.add(wkey)
        active_wires.append(conn)

    in_by_target: dict[str, list] = {}
    out_by_source: dict[str, list] = {}
    for conn in active_wires:
        in_by_target.setdefault(conn.target_block, []).append(conn)
        if not conn.is_cut:
            out_by_source.setdefault(conn.source_block, []).append(conn)

    pin_y_map: dict[int, int] = {}
    for conns in in_by_target.values():
        n = len(conns)
        for idx, conn in enumerate(conns):
            if n == 1:
                pin_y_map[id(conn)] = 46
            else:
                pin_y_map[id(conn)] = int(28 + (38 * idx) / max(1, n - 1))

    # Group blocks into X-bands and place vertical fan-out trunks strictly past band max right edge
    band_max_right: dict[int, int] = {}
    for bid, (bx, _by) in positions.items():
        band = bx // 140
        right = bx + widths[bid]
        if right > band_max_right.get(band, 0):
            band_max_right[band] = right

    trunk_x_map: dict[str, int] = {}
    gutter_lane: dict[int, int] = {}
    for src_id in out_by_source:
        sx_pos = positions[src_id][0]
        band = sx_pos // 140
        base_x = band_max_right.get(band, sx_pos + widths[src_id]) + 12
        lane = gutter_lane.get(band, 0)
        gutter_lane[band] = lane + 1
        trunk_x_map[src_id] = min(MAX_CANVAS_WIDTH - 12, base_x + (lane % 6) * 5)

    def _hits_any_block(y_val: int, x1: int, x2: int, skip: tuple[str, str]) -> bool:
        lo_x, hi_x = min(x1, x2), max(x1, x2)
        for bid, (bx, by) in positions.items():
            if bid in skip:
                continue
            if lo_x < bx + widths[bid] + 2 and hi_x > bx - 2 and by - 2 <= y_val <= by + heights[bid] + 6:
                return True
        return False

    def _pick_clear_channel(
        x1: int,
        x2: int,
        skip: tuple[str, str],
        src_y: int,
        dst_y: int,
        src_h: int,
        dst_h: int,
        sy_val: int,
        ty_val: int,
        offset: int = 0,
    ) -> int:
        candidates: list[int] = []
        if abs(ty_val - sy_val) > max(src_h, dst_h):
            candidates.append((min(src_y, dst_y) + max(src_h, dst_h) + max(src_y, dst_y)) // 2 + offset)
        candidates.append(max(pad_y - 16, min(src_y, dst_y) - 16 - offset))
        candidates.append(min(MAX_CANVAS_HEIGHT - 16, max(src_y + src_h, dst_y + dst_h) + 18 + offset))
        for cy in candidates:
            if not _hits_any_block(cy, x1, x2, skip):
                return cy
        return candidates[-1]

    parts: list[str] = []
    drawn_trunks: set[str] = set()
    drawn_cut_src: set[str] = set()
    lane_index: dict[int, int] = {}
    max_wire_x = 0
    max_wire_y = 0

    for conn in active_wires:
        src = positions[conn.source_block]
        dst = positions[conn.target_block]
        src_h = heights[conn.source_block]
        dst_h = heights[conn.target_block]
        sx, sy = src[0] + widths[conn.source_block], src[1] + 46
        tx, ty = dst[0], dst[1] + pin_y_map[id(conn)]

        # Cut-connector stub rendering (short labeled stubs instead of sheet-spanning lines)
        if conn.is_cut:
            src_stub_key = f"{conn.source_block}->{conn.target_block}"
            if src_stub_key not in drawn_cut_src:
                drawn_cut_src.add(src_stub_key)
                parts.append(
                    f'<g class="cut-stub">'
                    f'<line x1="{sx}" y1="{sy}" x2="{sx + 10}" y2="{sy}" '
                    'stroke="var(--svg-wire, #525D6B)" stroke-width="1.4" stroke-dasharray="3 2"/>'
                    f'<text x="{sx + 12}" y="{sy + 3}" font-family="{_esc(_MONO)}" font-size="8.5" '
                    f'fill="var(--svg-pin-lbl, #525D6B)">&#9656; {_esc(_short(conn.target_block, 6))}</text>'
                    '</g>'
                )
            parts.append(
                f'<g class="cut-stub">'
                f'<line x1="{max(4, tx - 10)}" y1="{ty}" x2="{tx}" y2="{ty}" '
                'stroke="var(--svg-wire, #525D6B)" stroke-width="1.4" stroke-dasharray="3 2"/>'
                f'<text x="{max(4, tx - 12)}" y="{ty + 3}" text-anchor="end" font-family="{_esc(_MONO)}" '
                f'font-size="8.5" fill="var(--svg-pin-lbl, #525D6B)">{_esc(_short(conn.source_block, 6))} &#9656;</text>'
                '</g>'
            )
            if conn.negate:
                parts.append(
                    f'<circle cx="{tx - 4}" cy="{ty}" r="3.5" '
                    'fill="var(--svg-bg, #FFFFFF)" stroke="var(--svg-wire, #525D6B)" stroke-width="1.5"/>'
                )
            continue

        conns_from_src = out_by_source[conn.source_block]
        is_fanout = len(conns_from_src) >= 2
        trunk_x = trunk_x_map[conn.source_block]
        skip_ids = (conn.source_block, conn.target_block)

        if is_fanout and conn.source_block not in drawn_trunks:
            drawn_trunks.add(conn.source_block)
            parts.append(
                f'<line x1="{sx}" y1="{sy}" x2="{trunk_x}" y2="{sy}" '
                'stroke="var(--svg-wire, #525D6B)" stroke-width="1.6"/>'
            )
            parts.append(
                f'<circle cx="{trunk_x}" cy="{sy}" r="2.5" fill="var(--svg-wire, #525D6B)"/>'
            )
            max_wire_x = max(max_wire_x, trunk_x)
            max_wire_y = max(max_wire_y, sy)

        if is_fanout:
            # Always start branch path strictly at (trunk_x, sy) so it never floats disconnected
            if tx > trunk_x + 8:
                if _hits_any_block(ty, trunk_x, tx, skip_ids) or _hits_any_block(sy, trunk_x, trunk_x, skip_ids):
                    entry_x = max(12, tx - 14)
                    ch_y = _pick_clear_channel(trunk_x, entry_x, skip_ids, src[1], dst[1], src_h, dst_h, sy, ty)
                    d = f"M {trunk_x} {sy} L {trunk_x} {ch_y} L {entry_x} {ch_y} L {entry_x} {ty} L {tx} {ty}"
                    max_wire_y = max(max_wire_y, ch_y)
                else:
                    d = f"M {trunk_x} {sy} L {trunk_x} {ty} L {tx} {ty}"
            else:
                bucket = max(src[1], dst[1]) // 48
                lane = lane_index.get(bucket, 0)
                lane_index[bucket] = lane + 1
                offset = (lane % 4) * 5
                entry_x = max(12, tx - 14 - offset)
                ch_y = _pick_clear_channel(trunk_x, entry_x, skip_ids, src[1], dst[1], src_h, dst_h, sy, ty, offset=offset)
                d = f"M {trunk_x} {sy} L {trunk_x} {ch_y} L {entry_x} {ch_y} L {entry_x} {ty} L {tx} {ty}"
                max_wire_y = max(max_wire_y, ch_y)
        elif tx > sx + 8:
            mx = max(sx + 8, min(tx - 8, (sx + tx) // 2))
            if _hits_any_block(ty, mx, tx, skip_ids) or _hits_any_block(sy, sx, mx, skip_ids):
                entry_x = max(12, tx - 14)
                ch_y = _pick_clear_channel(mx, entry_x, skip_ids, src[1], dst[1], src_h, dst_h, sy, ty)
                d = f"M {sx} {sy} L {mx} {sy} L {mx} {ch_y} L {entry_x} {ch_y} L {entry_x} {ty} L {tx} {ty}"
                max_wire_y = max(max_wire_y, ch_y)
            else:
                d = f"M {sx} {sy} L {mx} {sy} L {mx} {ty} L {tx} {ty}"
            max_wire_x = max(max_wire_x, mx)
        else:
            bucket = max(src[1], dst[1]) // 48
            lane = lane_index.get(bucket, 0)
            lane_index[bucket] = lane + 1
            offset = (lane % 4) * 5
            exit_x = min(MAX_CANVAS_WIDTH - 10, sx + 14 + offset)
            entry_x = max(12, tx - 14 - offset)
            ch_y = _pick_clear_channel(exit_x, entry_x, skip_ids, src[1], dst[1], src_h, dst_h, sy, ty, offset=offset)
            d = f"M {sx} {sy} L {exit_x} {sy} L {exit_x} {ch_y} L {entry_x} {ch_y} L {entry_x} {ty} L {tx} {ty}"
            max_wire_x = max(max_wire_x, exit_x)
            max_wire_y = max(max_wire_y, ch_y)

        parts.append(
            f'<path d="{d}" fill="none" stroke="var(--svg-wire, #525D6B)" stroke-width="1.6"/>'
        )
        if conn.negate:
            parts.append(
                f'<circle cx="{tx - 4}" cy="{ty}" r="3.5" '
                'fill="var(--svg-bg, #FFFFFF)" stroke="var(--svg-wire, #525D6B)" stroke-width="1.5"/>'
            )

    return parts, max_wire_x, max_wire_y, in_by_target, pin_y_map
