"""Shared SVG primitives and FBD block geometry helpers."""

from __future__ import annotations

import html
import re

from open_zba.fbd_to_lad import format_params_badge
from open_zba.model import (
    BlockNode,
    Diagram,
    ProjectDossier,
    rtf_to_plain_text,
)

MIN_LAD_WIDTH = 960

MAX_CANVAS_WIDTH = 16384

MAX_CANVAS_HEIGHT = 16384

HEADER_HEIGHT = 44

_MONO = 'ui-monospace, "Cascadia Code", "JetBrains Mono", Consolas, monospace'

_SANS = '"Segoe UI", system-ui, -apple-system, Arial, sans-serif'

_CTRL_CHARS_RE = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\ud800-\udfff\ufffe\uffff]")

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

_SOURCE_HUB_OPCODES = frozenset({"I", "AI", "NI", "NAI", "CLOCK", "HI", "LO", "KEY", "TD_KEY", "CKEY", "ANALOG_CONTACT", "UDF_IN"})

_SINK_OPCODES = frozenset({"Q", "M", "AQ", "AM", "ANALOG_COIL", "MSG", "UDF_OUT"})

_IO_ADDR_OPCODES = frozenset({"I", "Q", "M", "AI", "AQ", "AM", "NI", "NQ", "NAI", "NAQ", "X", "KEY", "TD_KEY", "CKEY"})

_LAD_SOURCES = frozenset({"I", "NI", "M", "Q", "HI", "LO", "NQ", "X"})

_LAD_COILS = frozenset({"Q", "M", "X", "NQ"})

_LAD_TIMERS = frozenset({"TON", "TOF", "TP"})

_LAD_SERIES = frozenset({"AND", "AND&", "NAND", "NAND&"})

_LAD_PARALLEL = frozenset({"OR", "NOR"})

_LAD_MAX_DEPTH = 8

_LAD_MAX_RUNGS = 40

_SAFE_STEM_RE = re.compile(r"[^A-Za-z0-9_.-]+")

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
    p_badge = format_params_badge(blk)
    if p_badge:
        return _short(p_badge, 24)
    for t in diagram.timers:
        if t.block_id and t.block_id == blk.id:
            s = _safe_scalar(t.param_time)
            return f"T={_short(s, 10)}" if s else ""
    for c in diagram.counters:
        if c.block_id and c.block_id == blk.id:
            if c.on_threshold not in (None, ""):
                on_s = _safe_scalar(c.on_threshold)
                off_s = _safe_scalar(c.off_threshold)
                if off_s and off_s != "0" and off_s != on_s:
                    return f"ON={_short(on_s, 6)} OFF={_short(off_s, 6)}"
                return f"ON={_short(on_s, 10)}"
            s = _safe_scalar(c.count)
            return f"C={_short(s, 10)}" if s else ""
    for p in diagram.pids:
        if p.block_id and p.block_id == blk.id:
            s = _safe_scalar(p.setpoint)
            return f"SP={_short(s, 10)}" if s else ""
    for m in diagram.messages:
        if m.block_id and m.block_id == blk.id:
            plain = _clean_sub_label(rtf_to_plain_text(m.message_line_rtf))
            tid = _safe_scalar(m.text_id)
            fallback = f"MSG#{tid}" if tid else ""
            return _short(plain or fallback, 44)
    return ""

def _clean_sub_label(value: object) -> str:
    """Flatten control characters and newlines so block sub-labels stay single-line."""
    text = str(value or "").replace("\r", " ").replace("\n", " ").replace("\t", " ")
    return " ".join(_CTRL_CHARS_RE.sub("", text).split())

def _wrap_two_lines(text: str, max_chars: int) -> tuple[str, str]:
    """Wrap ``text`` into at most two bounded lines on word boundaries or hard splits."""
    if len(text) <= max_chars:
        return (text, "")
    limit = max(1, max_chars)
    split_at = -1
    for sep in (" ", "-"):
        idx = text.rfind(sep, 0, limit)
        split_at = max(split_at, idx)
    if split_at > 0:
        if text[split_at] == "-":
            end = split_at + 1 if split_at + 1 <= limit else split_at
        else:
            end = split_at
        line1 = text[:end].strip()
        rest = text[end:].strip()
        if line1 and len(line1) <= limit:
            return (line1, rest)
    return (text[:limit], text[limit:].lstrip())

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
    jump_target: str = "",
) -> str:
    max_chars = max(18, (w - 16) // 7)
    safe_t = _esc(_short(title or "BLK", max_chars))
    safe_b = _esc(_short(body_label, max_chars))
    tooltip_parts = [p for p in (title, body_label, sub_label) if p]
    if jump_target:
        tooltip_parts.append(f"Open UDF: {jump_target}")
    tooltip = _esc(" — ".join(tooltip_parts))
    sub_max = max(20, (w - 14) // 6)
    clean_sub = _clean_sub_label(sub_label) if sub_label else ""
    wrapped = len(clean_sub) > sub_max
    box_h = max(h, 82 if wrapped else 74)
    g_open = (
        f'<g class="blk-node blk-jump" data-jump-diagram="{_esc(jump_target)}" style="cursor:pointer;">'
        if jump_target
        else '<g class="blk-node">'
    )
    parts = [
        g_open,
        f"<title>{tooltip}</title>",
        (f'<rect x="{x}" y="{y}" width="{w}" height="{box_h}" rx="0" '
        'fill="var(--svg-box, #FFFFFF)" stroke="var(--svg-box-stroke, #525D6B)" stroke-width="1.5"/>'),
        (f'<rect x="{x}" y="{y}" width="{w}" height="20" rx="0" '
        'fill="var(--svg-box-hdr, #E2E8F0)" stroke="var(--svg-box-stroke, #525D6B)" stroke-width="1"/>'),
        (f'<text x="{x + w // 2}" y="{y + 14}" text-anchor="middle" '
        f'font-family="{_esc(_MONO)}" font-size="11" font-weight="700" '
        f'fill="var(--svg-var-lbl, #1E242B)">{safe_t}</text>'),
    ]
    if jump_target:
        parts.append(
            f'<text x="{x + w - 9}" y="{y + 14}" text-anchor="middle" '
            f'font-family="{_esc(_SANS)}" font-size="11" font-weight="700" '
            'fill="var(--accent-active, #2563EB)">&#8599;</text>'
        )
    if safe_b:
        parts.append(
            f'<text x="{x + w // 2}" y="{y + 37}" text-anchor="middle" '
            f'font-family="{_esc(_MONO)}" font-size="11" font-weight="600" '
            f'fill="var(--svg-var-lbl, #1E242B)">{safe_b}</text>'
        )
    if clean_sub:
        if wrapped:
            raw_l1, raw_l2 = _wrap_two_lines(clean_sub, sub_max)
            line1 = _esc(_short(raw_l1, sub_max))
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

def _block_box_width(blk: BlockNode, badge: str) -> int:
    """Adaptive block box width: 124px compact, up to 180px for long names/comments/messages."""
    sub = _clean_sub_label(badge or blk.comment)
    name = _display_block_title(blk)
    max_len = max(len(name), len(sub))
    if max_len <= 14:
        return 124
    if max_len <= 20:
        return 152
    return 180

def _block_box_height(w: int, base_h: int, sub_label: str) -> int:
    """Compute true rendered block box height matching ``_draw_block_box``."""
    sub_max = max(20, (w - 14) // 6)
    clean_sub = _clean_sub_label(sub_label) if sub_label else ""
    wrapped = len(clean_sub) > sub_max
    return max(base_h, 82 if wrapped else 74)

def _display_block_title(blk: BlockNode) -> str:
    """Return block header label preserving physical I/O terminal address when named."""
    if blk.name and blk.name != blk.id:
        if (blk.opcode or "").upper() in _IO_ADDR_OPCODES:
            return f"{blk.id} · {blk.name}"
        return blk.name
    return blk.id
