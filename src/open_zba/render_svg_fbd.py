"""FBD SVG diagram renderer."""

from __future__ import annotations

from open_zba.model import BlockNode, Diagram
from open_zba.render_svg_base import (
    _MONO,
    _MULTI_PIN_LABELS,
    HEADER_HEIGHT,
    MAX_CANVAS_HEIGHT,
    MAX_CANVAS_WIDTH,
    _block_badge,
    _block_box_height,
    _block_box_width,
    _display_block_title,
    _draw_block_box,
    _esc,
    _fallback_card,
    _short,
    _svg_header,
    _svg_open,
)
from open_zba.render_svg_fbd_layout import _position_fbd_blocks
from open_zba.render_svg_wires import _draw_fbd_wires as _route_fbd_wires


def _layout_and_draw_fbd_fragment(
    diagram: Diagram,
    *,
    offset_y: int = HEADER_HEIGHT + 32,
    pad_x: int = 48,
    pad_y_bottom: int = 40,
    include_comments: bool = True,
) -> tuple[str, int, int]:
    """Lay out and draw FBD blocks and wires starting at ``offset_y``.

    Returns ``(svg_fragment, content_width, content_bottom_y)``.
    """
    bh_base = 74
    # Deduplicate blocks by id preserving first occurrence
    unique_blocks: list[BlockNode] = []
    seen_blk_ids: set[str] = set()
    for blk in diagram.blocks:
        if blk.id in seen_blk_ids:
            continue
        seen_blk_ids.add(blk.id)
        unique_blocks.append(blk)

    cols = max(1, min(6, max(3, int(len(unique_blocks) ** 0.5 + 0.99))))
    pad_y = offset_y

    badges: dict[str, str] = {blk.id: _block_badge(diagram, blk) for blk in unique_blocks}
    widths: dict[str, int] = {blk.id: _block_box_width(blk, badges[blk.id]) for blk in unique_blocks}
    heights: dict[str, int] = {
        blk.id: _block_box_height(widths[blk.id], bh_base, badges[blk.id] or blk.comment)
        for blk in unique_blocks
    }
    max_bw = max(widths.values(), default=124)
    max_bh = max(heights.values(), default=bh_base)

    positions = _position_fbd_blocks(
        diagram, unique_blocks, widths, heights, cols, max_bw, max_bh, pad_x, pad_y
    )

    parts, max_wire_x, max_wire_y, in_by_target, pin_y_map = _route_fbd_wires(
        diagram, positions, widths, heights, pad_y
    )

    # Block layer (adaptive widths + heights + subtle pin labels on multi-pin special blocks)
    for blk in unique_blocks:
        bx, by = positions[blk.id]
        bw_cur = widths[blk.id]
        bh_cur = heights[blk.id]
        if by + bh_cur > MAX_CANVAS_HEIGHT:
            break
        badge = badges[blk.id]
        jump_target = (
            str(blk.params.get("udf_diagram") or "")
            if (blk.opcode or "").upper() == "UDF" and isinstance(blk.params, dict)
            else ""
        )
        parts.append(
            _draw_block_box(
                bx,
                by,
                bw_cur,
                bh_cur,
                title=blk.opcode or blk.id,
                body_label=_display_block_title(blk),
                sub_label=badge or blk.comment,
                jump_target=jump_target,
            )
        )
        pin_names = _MULTI_PIN_LABELS.get(blk.opcode)
        conns_in = in_by_target.get(blk.id, [])
        if pin_names and conns_in:
            for idx, conn in enumerate(conns_in[: len(pin_names)]):
                plbl = pin_names[idx]
                py = by + pin_y_map[id(conn)] + 3
                parts.append(
                    f'<text x="{bx + 4}" y="{py}" font-family="{_esc(_MONO)}" font-size="8.5" '
                    f'fill="var(--svg-pin-lbl, #525D6B)">{_esc(plbl)}</text>'
                )

    max_x = max(760, max_wire_x + 28)
    max_y = max(offset_y + 120, max_wire_y + 24)
    for bid, (gx, gy) in positions.items():
        max_x = max(max_x, gx + widths[bid] + pad_x)
        max_y = max(max_y, gy + heights[bid] + pad_y_bottom)

    if include_comments:
        attached_comments = {b.comment.strip().lower() for b in unique_blocks if b.comment and b.comment.strip()}
        free_comments = [
            note
            for note in diagram.comments
            if note.text and note.text.strip().lower() not in attached_comments
        ]
        comment_y = max_y
        if free_comments:
            for idx, note in enumerate(free_comments[:6]):
                ny = comment_y + idx * 20
                if ny > MAX_CANVAS_HEIGHT - 12:
                    break
                parts.append(
                    f'<text x="32" y="{ny}" font-family="{_esc(_MONO)}" font-size="10.5" '
                    f'fill="var(--svg-pin-lbl, #525D6B)">// {_esc(_short(note.text, 90))}</text>'
                )
            max_y += min(6, len(free_comments)) * 22 + 16

    return "".join(parts), max_x, max_y

def render_fbd_svg(diagram: Diagram, *, title: str = "") -> str:
    """Render a LOGO! FBD (``.lsc``) diagram as an ISA-101.01 SVG."""
    label = title or diagram.name or "FBD Diagram"
    if not diagram.blocks and not diagram.comments and not diagram.cut_connectors:
        return _fallback_card(
            title=label,
            badge="FBD",
            heading="No Graphical Block Figures Extracted",
            detail="Cleartext stream parsed to EOF with 0 BlockFigure entries.",
        )

    body_svg, max_x, max_y = _layout_and_draw_fbd_fragment(
        diagram,
        offset_y=HEADER_HEIGHT + 32,
        pad_x=48,
        pad_y_bottom=52,
        include_comments=True,
    )
    if diagram.cut_connectors:
        max_y += 28

    w = min(MAX_CANVAS_WIDTH, max_x)
    h = min(MAX_CANVAS_HEIGHT, max(HEADER_HEIGHT + 160, max_y))
    parts = [_svg_open(w, h, css_class="logic-svg fbd-svg"), _svg_header(w, label, "FBD"), body_svg]

    if diagram.cut_connectors:
        cy = min(MAX_CANVAS_HEIGHT - 14, h - 14)
        parts.append(
            f'<text x="32" y="{cy}" font-family="{_esc(_MONO)}" font-size="10.5" '
            f'fill="var(--svg-pin-lbl, #525D6B)">'
            f'Cut connectors: {len(diagram.cut_connectors)}</text>'
        )

    parts.append("</svg>")
    return "".join(parts)
