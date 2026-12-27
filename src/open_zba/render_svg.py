"""Pure-stdlib ISA-101.01 / IEC 61131-3 SVG diagram renderers for open-zba."""

from __future__ import annotations

import html
import re

from open_zba.fbd_to_lad import LadExpr, LadNetwork, translate_fbd_to_lad
from open_zba.model import BlockNode, Diagram, ProjectDossier, UdfBlock, rtf_to_plain_text

MIN_LAD_WIDTH = 960
MAX_CANVAS_WIDTH = 4096
MAX_CANVAS_HEIGHT = 4096
HEADER_HEIGHT = 44

_MONO = 'ui-monospace, "Cascadia Code", "JetBrains Mono", Consolas, monospace'
_SANS = '"Segoe UI", system-ui, -apple-system, Arial, sans-serif'
_CTRL_CHARS_RE = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f]")


def _esc(value: object) -> str:
    """XML/HTML-escape text and strip illegal XML 1.0 control characters."""
    if value is None:
        return ""
    if not isinstance(value, (str, int, float, bool)):
        return ""
    text = _CTRL_CHARS_RE.sub("", str(value))
    if "JSerObject(" in text:
        return ""
    return html.escape(text, quote=True)


def _short(text: str, limit: int = 24) -> str:
    clean = _CTRL_CHARS_RE.sub("", text).strip()
    if len(clean) <= limit:
        return clean
    return clean[: max(1, limit - 1)] + "\u2026"


def _svg_open(width: int, height: int, *, css_class: str = "logic-svg") -> str:
    w = max(320, min(MAX_CANVAS_WIDTH, int(width)))
    h = max(120, min(MAX_CANVAS_HEIGHT, int(height)))
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" class="{_esc(css_class)}" '
        f'width="{w}" height="{h}" viewBox="0 0 {w} {h}" '
        f'data-orig-viewbox="0 0 {w} {h}" data-orig-height="{h}">'
        f'<rect x="0" y="0" width="{w}" height="{h}" fill="var(--svg-bg, #FFFFFF)"/>'
    )


def _svg_header(width: int, title: str, badge: str) -> str:
    w = max(320, min(MAX_CANVAS_WIDTH, int(width)))
    safe_title = _esc(_short(title, 72))
    safe_badge = _esc(_short(badge, 16).upper())
    bw = max(44, len(safe_badge) * 8 + 18)
    bx = w - bw - 14
    return (
        '<g class="svg-hdr">'
        f'<rect x="0" y="0" width="{w}" height="{HEADER_HEIGHT}" '
        'fill="var(--svg-box-hdr, #E8EDF3)"/>'
        f'<line x1="0" y1="{HEADER_HEIGHT}" x2="{w}" y2="{HEADER_HEIGHT}" '
        'stroke="var(--svg-box-stroke, #CBD5E1)" stroke-width="1"/>'
        f'<text x="14" y="27" font-family="{_esc(_SANS)}" font-size="13" '
        f'font-weight="600" fill="var(--svg-var-lbl, #1E242B)">{safe_title}</text>'
        f'<rect x="{bx}" y="11" width="{bw}" height="22" rx="4" fill="#2563EB"/>'
        f'<text x="{bx + bw // 2}" y="26" text-anchor="middle" '
        f'font-family="{_esc(_SANS)}" font-size="11" font-weight="700" '
        f'fill="#FFFFFF">{safe_badge}</text>'
        '</g>'
    )


def _fallback_card(title: str, badge: str, heading: str, detail: str, *, accent: str = "#525D6B") -> str:
    w, h = 760, 176
    parts = [
        _svg_open(w, h, css_class="logic-svg fbd-svg"),
        _svg_header(w, title, badge),
        (f'<rect x="24" y="{HEADER_HEIGHT + 22}" width="{w - 48}" height="86" '
        f'rx="0" fill="var(--svg-box, #FFFFFF)" stroke="{_esc(accent)}" stroke-width="1.5"/>'),
        f'<rect x="24" y="{HEADER_HEIGHT + 22}" width="6" height="86" fill="{_esc(accent)}"/>',
        (f'<text x="46" y="{HEADER_HEIGHT + 56}" font-family="{_esc(_SANS)}" '
        f'font-size="14" font-weight="700" fill="var(--svg-var-lbl, #1E242B)">{_esc(_short(heading, 78))}</text>'),
        (f'<text x="46" y="{HEADER_HEIGHT + 80}" font-family="{_esc(_MONO)}" '
        f'font-size="11.5" fill="var(--svg-pin-lbl, #525D6B)">{_esc(_short(detail, 92))}</text>'),
        "</svg>",
    ]
    return "".join(parts)


def _oa004_detail(dossier: ProjectDossier) -> str:
    v = dossier.version
    extra = ""
    if v.zoom_percent is not None and v.figure_count is not None:
        extra = f" zoom={v.zoom_percent}% figures={v.figure_count}."
    return f"Target LOGO! 8.3+ (0x77 0x71); not decrypted offline.{extra}"


def render_oa004_svg(dossier: ProjectDossier) -> str:
    """Render an ISA-101.01 metadata-only fallback card for encrypted ``0x77 0x71`` files."""
    ver = (
        f"v{dossier.version.major}.{dossier.version.minor}"
        if dossier.version.major is not None and dossier.version.minor is not None
        else "unknown version"
    )
    name = dossier.path.rsplit("/", 1)[-1] or "encrypted.lsc"
    return _fallback_card(
        title=f"{name} ({ver})",
        badge="OA004",
        heading="Encrypted LOGO!Soft Comfort Archive (Metadata-Only)",
        detail=_oa004_detail(dossier),
        accent="#D97706",
    )


def _safe_scalar(val: object) -> str:
    if isinstance(val, str):
        return "" if "JSerObject(" in val else val
    if isinstance(val, (int, float, bool)):
        return str(val)
    return ""


def _block_badge(diagram: Diagram, blk: BlockNode) -> str:
    for t in diagram.timers:
        if t.block_id and t.block_id == blk.id:
            s = _safe_scalar(t.param_time)
            return f"T={_short(s, 10)}" if s else ""
    for c in diagram.counters:
        if c.block_id and c.block_id == blk.id:
            s = _safe_scalar(c.count)
            return f"C={_short(s, 10)}" if s else ""
    for p in diagram.pids:
        if p.block_id and p.block_id == blk.id:
            s = _safe_scalar(p.setpoint)
            return f"SP={_short(s, 10)}" if s else ""
    for m in diagram.messages:
        if m.block_id and m.block_id == blk.id:
            plain = rtf_to_plain_text(m.message_line_rtf)
            return _short(plain or f"MSG#{_safe_scalar(m.text_id)}", 44)
    return ""


def _wrap_two_lines(text: str, max_chars: int) -> tuple[str, str]:
    """Wrap ``text`` into at most two lines on word boundaries (space or hyphen)."""
    if len(text) <= max_chars:
        return (text, "")
    split_at = -1
    for sep in (" ", "-"):
        idx = text.rfind(sep, 0, max_chars + 1)
        split_at = max(split_at, idx)
    if split_at > 0:
        end = split_at + 1 if text[split_at] == "-" else split_at
        line1 = text[:end].strip()
        rest = text[end:].strip()
    else:
        next_sp = -1
        for sep in (" ", "-"):
            idx = text.find(sep, max_chars)
            if idx != -1 and (next_sp == -1 or idx < next_sp):
                next_sp = idx
        if next_sp != -1:
            end = next_sp + 1 if text[next_sp] == "-" else next_sp
            line1 = text[:end].strip()
            rest = text[end:].strip()
        else:
            line1 = text
            rest = ""
    return (line1, rest)


def _snap_coords(values: list[int], tolerance: int = 18) -> dict[int, int]:
    """Cluster nearby coordinate values within ``tolerance`` pixels to align stages."""
    mapping: dict[int, int] = {}
    anchors: list[int] = []
    for val in sorted(set(values)):
        matched = next((a for a in anchors if abs(val - a) <= tolerance), None)
        if matched is None:
            anchors.append(val)
            mapping[val] = val
        else:
            mapping[val] = matched
    return mapping


def _draw_block_box(
    x: int,
    y: int,
    w: int,
    h: int,
    title: str,
    body_label: str,
    sub_label: str = "",
) -> str:
    max_chars = max(18, (w - 16) // 7)
    safe_t = _esc(_short(title or "BLK", max_chars))
    safe_b = _esc(_short(body_label, max_chars))
    tooltip_parts = [p for p in (title, body_label, sub_label) if p]
    tooltip = _esc(" — ".join(tooltip_parts))
    sub_max = max(20, (w - 14) // 6)
    clean_sub = _CTRL_CHARS_RE.sub("", sub_label).strip() if sub_label else ""
    wrapped = len(clean_sub) > sub_max
    box_h = max(h, 82 if wrapped else 74)
    parts = [
        '<g class="blk-node">',
        f"<title>{tooltip}</title>",
        (f'<rect x="{x}" y="{y}" width="{w}" height="{box_h}" rx="0" '
        'fill="var(--svg-box, #FFFFFF)" stroke="var(--svg-box-stroke, #525D6B)" stroke-width="1.5"/>'),
        (f'<rect x="{x}" y="{y}" width="{w}" height="20" rx="0" '
        'fill="var(--svg-box-hdr, #E2E8F0)" stroke="var(--svg-box-stroke, #525D6B)" stroke-width="1"/>'),
        (f'<text x="{x + w // 2}" y="{y + 14}" text-anchor="middle" '
        f'font-family="{_esc(_MONO)}" font-size="11" font-weight="700" '
        f'fill="var(--svg-var-lbl, #1E242B)">{safe_t}</text>'),
    ]
    if safe_b:
        parts.append(
            f'<text x="{x + w // 2}" y="{y + 37}" text-anchor="middle" '
            f'font-family="{_esc(_MONO)}" font-size="11" font-weight="600" '
            f'fill="var(--svg-var-lbl, #1E242B)">{safe_b}</text>'
        )
    if clean_sub:
        if wrapped:
            raw_l1, raw_l2 = _wrap_two_lines(clean_sub, sub_max)
            line1 = _esc(_short(raw_l1, sub_max + 4))
            parts.append(
                f'<text x="{x + w // 2}" y="{y + 54}" text-anchor="middle" '
                f'font-family="{_esc(_MONO)}" font-size="10" '
                f'fill="var(--svg-pin-lbl, #525D6B)">{line1}</text>'
            )
            if raw_l2:
                line2 = _esc(_short(raw_l2, sub_max))
                parts.append(
                    f'<text x="{x + w // 2}" y="{y + 69}" text-anchor="middle" '
                    f'font-family="{_esc(_MONO)}" font-size="10" '
                    f'fill="var(--svg-pin-lbl, #525D6B)">{line2}</text>'
                )
        else:
            parts.append(
                f'<text x="{x + w // 2}" y="{y + 56}" text-anchor="middle" '
                f'font-family="{_esc(_MONO)}" font-size="10" '
                f'fill="var(--svg-pin-lbl, #525D6B)">{_esc(_short(clean_sub, sub_max))}</text>'
            )
    parts.append("</g>")
    return "".join(parts)


_MULTI_PIN_LABELS: dict[str, tuple[str, ...]] = {
    "RS": ("S", "R"),
    "PULSE": ("Trg", "R"),
    "TON": ("Trg",),
    "TOF": ("Trg", "R"),
    "TON/TOF": ("Trg",),
    "TONR": ("Trg", "R"),
    "TP": ("Trg",),
    "CTU": ("R", "Cnt", "Dir"),
    "CTUD": ("R", "Cnt", "Dir"),
    "PI": ("En", "PV", "SP"),
}


def _block_box_width(blk: BlockNode, badge: str) -> int:
    """Adaptive block box width: 124px compact, up to 180px for long names/comments/messages."""
    sub = badge or blk.comment
    name = blk.name or blk.id
    max_len = max(len(name), len(sub))
    if max_len <= 14:
        return 124
    if max_len <= 20:
        return 152
    return 180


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

    bh = 74
    cols = max(1, min(6, max(3, int(len(diagram.blocks) ** 0.5 + 0.99))))
    gap_x, gap_y = 76, 60
    pad_x, pad_y = 48, HEADER_HEIGHT + 32

    badges: dict[str, str] = {blk.id: _block_badge(diagram, blk) for blk in diagram.blocks}
    widths: dict[str, int] = {blk.id: _block_box_width(blk, badges[blk.id]) for blk in diagram.blocks}
    max_bw = max(widths.values(), default=124)

    positions: dict[str, tuple[int, int]] = {}
    real_pts = [
        (blk.position.x, blk.position.y)
        for blk in diagram.blocks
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
        target_h = max(360, min(MAX_CANVAS_HEIGHT - pad_y - 140 - bh, 1900))
        scale_x = min(2.2, target_w / max(1, max_rx - min_x)) if max_rx > min_x else 1.0
        scale_y = min(1.5, target_h / max(1, max_ry - min_y)) if max_ry > min_y else 1.0
        raw_coords: list[tuple[str, int, int]] = []
        for idx, blk in enumerate(diagram.blocks):
            if blk.position is not None:
                gx = int(pad_x + (blk.position.x - min_x) * scale_x)
                gy = int(pad_y + (blk.position.y - min_y) * scale_y)
            else:
                col = idx % cols
                row = idx // cols
                gx = pad_x + col * (max_bw + gap_x)
                gy = pad_y + row * (bh + gap_y)
            raw_coords.append((blk.id, gx, gy))
        snap_x = _snap_coords([c[1] for c in raw_coords], tolerance=18)
        snap_y = _snap_coords([c[2] for c in raw_coords], tolerance=18)
        placed: list[tuple[int, int, int]] = []
        for bid, gx, gy in raw_coords:
            gx = snap_x[gx]
            gy = snap_y[gy]
            bw_cur = widths[bid]
            # Nudge downward if overlapping an already placed box
            for _ in range(14):
                hit = any(
                    gx < px + pw + 24 and gx + bw_cur + 24 > px and abs(gy - py) < bh + 22
                    for px, py, pw in placed
                )
                if not hit:
                    break
                gy += bh + 24
            gx = min(MAX_CANVAS_WIDTH - bw_cur - 20, max(16, gx))
            gy = min(MAX_CANVAS_HEIGHT - bh - 48, max(pad_y, gy))
            placed.append((gx, gy, bw_cur))
            positions[bid] = (gx, gy)
        # Stage X-clearance relaxation: preserve clean horizontal gap for forward non-cut edges
        by_id = {b.id: b for b in diagram.blocks}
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
                if abs(sy - dy) < bh + 12 and dx >= sx:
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
                w1 = widths[b1]
                for j in range(i + 1, len(ordered_ids)):
                    b2 = ordered_ids[j]
                    x2, y2 = positions[b2]
                    if y1 < y2 + bh + 8 and y2 < y1 + bh + 8:
                        gap = 96 if (b1, b2) in cut_pairs else 44
                        min_x2 = x1 + w1 + gap
                        if x2 < min_x2 and min_x2 + widths[b2] + 20 <= MAX_CANVAS_WIDTH:
                            positions[b2] = (min_x2, y2)
                            moved = True
            if not moved:
                break
    else:
        for idx, blk in enumerate(diagram.blocks):
            col = idx % cols
            row = idx // cols
            gx = pad_x + col * (max_bw + gap_x)
            gy = pad_y + row * (bh + gap_y)
            positions[blk.id] = (gx, gy)

    # Deduplicate footer comments against block-attached comments already rendered in boxes
    attached_comments = {b.comment.strip().lower() for b in diagram.blocks if b.comment and b.comment.strip()}
    free_comments = [
        note
        for note in diagram.comments
        if note.text and note.text.strip().lower() not in attached_comments
    ]

    max_x = 760
    max_y = HEADER_HEIGHT + 160
    for bid, (gx, gy) in positions.items():
        max_x = max(max_x, gx + widths[bid] + pad_x)
        max_y = max(max_y, gy + bh + 52)

    # Extra room for free-standing comment notes if present
    comment_y = max_y
    if free_comments:
        max_y += min(6, len(free_comments)) * 22 + 16

    # Cut connectors footer line
    if diagram.cut_connectors:
        max_y += 28

    w = min(MAX_CANVAS_WIDTH, max_x)
    h = min(MAX_CANVAS_HEIGHT, max_y)
    css_cls = "logic-svg fbd-svg"

    parts = [_svg_open(w, h, css_class=css_cls), _svg_header(w, label, "FBD")]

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

    # Assign staggered input pin Y slots on each target block's left edge (below 20px header)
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
            if lo_x < bx + widths[bid] + 2 and hi_x > bx - 2 and by - 2 <= y_val <= by + bh + 10:
                return True
        return False

    def _pick_clear_channel(x1: int, x2: int, skip: tuple[str, str], sy_val: int, ty_val: int, offset: int = 0) -> int:
        candidates: list[int] = []
        if abs(ty_val - sy_val) > bh:
            candidates.append((min(src[1], dst[1]) + bh + max(src[1], dst[1])) // 2 + offset)
        candidates.append(max(HEADER_HEIGHT + 8, min(src[1], dst[1]) - 16 - offset))
        candidates.append(min(MAX_CANVAS_HEIGHT - 16, max(src[1], dst[1]) + bh + 18 + offset))
        for cy in candidates:
            if not _hits_any_block(cy, x1, x2, skip):
                return cy
        return candidates[-1]

    drawn_trunks: set[str] = set()
    drawn_cut_src: set[str] = set()
    lane_index: dict[int, int] = {}
    for conn in active_wires:
        src = positions[conn.source_block]
        dst = positions[conn.target_block]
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

        trunk_x = trunk_x_map[conn.source_block]
        conns_from_src = out_by_source[conn.source_block]
        skip_ids = (conn.source_block, conn.target_block)
        if tx > sx + 8:
            mx = min(tx - 10, trunk_x) if len(conns_from_src) >= 2 else max(sx + 8, min(tx - 8, (sx + tx) // 2))
            if mx < sx + 6:
                mx = (sx + tx) // 2
            if _hits_any_block(ty, mx, tx, skip_ids) or _hits_any_block(sy, sx, mx, skip_ids):
                entry_x = max(12, tx - 14)
                ch_y = _pick_clear_channel(mx, entry_x, skip_ids, sy, ty)
                d = (
                    f"M {mx} {sy} L {mx} {ch_y} L {entry_x} {ch_y} L {entry_x} {ty} L {tx} {ty}"
                    if len(conns_from_src) >= 2
                    else f"M {sx} {sy} L {mx} {sy} L {mx} {ch_y} L {entry_x} {ch_y} L {entry_x} {ty} L {tx} {ty}"
                )
            else:
                d = (
                    f"M {mx} {sy} L {mx} {ty} L {tx} {ty}"
                    if len(conns_from_src) >= 2
                    else f"M {sx} {sy} L {mx} {sy} L {mx} {ty} L {tx} {ty}"
                )
            if len(conns_from_src) >= 2 and conn.source_block not in drawn_trunks:
                drawn_trunks.add(conn.source_block)
                parts.append(
                    f'<line x1="{sx}" y1="{sy}" x2="{mx}" y2="{sy}" '
                    'stroke="var(--svg-wire, #525D6B)" stroke-width="1.6"/>'
                )
                parts.append(
                    f'<circle cx="{mx}" cy="{sy}" r="2.5" fill="var(--svg-wire, #525D6B)"/>'
                )
        else:
            # Back-edge or wrap: route cleanly through open inter-row channel above or below obstacle
            bucket = max(src[1], dst[1]) // 48
            lane = lane_index.get(bucket, 0)
            lane_index[bucket] = lane + 1
            offset = (lane % 4) * 5
            exit_x = trunk_x if len(conns_from_src) >= 2 else min(MAX_CANVAS_WIDTH - 10, sx + 14 + offset)
            entry_x = max(12, tx - 14 - offset)
            ch_y = _pick_clear_channel(exit_x, entry_x, skip_ids, sy, ty, offset=offset)
            if len(conns_from_src) >= 2 and conn.source_block not in drawn_trunks:
                drawn_trunks.add(conn.source_block)
                parts.append(
                    f'<line x1="{sx}" y1="{sy}" x2="{exit_x}" y2="{sy}" '
                    'stroke="var(--svg-wire, #525D6B)" stroke-width="1.6"/>'
                )
                parts.append(
                    f'<circle cx="{exit_x}" cy="{sy}" r="2.5" fill="var(--svg-wire, #525D6B)"/>'
                )
            d = (
                f"M {exit_x} {sy} L {exit_x} {ch_y} L {entry_x} {ch_y} L {entry_x} {ty} L {tx} {ty}"
                if len(conns_from_src) >= 2
                else f"M {sx} {sy} L {exit_x} {sy} L {exit_x} {ch_y} L {entry_x} {ch_y} L {entry_x} {ty} L {tx} {ty}"
            )
        parts.append(
            f'<path d="{d}" fill="none" stroke="var(--svg-wire, #525D6B)" stroke-width="1.6"/>'
        )
        if conn.negate:
            parts.append(
                f'<circle cx="{tx - 4}" cy="{ty}" r="3.5" '
                'fill="var(--svg-bg, #FFFFFF)" stroke="var(--svg-wire, #525D6B)" stroke-width="1.5"/>'
            )

    # Block layer (adaptive widths + subtle pin labels on multi-pin special blocks)
    seen_drawn_ids: set[str] = set()
    for blk in diagram.blocks:
        if blk.id in seen_drawn_ids:
            continue
        seen_drawn_ids.add(blk.id)
        bx, by = positions[blk.id]
        if by + bh > MAX_CANVAS_HEIGHT:
            break
        bw_cur = widths[blk.id]
        badge = badges[blk.id]
        parts.append(
            _draw_block_box(
                bx,
                by,
                bw_cur,
                bh,
                title=blk.opcode or blk.id,
                body_label=blk.name or blk.id,
                sub_label=badge or blk.comment,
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

    # Free-standing comments strip (block-attached comments omitted to avoid duplication)
    if free_comments:
        for idx, note in enumerate(free_comments[:6]):
            ny = comment_y + idx * 20
            if ny > MAX_CANVAS_HEIGHT - 12:
                break
            parts.append(
                f'<text x="32" y="{ny}" font-family="{_esc(_MONO)}" font-size="10.5" '
                f'fill="var(--svg-pin-lbl, #525D6B)">// {_esc(_short(note.text, 90))}</text>'
            )

    if diagram.cut_connectors:
        cy = min(MAX_CANVAS_HEIGHT - 14, h - 14)
        parts.append(
            f'<text x="32" y="{cy}" font-family="{_esc(_MONO)}" font-size="10.5" '
            f'fill="var(--svg-pin-lbl, #525D6B)">'
            f'Cut connectors: {len(diagram.cut_connectors)}</text>'
        )

    parts.append("</svg>")
    return "".join(parts)


_LAD_SOURCES = frozenset({"I", "NI", "M", "Q", "HI", "LO", "NQ", "X"})
_LAD_COILS = frozenset({"Q", "M", "X", "NQ"})
_LAD_TIMERS = frozenset({"TON", "TOF", "TP"})
_LAD_SERIES = frozenset({"AND", "AND&", "NAND", "NAND&"})
_LAD_PARALLEL = frozenset({"OR", "NOR"})
_LAD_MAX_DEPTH = 8
_LAD_MAX_RUNGS = 40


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
        if c.label and c.label != c.block_id:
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
            pins = [("EN", net.expr), *list(net.extra_pins[:4])]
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


def render_udf_svg(udf: UdfBlock) -> str:
    """Render a LOGO! ``.lma`` UDF interface and internal block wiring SVG."""
    label = udf.identifier or udf.guid_value or "UDF Block"
    blocks = udf.blocks[:24]
    bw, bh = 132, 54
    cols = max(1, min(4, len(blocks) or 1))
    gap_x, gap_y = 48, 32
    pad_x = 180
    pad_y = HEADER_HEIGHT + 30
    rows = max(1, (len(blocks) + cols - 1) // cols)
    w = min(MAX_CANVAS_WIDTH, max(760, pad_x + cols * (bw + gap_x) + 40))
    h = min(MAX_CANVAS_HEIGHT, max(200, pad_y + rows * (bh + gap_y) + 36))

    parts = [_svg_open(w, h, css_class="logic-svg fbd-svg"), _svg_header(w, label, "UDF")]

    # Left interface pin summary box
    in_c = udf.in_counter or "0"
    out_c = udf.out_counter or "0"
    parts.append(
        _draw_block_box(
            24,
            pad_y,
            128,
            64,
            title=udf.identifier or "UDF",
            body_label=f"IN:{in_c} OUT:{out_c}",
            sub_label=f"v{udf.version}" if udf.version else "",
        )
    )

    for idx, blk in enumerate(blocks):
        col = idx % cols
        row = idx // cols
        bx = pad_x + col * (bw + gap_x)
        by = pad_y + row * (bh + gap_y)
        parts.append(
            _draw_block_box(
                bx,
                by,
                bw,
                bh,
                title=blk.opcode or "BLK",
                body_label=blk.name or blk.id,
                sub_label=f"#{blk.id}",
            )
        )

    parts.append("</svg>")
    return "".join(parts)


def render_network_svg(dossier: ProjectDossier) -> str:
    """Render a ``.lnp`` / ``.mnp`` network topology SVG."""
    label = dossier.path.rsplit("/", 1)[-1] or "Network Project"
    devices = dossier.network_devices
    if not devices:
        return _fallback_card(
            title=label,
            badge=dossier.format_id.upper(),
            heading="No Network Devices Declared",
            detail="Manifest XML parsed cleanly with 0 <Device> entries.",
        )

    dw, dh = 188, 72
    cols = max(1, min(4, len(devices)))
    gap_x, gap_y = 56, 40
    pad_x, pad_y = 32, HEADER_HEIGHT + 30
    rows = (len(devices) + cols - 1) // cols
    w = min(MAX_CANVAS_WIDTH, max(760, pad_x * 2 + cols * dw + (cols - 1) * gap_x))
    h = min(MAX_CANVAS_HEIGHT, max(200, pad_y + rows * dh + (rows - 1) * gap_y + 40))

    parts = [_svg_open(w, h, css_class="logic-svg fbd-svg"), _svg_header(w, label, "NET")]
    dev_pos: dict[str, tuple[int, int]] = {}
    for idx, dev in enumerate(devices):
        col = idx % cols
        row = idx // cols
        dx = pad_x + col * (dw + gap_x)
        dy = pad_y + row * (dh + gap_y)
        dev_pos[dev.id] = (dx, dy)

    # Connector links
    for conn in dossier.network_connectors:
        src_id = str(conn.get("src") or conn.get("from") or conn.get("source") or "")
        dst_id = str(conn.get("dst") or conn.get("to") or conn.get("target") or "")
        spos = dev_pos.get(src_id)
        dpos = dev_pos.get(dst_id)
        if spos and dpos:
            parts.append(
                f'<line x1="{spos[0] + dw // 2}" y1="{spos[1] + dh // 2}" '
                f'x2="{dpos[0] + dw // 2}" y2="{dpos[1] + dh // 2}" '
                'stroke="var(--svg-wire, #525D6B)" stroke-width="1.6"/>'
            )

    for dev in devices:
        dx, dy = dev_pos[dev.id]
        ip_line = dev.ip or "No IP"
        sub_line = f"SN:{dev.subnet}" if dev.subnet else dev.type
        parts.append(
            _draw_block_box(
                dx,
                dy,
                dw,
                dh,
                title=dev.name or dev.id or "DEVICE",
                body_label=ip_line,
                sub_label=sub_line,
            )
        )

    parts.append("</svg>")
    return "".join(parts)


_SAFE_STEM_RE = re.compile(r"[^A-Za-z0-9_.-]+")


def _safe_stem(name: str, fallback: str) -> str:
    clean = _SAFE_STEM_RE.sub("_", name.strip()).strip("._")
    return clean[:48] if clean else fallback


def render_dossier_views(dossier: ProjectDossier) -> list[dict[str, str | None]]:
    """Generate rich diagram views with optional derived FBD/LAD toggle SVGs."""
    views: list[dict[str, str | None]] = []
    if dossier.metadata_only and any(d.code == "OA004" for d in dossier.diagnostics):
        views.append(
            {
                "fname": "oa004_metadata.svg",
                "title": dossier.path.rsplit("/", 1)[-1] or "oa004_metadata",
                "kind": "OA004",
                "svg": render_oa004_svg(dossier),
                "alt_kind": None,
                "alt_svg": None,
            }
        )
        return views

    if dossier.format_id in ("lnp", "mnp") or dossier.network_devices:
        views.append(
            {
                "fname": "network_topology.svg",
                "title": dossier.path.rsplit("/", 1)[-1] or "network_topology",
                "kind": "NET",
                "svg": render_network_svg(dossier),
                "alt_kind": None,
                "alt_svg": None,
            }
        )

    for idx, udf in enumerate(dossier.udfs, start=1):
        stem = _safe_stem(udf.identifier, f"udf_{idx}")
        views.append(
            {
                "fname": f"{stem}.svg",
                "title": udf.identifier or f"UDF {idx}",
                "kind": "UDF",
                "svg": render_udf_svg(udf),
                "alt_kind": None,
                "alt_svg": None,
            }
        )

    used_names: set[str] = {v["fname"] or "" for v in views}
    for idx, diagram in enumerate(dossier.diagrams, start=1):
        fallback = f"kop_{idx}" if diagram.kind == "kop" else f"fbd_{idx}"
        stem = _safe_stem(diagram.name, fallback)
        fname = f"{stem}.svg"
        if fname in used_names:
            fname = f"{stem}_{idx}.svg"
        used_names.add(fname)
        title = diagram.name or fallback
        has_blocks = bool(diagram.blocks)
        if diagram.kind == "kop":
            lad_nets = translate_fbd_to_lad(diagram) if has_blocks else []
            kop_svg = (
                render_lad_networks_svg(diagram, title=title, networks=lad_nets)
                if lad_nets
                else render_kop_svg(diagram, title=title, native=True)
            )
            views.append(
                {
                    "fname": fname,
                    "title": title,
                    "kind": "LAD",
                    "svg": kop_svg,
                    "alt_kind": "FBD" if has_blocks else None,
                    "alt_svg": render_fbd_svg(diagram, title=f"{title} (derived FBD)") if has_blocks else None,
                }
            )
        else:
            lad_nets = translate_fbd_to_lad(diagram) if has_blocks else []
            lad_ok = bool(lad_nets)
            views.append(
                {
                    "fname": fname,
                    "title": title,
                    "kind": "FBD",
                    "svg": render_fbd_svg(diagram, title=title),
                    "alt_kind": "LAD" if lad_ok else None,
                    "alt_svg": (
                        render_lad_networks_svg(diagram, title=f"{title} (IEC LAD)", networks=lad_nets)
                        if lad_ok
                        else None
                    ),
                    "alt_hint": None if lad_ok else "lad_not_convertible",
                }
            )

    if not views:
        views.append(
            {
                "fname": "overview.svg",
                "title": dossier.path.rsplit("/", 1)[-1] or "Project",
                "kind": dossier.format_id.upper(),
                "svg": _fallback_card(
                    title=dossier.path.rsplit("/", 1)[-1] or "Project",
                    badge=dossier.format_id.upper(),
                    heading="No Diagram Content",
                    detail="Project parsed cleanly with 0 diagrams and 0 UDFs.",
                ),
                "alt_kind": None,
                "alt_svg": None,
            }
        )
    return views


def render_dossier_svgs(dossier: ProjectDossier) -> list[tuple[str, str]]:
    """Generate ``(filename, svg_xml)`` pairs for all views in a ``ProjectDossier``."""
    return [(v["fname"] or "view.svg", v["svg"] or "") for v in render_dossier_views(dossier)]
