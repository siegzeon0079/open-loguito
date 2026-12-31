"""Native KOP and basic LAD SVG renderers."""

from __future__ import annotations

from open_zba.model import BlockNode, Diagram
from open_zba.render_svg_base import (
    _LAD_COILS,
    _LAD_MAX_DEPTH,
    _LAD_MAX_RUNGS,
    _LAD_PARALLEL,
    _LAD_SERIES,
    _LAD_SOURCES,
    _LAD_TIMERS,
    _MONO,
    HEADER_HEIGHT,
    MAX_CANVAS_HEIGHT,
    MIN_LAD_WIDTH,
    _block_badge,
    _esc,
    _fallback_card,
    _short,
    _svg_header,
    _svg_open,
)


class _NotConvertible(Exception):
    """Raised when a diagram cannot be faithfully expressed as ladder rungs."""

def derive_lad_rungs(diagram: Diagram) -> list[tuple[BlockNode, tuple]] | None:
    """Derive ladder rungs strictly from real connections, or ``None`` if not faithful.

    Each rung is ``(sink_block, expr)`` where ``expr`` is a nested tuple:
    ``("c", block, negated)``, ``("s", [exprs])`` or ``("p", [exprs])``.
    """
    if diagram.cut_connectors or not diagram.blocks or not diagram.connections:
        return None
    by_id = {b.id: b for b in diagram.blocks}
    incoming: dict[str, list] = {}
    for c in diagram.connections:
        incoming.setdefault(c.target_block, []).append(c)

    def expr_of(edge, depth: int, seen: frozenset) -> tuple:
        if depth > _LAD_MAX_DEPTH:
            raise _NotConvertible
        src = by_id.get(edge.source_block)
        if src is None or src.id in seen:
            raise _NotConvertible
        op = src.opcode
        neg = bool(edge.negate)
        if op in _LAD_SOURCES or op in _LAD_TIMERS:
            return ("c", src, neg)
        if op == "NOT":
            ins = incoming.get(src.id, [])
            if len(ins) != 1:
                raise _NotConvertible
            inner = expr_of(ins[0], depth + 1, seen | {src.id})
            if inner[0] != "c":
                raise _NotConvertible
            return ("c", inner[1], (not inner[2]) != neg)
        if op in _LAD_SERIES or op in _LAD_PARALLEL:
            if neg or op in ("NAND", "NAND&", "NOR"):
                raise _NotConvertible
            ins = incoming.get(src.id, [])
            if len(ins) < 2:
                raise _NotConvertible
            subs = [expr_of(e, depth + 1, seen | {src.id}) for e in ins]
            return ("s" if op in _LAD_SERIES else "p", subs)
        raise _NotConvertible

    rungs: list[tuple[BlockNode, tuple]] = []
    try:
        for blk in diagram.blocks:
            if blk.opcode not in _LAD_COILS and blk.opcode not in _LAD_TIMERS:
                continue
            ins = incoming.get(blk.id, [])
            if not ins:
                continue
            if len(ins) != 1:
                raise _NotConvertible
            rungs.append((blk, expr_of(ins[0], 0, frozenset({blk.id}))))
    except _NotConvertible:
        return None
    if not rungs or len(rungs) > _LAD_MAX_RUNGS:
        return None
    return rungs

def _lad_contact(x: int, y: int, blk: BlockNode, neg: bool) -> tuple[str, int]:
    """Emit a NO ``-| |-`` or NC ``-|/|-`` contact centered at ``x``; returns (svg, width)."""
    ink = "var(--svg-sym, #1E242B)"
    out = (
        f'<rect x="{x - 12}" y="{y - 13}" width="24" height="26" fill="var(--svg-bg, #FFFFFF)"/>'
        f'<line x1="{x - 10}" y1="{y - 13}" x2="{x - 10}" y2="{y + 13}" stroke="{ink}" stroke-width="2"/>'
        f'<line x1="{x + 10}" y1="{y - 13}" x2="{x + 10}" y2="{y + 13}" stroke="{ink}" stroke-width="2"/>'
    )
    if neg:
        out += f'<line x1="{x - 8}" y1="{y + 11}" x2="{x + 8}" y2="{y - 11}" stroke="{ink}" stroke-width="1.6"/>'
    label = _short(blk.name or blk.id, 14)
    out += (
        f'<text x="{x}" y="{y - 18}" text-anchor="middle" font-family="{_esc(_MONO)}" '
        f'font-size="10.5" font-weight="600" fill="var(--svg-var-lbl, #1E242B)">'
        f'<title>{_esc(blk.id)} {_esc(blk.name)}</title>{_esc(label)}</text>'
    )
    if blk.name and blk.name != blk.id:
        out += (
            f'<text x="{x}" y="{y + 26}" text-anchor="middle" font-family="{_esc(_MONO)}" '
            f'font-size="9.5" fill="var(--svg-pin-lbl, #525D6B)">{_esc(_short(blk.id, 14))}</text>'
        )
    return out, 72

def _lad_measure(expr: tuple) -> tuple[int, int]:
    """Return ``(width, height_rows)`` of an expression."""
    kind = expr[0]
    if kind == "c":
        return 72, 1
    parts = [_lad_measure(e) for e in expr[1]]
    if kind == "s":
        return sum(p[0] for p in parts), max(p[1] for p in parts)
    return max(p[0] for p in parts) + 24, sum(p[1] for p in parts)

def _lad_draw(expr: tuple, x: int, y: int, row_h: int, width: int | None = None) -> tuple[str, int]:
    """Draw ``expr`` starting at left edge ``x`` on row center ``y``; returns (svg, total_width)."""
    wire = "var(--svg-wire, #525D6B)"
    kind = expr[0]
    if kind == "c":
        sym, w = _lad_contact(x + 36, y, expr[1], expr[2])
        want = width or w
        lines = (
            f'<line x1="{x}" y1="{y}" x2="{x + 24}" y2="{y}" stroke="{wire}" stroke-width="1.6"/>'
            f'<line x1="{x + 48}" y1="{y}" x2="{x + want}" y2="{y}" stroke="{wire}" stroke-width="1.6"/>'
        )
        return lines + sym, want
    total_w, _ = _lad_measure(expr)
    total_w = width or total_w
    out = ""
    if kind == "s":
        cx = x
        for sub in expr[1]:
            sw, _ = _lad_measure(sub)
            svg, used = _lad_draw(sub, cx, y, row_h, sw)
            out += svg
            cx += used
        return out, max(total_w, cx - x)
    # parallel
    inner_w = total_w - 24
    ry = y
    first_y = last_y = y
    for i, sub in enumerate(expr[1]):
        svg, _ = _lad_draw(sub, x + 12, ry, row_h, inner_w)
        out += svg
        if i == 0:
            first_y = ry
        last_y = ry
        ry += _lad_measure(sub)[1] * row_h
    out += (
        f'<line x1="{x}" y1="{y}" x2="{x + 12}" y2="{y}" stroke="{wire}" stroke-width="1.6"/>'
        f'<line x1="{x + 12}" y1="{first_y}" x2="{x + 12}" y2="{last_y}" stroke="{wire}" stroke-width="1.6"/>'
        f'<line x1="{x + total_w - 12}" y1="{first_y}" x2="{x + total_w - 12}" y2="{last_y}" '
        f'stroke="{wire}" stroke-width="1.6"/>'
        f'<line x1="{x + total_w - 12}" y1="{y}" x2="{x + total_w}" y2="{y}" stroke="{wire}" stroke-width="1.6"/>'
    )
    return out, total_w

def render_kop_svg(diagram: Diagram, *, title: str = "", native: bool = False) -> str:
    """Render a LOGO! KOP / Ladder diagram (native ``.lld`` or derived from FBD) as SVG.

    Rungs are derived strictly from real connections. If the diagram cannot be faithfully
    expressed as ladder rungs, a clear fallback card is emitted instead of dummy rungs.
    """
    label = title or diagram.name or "KOP / LAD Diagram"
    if not diagram.blocks and not diagram.power_rails:
        return _fallback_card(
            title=label,
            badge="LAD",
            heading="No Ladder Contacts or Power Rails Extracted",
            detail="Cleartext KOP stream parsed to EOF with 0 BlockFigure entries.",
        )
    rungs = derive_lad_rungs(diagram)
    if rungs is None:
        return _fallback_card(
            title=label,
            badge="LAD",
            heading=(
                "Ladder rungs could not be reconstructed from the extracted wiring"
                if native
                else "Native FBD only - not faithfully convertible to LAD"
            ),
            detail="Complex network (cut connectors, feedback, analog or unsupported blocks).",
        )

    row_h = 56
    pad_top = HEADER_HEIGHT + 28
    left_rail = 24
    coil_w = 150
    layouts = []
    max_logic_w = 72
    total_rows = 0
    for blk, expr in rungs:
        ew, erows = _lad_measure(expr)
        max_logic_w = max(max_logic_w, ew)
        layouts.append((blk, expr, erows))
        total_rows += erows
    w = max(MIN_LAD_WIDTH, left_rail + 24 + max_logic_w + coil_w + 60)
    right_rail = w - 24
    h = min(MAX_CANVAS_HEIGHT, pad_top + total_rows * row_h + 28)
    wire = "var(--svg-wire, #525D6B)"
    ink = "var(--svg-sym, #1E242B)"
    parts = [
        _svg_open(w, h, css_class="logic-svg lad-svg"),
        _svg_header(w, label, "LAD"),
        (f'<line x1="{left_rail}" y1="{pad_top - 10}" x2="{left_rail}" y2="{h - 14}" '
         'stroke="var(--svg-rail, #1E242B)" stroke-width="2.5"/>'),
        (f'<line x1="{right_rail}" y1="{pad_top - 10}" x2="{right_rail}" y2="{h - 14}" '
         'stroke="var(--svg-rail, #1E242B)" stroke-width="2.5"/>'),
    ]
    cy = pad_top + row_h // 2
    for blk, expr, erows in layouts:
        svg, used = _lad_draw(expr, left_rail, cy, row_h, None)
        parts.append(svg)
        coil_x = right_rail - 70
        end_x = left_rail + used
        parts.append(
            f'<line x1="{end_x}" y1="{cy}" x2="{coil_x - 14}" y2="{cy}" stroke="{wire}" stroke-width="1.6"/>'
            f'<line x1="{coil_x + 14}" y1="{cy}" x2="{right_rail}" y2="{cy}" stroke="{wire}" stroke-width="1.6"/>'
        )
        if blk.opcode in _LAD_TIMERS:
            badge = _block_badge(diagram, blk)
            parts.append(
                f'<rect x="{coil_x - 56}" y="{cy - 16}" width="112" height="32" fill="var(--svg-box, #FFFFFF)" '
                f'stroke="{ink}" stroke-width="1.6"/>'
                f'<text x="{coil_x}" y="{cy - 2}" text-anchor="middle" font-family="{_esc(_MONO)}" '
                f'font-size="11" font-weight="700" fill="var(--svg-var-lbl, #1E242B)">{_esc(blk.opcode)}</text>'
                f'<text x="{coil_x}" y="{cy + 11}" text-anchor="middle" font-family="{_esc(_MONO)}" '
                f'font-size="9.5" fill="var(--svg-pin-lbl, #525D6B)">{_esc(_short(badge, 16))}</text>'
            )
        else:
            parts.append(
                f'<path d="M {coil_x - 8} {cy - 13} Q {coil_x - 20} {cy} {coil_x - 8} {cy + 13}" '
                f'fill="none" stroke="{ink}" stroke-width="2"/>'
                f'<path d="M {coil_x + 8} {cy - 13} Q {coil_x + 20} {cy} {coil_x + 8} {cy + 13}" '
                f'fill="none" stroke="{ink}" stroke-width="2"/>'
            )
        parts.append(
            f'<text x="{coil_x}" y="{cy - 22}" text-anchor="middle" font-family="{_esc(_MONO)}" '
            f'font-size="10.5" font-weight="600" fill="var(--svg-var-lbl, #1E242B)">'
            f'<title>{_esc(blk.id)} {_esc(blk.name)}</title>'
            f'{_esc(_short(blk.name or blk.id, 18))}</text>'
        )
        cy += erows * row_h
    parts.append("</svg>")
    return "".join(parts)
