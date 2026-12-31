"""SVG renderer for translated LAD networks."""

from __future__ import annotations

from open_zba.fbd_to_lad import LadExpr, LadNetwork, translate_fbd_to_lad
from open_zba.model import Diagram
from open_zba.render_svg_base import (
    _MONO,
    _SANS,
    HEADER_HEIGHT,
    MAX_CANVAS_HEIGHT,
    MAX_CANVAS_WIDTH,
    MIN_LAD_WIDTH,
    _esc,
    _fallback_card,
    _short,
    _svg_header,
    _svg_open,
)


def _lad_expr_measure(expr: LadExpr | None) -> tuple[int, int]:
    if expr is None or expr.kind == "true":
        return 64, 1
    if expr.kind == "contact":
        return 84, 1
    kids = [_lad_expr_measure(c) for c in expr.children]
    if not kids:
        return 64, 1
    if expr.kind == "series":
        return sum(k[0] for k in kids), max(k[1] for k in kids)
    return max(k[0] for k in kids) + 28, sum(k[1] for k in kids)

def _lad_expr_draw(expr: LadExpr | None, x: int, y: int, row_h: int, width: int | None = None) -> tuple[str, int]:
    wire = "var(--svg-wire, #525D6B)"
    ink = "var(--svg-sym, #1E242B)"
    if expr is None or expr.kind == "true":
        want = width or 64
        return (
            f'<line x1="{x}" y1="{y}" x2="{x + want}" y2="{y}" stroke="{wire}" stroke-width="1.6"/>',
            want,
        )
    if expr.kind == "contact" and expr.contact is not None:
        c = expr.contact
        want = width or 84
        cx = x + want // 2
        if (c.opcode or "").upper() in ("AI", "NAI", "AM", "ANALOG_CONTACT"):
            lbl = _short(c.label or c.block_id, 13)
            out = (
                f'<line x1="{x}" y1="{y}" x2="{cx - 28}" y2="{y}" stroke="{wire}" stroke-width="1.6"/>'
                f'<line x1="{cx + 28}" y1="{y}" x2="{x + want}" y2="{y}" stroke="{wire}" stroke-width="1.6"/>'
                f'<rect x="{cx - 28}" y="{y - 11}" width="56" height="22" rx="4" '
                f'fill="var(--svg-box-hdr, #E8EDF3)" stroke="{ink}" stroke-width="1.4"/>'
                f'<text x="{cx}" y="{y + 4}" text-anchor="middle" font-family="{_esc(_MONO)}" '
                f'font-size="9.5" font-weight="600" fill="var(--svg-var-lbl, #1E242B)">'
                f'<title>{_esc(c.block_id)} ({_esc(c.opcode)}) {_esc(c.label)}</title>{_esc(lbl)}</text>'
            )
            return out, want
        out = (
            f'<line x1="{x}" y1="{y}" x2="{cx - 12}" y2="{y}" stroke="{wire}" stroke-width="1.6"/>'
            f'<line x1="{cx + 12}" y1="{y}" x2="{x + want}" y2="{y}" stroke="{wire}" stroke-width="1.6"/>'
            f'<rect x="{cx - 12}" y="{y - 12}" width="24" height="24" fill="var(--svg-bg, #FFFFFF)"/>'
            f'<line x1="{cx - 10}" y1="{y - 12}" x2="{cx - 10}" y2="{y + 12}" stroke="{ink}" stroke-width="2"/>'
            f'<line x1="{cx + 10}" y1="{y - 12}" x2="{cx + 10}" y2="{y + 12}" stroke="{ink}" stroke-width="2"/>'
        )
        if c.negated:
            out += f'<line x1="{cx - 8}" y1="{y + 10}" x2="{cx + 8}" y2="{y - 10}" stroke="{ink}" stroke-width="1.6"/>'
        lbl = _short(c.label or c.block_id, 13)
        out += (
            f'<text x="{cx}" y="{y - 16}" text-anchor="middle" font-family="{_esc(_MONO)}" '
            f'font-size="10" font-weight="600" fill="var(--svg-var-lbl, #1E242B)">'
            f'<title>{_esc(c.block_id)} ({_esc(c.opcode)}) {_esc(c.label)}</title>{_esc(lbl)}</text>'
        )
        if c.label and c.label != c.block_id and c.block_id not in c.label:
            out += (
                f'<text x="{cx}" y="{y + 23}" text-anchor="middle" font-family="{_esc(_MONO)}" '
                f'font-size="9" fill="var(--svg-pin-lbl, #525D6B)">{_esc(_short(c.block_id, 12))}</text>'
            )
        return out, want
    nat_w, _ = _lad_expr_measure(expr)
    total_w = width or nat_w
    out = ""
    if expr.kind == "series":
        cx = x
        for idx, sub in enumerate(expr.children):
            sw, _ = _lad_expr_measure(sub)
            svg, used = _lad_expr_draw(sub, cx, y, row_h, sw)
            out += svg
            cx += used
            if idx == len(expr.children) - 1 and cx - x < total_w:
                out += f'<line x1="{cx}" y1="{y}" x2="{x + total_w}" y2="{y}" stroke="{wire}" stroke-width="1.6"/>'
                cx = x + total_w
        return out, max(total_w, cx - x)
    # parallel
    inner_w = total_w - 28
    ry = y
    first_y = last_y = y
    for i, sub in enumerate(expr.children):
        svg, _ = _lad_expr_draw(sub, x + 14, ry, row_h, inner_w)
        out += svg
        if i == 0:
            first_y = ry
        last_y = ry
        ry += _lad_expr_measure(sub)[1] * row_h
    out += (
        f'<line x1="{x}" y1="{y}" x2="{x + 14}" y2="{y}" stroke="{wire}" stroke-width="1.6"/>'
        f'<line x1="{x + 14}" y1="{first_y}" x2="{x + 14}" y2="{last_y}" stroke="{wire}" stroke-width="1.6"/>'
        f'<line x1="{x + total_w - 14}" y1="{first_y}" x2="{x + total_w - 14}" y2="{last_y}" '
        f'stroke="{wire}" stroke-width="1.6"/>'
        f'<line x1="{x + total_w - 14}" y1="{y}" x2="{x + total_w}" y2="{y}" stroke="{wire}" stroke-width="1.6"/>'
    )
    return out, total_w

def render_lad_networks_svg(
    diagram: Diagram,
    *,
    title: str = "",
    networks: list[LadNetwork] | None = None,
) -> str:
    """Render numbered IEC 61131-3 LAD networks lowered from a LOGO! FBD diagram."""
    label = title or diagram.name or "IEC 61131-3 LAD"
    nets = networks if networks is not None else translate_fbd_to_lad(diagram)
    if not nets:
        return _fallback_card(
            title=label,
            badge="LAD",
            heading="No Convertible LAD Networks",
            detail="Diagram contains 0 output coils or function block targets.",
        )

    nets = nets[:32]
    row_h = 54
    banner_h = 26
    left_rail = 24
    max_logic_w = 180
    net_layouts: list[tuple[LadNetwork, int, int]] = []
    total_h = HEADER_HEIGHT + 16
    for net in nets:
        pw, pr = _lad_expr_measure(net.expr)
        pin_rows = pr
        max_w = pw
        for _, pexpr in net.extra_pins[:4]:
            ew, er = _lad_expr_measure(pexpr)
            max_w = max(max_w, ew)
            pin_rows += er
        max_logic_w = max(max_logic_w, max_w)
        body_h = max(72, pin_rows * row_h + 24)
        net_layouts.append((net, body_h, pin_rows))
        total_h += banner_h + body_h + 14

    right_target_w = 176
    w = max(MIN_LAD_WIDTH, min(MAX_CANVAS_WIDTH, left_rail + 24 + max_logic_w + right_target_w + 56))
    right_rail = w - 24
    h = min(MAX_CANVAS_HEIGHT, max(200, total_h + 16))
    wire = "var(--svg-wire, #525D6B)"
    ink = "var(--svg-sym, #1E242B)"

    parts = [
        _svg_open(w, h, css_class="logic-svg lad-svg"),
        _svg_header(w, label, "LAD"),
    ]
    cur_y = HEADER_HEIGHT + 14
    for net, body_h, _ in net_layouts:
        if cur_y + banner_h + body_h > MAX_CANVAS_HEIGHT - 12:
            break
        # Numbered network banner
        parts.append(
            f'<g class="lad-net">'
            f'<rect x="12" y="{cur_y}" width="{w - 24}" height="{banner_h}" '
            'fill="var(--svg-box-hdr, #E8EDF3)" stroke="var(--svg-box-stroke, #CBD5E1)" stroke-width="1"/>'
            f'<text x="22" y="{cur_y + 17}" font-family="{_esc(_SANS)}" font-size="11.5" '
            f'font-weight="700" fill="var(--svg-var-lbl, #1E242B)">{_esc(_short(net.title, 88))}</text>'
        )
        net_top = cur_y + banner_h
        net_bot = net_top + body_h
        # Per-network power rails
        parts.append(
            f'<line x1="{left_rail}" y1="{net_top + 4}" x2="{left_rail}" y2="{net_bot - 4}" '
            'stroke="var(--svg-rail, #1E242B)" stroke-width="2.5"/>'
            f'<line x1="{right_rail}" y1="{net_top + 4}" x2="{right_rail}" y2="{net_bot - 4}" '
            'stroke="var(--svg-rail, #1E242B)" stroke-width="2.5"/>'
        )
        primary_y = net_top + 36
        if net.target_kind == "coil":
            coil_x = right_rail - 76
            svg, used = _lad_expr_draw(net.expr, left_rail, primary_y, row_h, None)
            parts.append(svg)
            if (net.target_opcode or "").upper() in ("AQ", "NAQ", "AM", "ANALOG_COIL"):
                parts.append(
                    f'<line x1="{left_rail + used}" y1="{primary_y}" x2="{coil_x - 32}" y2="{primary_y}" '
                    f'stroke="{wire}" stroke-width="1.6"/>'
                    f'<line x1="{coil_x + 32}" y1="{primary_y}" x2="{right_rail}" y2="{primary_y}" '
                    f'stroke="{wire}" stroke-width="1.6"/>'
                    f'<rect x="{coil_x - 32}" y="{primary_y - 11}" width="64" height="22" rx="4" '
                    f'fill="var(--svg-box-hdr, #E8EDF3)" stroke="{ink}" stroke-width="1.4"/>'
                    f'<text x="{coil_x}" y="{primary_y + 4}" text-anchor="middle" font-family="{_esc(_MONO)}" '
                    f'font-size="10" font-weight="700" fill="var(--svg-var-lbl, #1E242B)">'
                    f'{_esc(_short(net.target_id, 12))}</text>'
                )
            else:
                parts.append(
                    f'<line x1="{left_rail + used}" y1="{primary_y}" x2="{coil_x - 16}" y2="{primary_y}" '
                    f'stroke="{wire}" stroke-width="1.6"/>'
                    f'<line x1="{coil_x + 16}" y1="{primary_y}" x2="{right_rail}" y2="{primary_y}" '
                    f'stroke="{wire}" stroke-width="1.6"/>'
                    f'<path d="M {coil_x - 8} {primary_y - 13} Q {coil_x - 20} {primary_y} {coil_x - 8} {primary_y + 13}" '
                    f'fill="none" stroke="{ink}" stroke-width="2"/>'
                    f'<path d="M {coil_x + 8} {primary_y - 13} Q {coil_x + 20} {primary_y} {coil_x + 8} {primary_y + 13}" '
                    f'fill="none" stroke="{ink}" stroke-width="2"/>'
                    f'<text x="{coil_x}" y="{primary_y - 18}" text-anchor="middle" font-family="{_esc(_MONO)}" '
                    f'font-size="10.5" font-weight="700" fill="var(--svg-var-lbl, #1E242B)">'
                    f'{_esc(_short(net.target_id, 14))}</text>'
                )
            if net.target_name and net.target_name != net.target_id:
                parts.append(
                    f'<text x="{coil_x}" y="{primary_y + 26}" text-anchor="middle" font-family="{_esc(_MONO)}" '
                    f'font-size="9.5" fill="var(--svg-pin-lbl, #525D6B)">'
                    f'{_esc(_short(net.target_name, 18))}</text>'
                )
        else:
            # IEC 61131-3 function block box on the right with named input pins
            fb_w = 136
            fb_x = right_rail - fb_w - 28
            pins = [(net.primary_pin or "EN", net.expr), *list(net.extra_pins[:4])]
            fb_h = max(48, len(pins) * 28 + 26)
            fb_y = net_top + 14
            # Draw box header + body
            parts.append(
                f'<rect x="{fb_x}" y="{fb_y}" width="{fb_w}" height="{fb_h}" '
                f'fill="var(--svg-box, #FFFFFF)" stroke="{ink}" stroke-width="1.6"/>'
                f'<rect x="{fb_x}" y="{fb_y}" width="{fb_w}" height="20" '
                'fill="var(--svg-box-hdr, #E2E8F0)" stroke="var(--svg-box-stroke, #525D6B)" stroke-width="1"/>'
                f'<text x="{fb_x + fb_w // 2}" y="{fb_y + 14}" text-anchor="middle" font-family="{_esc(_MONO)}" '
                f'font-size="10.5" font-weight="700" fill="var(--svg-var-lbl, #1E242B)">'
                f'{_esc(_short(net.target_opcode, 12))} {_esc(_short(net.target_id, 10))}</text>'
            )
            if net.param_badge:
                parts.append(
                    f'<text x="{fb_x + fb_w // 2}" y="{fb_y + fb_h - 8}" text-anchor="middle" '
                    f'font-family="{_esc(_MONO)}" font-size="9.5" fill="var(--svg-pin-lbl, #525D6B)">'
                    f'{_esc(_short(net.param_badge, 18))}</text>'
                )
            # Connect right rail from first pin level
            pin_y = primary_y
            parts.append(
                f'<line x1="{fb_x + fb_w}" y1="{fb_y + 34}" x2="{right_rail}" y2="{fb_y + 34}" '
                f'stroke="{wire}" stroke-width="1.6"/>'
            )
            for idx, (pname, pexpr) in enumerate(pins):
                svg, used = _lad_expr_draw(pexpr, left_rail, pin_y, row_h, None)
                parts.append(svg)
                box_pin_y = fb_y + 34 + idx * 26
                if abs(pin_y - box_pin_y) <= 2:
                    parts.append(
                        f'<line x1="{left_rail + used}" y1="{pin_y}" x2="{fb_x}" y2="{box_pin_y}" '
                        f'stroke="{wire}" stroke-width="1.6"/>'
                    )
                else:
                    mx = max(left_rail + used + 8, fb_x - 16 - (idx % 3) * 6)
                    parts.append(
                        f'<path d="M {left_rail + used} {pin_y} L {mx} {pin_y} L {mx} {box_pin_y} L {fb_x} {box_pin_y}" '
                        f'fill="none" stroke="{wire}" stroke-width="1.6"/>'
                    )
                parts.append(
                    f'<text x="{fb_x + 8}" y="{box_pin_y + 4}" font-family="{_esc(_MONO)}" '
                    f'font-size="9.5" font-weight="600" fill="var(--svg-var-lbl, #1E242B)">{_esc(pname)}</text>'
                )
                pin_y += _lad_expr_measure(pexpr)[1] * row_h

        parts.append("</g>")
        cur_y = net_bot + 12

    parts.append("</svg>")
    return "".join(parts)
