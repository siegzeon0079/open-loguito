"""SVG renderer for hardware and network topology."""

from __future__ import annotations

import math
from typing import Any

from open_zba.model import ProjectDossier
from open_zba.render_hardware_common import (
    _MONO,
    _NET_LINK_COLORS,
    _SANS,
    _classify_link_kind,
    _esc,
    _short,
)


def render_topology_svg(dossier: ProjectDossier) -> str:
    """Render an ISA-101.01 dark/light-theme-aware SVG network topology diagram."""
    nodes: list[dict[str, Any]] = []
    edges: list[tuple[int, int, str]] = []

    if dossier.network_devices:
        id_to_idx: dict[str, int] = {}
        for idx, dev in enumerate(dossier.network_devices):
            id_to_idx[dev.id] = idx
            if dev.name:
                id_to_idx[dev.name] = idx
            nodes.append(
                {
                    "title": dev.name or dev.id or f"Node {idx + 1}",
                    "subtitle": dev.type or "LOGO!",
                    "ip": dev.ip or "-",
                    "kind": "device",
                    "pos": dev.position,
                }
            )
        for conn in dossier.network_connectors:
            src_key = str(
                conn.get("fromDevice")
                or conn.get("source")
                or conn.get("src")
                or conn.get("from")
                or ""
            )
            dst_key = str(
                conn.get("toDevice")
                or conn.get("target")
                or conn.get("dst")
                or conn.get("to")
                or ""
            )
            si = id_to_idx.get(src_key)
            di = id_to_idx.get(dst_key)
            if si is not None and di is not None and si != di:
                lbl = str(conn.get("type") or conn.get("protocol") or "S7")
                edges.append((si, di, lbl))
    elif dossier.ethernet_connections:
        hp = dossier.hardware_profile
        plc_title = (hp.model if hp and hp.model else dossier.hardware) or "LOGO! PLC"
        plc_ip = hp.ip if hp and hp.ip else "-"
        nodes.append(
            {
                "title": plc_title,
                "subtitle": hp.family if hp and hp.family else "Controller",
                "ip": plc_ip,
                "kind": "device",
                "pos": None,
            }
        )
        for idx, ec in enumerate(dossier.ethernet_connections, start=1):
            nodes.append(
                {
                    "title": ec.name or f"Peer {idx}",
                    "subtitle": f"{ec.protocol} ({ec.role})",
                    "ip": ec.remote_ip or "-",
                    "kind": "peer",
                    "pos": None,
                }
            )
            edges.append((0, idx, f"{ec.protocol} {ec.local_tsap}->{ec.remote_tsap}".strip()))
    else:
        return ""

    box_w = 176
    box_h = 68
    pad_x = 36
    pad_y = 32
    gap_x = 64
    gap_y = 48

    # Determine positions cleanly with zero overlap
    placed: list[tuple[int, int]] = []
    n = len(nodes)
    has_real_pos = all(nd["pos"] is not None for nd in nodes) and n > 1
    if has_real_pos:
        xs = [int(nd["pos"].x) for nd in nodes]
        ys = [int(nd["pos"].y) for nd in nodes]
        spread_x = max(xs) - min(xs)
        spread_y = max(ys) - min(ys)
        has_real_pos = spread_x >= 40 or spread_y >= 40

    if has_real_pos:
        min_x = min(int(nd["pos"].x) for nd in nodes)
        min_y = min(int(nd["pos"].y) for nd in nodes)
        for nd in nodes:
            px = pad_x + int((int(nd["pos"].x) - min_x) * 1.1)
            py = pad_y + 24 + int((int(nd["pos"].y) - min_y) * 1.1)
            placed.append((px, py))
        # De-overlap in grid fallback if any pair overlaps
        overlap = False
        for i in range(n):
            for j in range(i + 1, n):
                if abs(placed[i][0] - placed[j][0]) < box_w + 18 and abs(placed[i][1] - placed[j][1]) < box_h + 18:
                    overlap = True
                    break
            if overlap:
                break
        if overlap:
            placed.clear()

    if not placed:
        cols = max(1, min(4, math.ceil(math.sqrt(n))))
        for idx in range(n):
            r = idx // cols
            c = idx % cols
            placed.append((pad_x + c * (box_w + gap_x), pad_y + 24 + r * (box_h + gap_y)))

    max_x = max(px + box_w for px, _ in placed) + pad_x
    max_y = max(py + box_h for _, py in placed) + pad_y
    legend_h = 26
    w = max(560, max_x)
    h = max(180, max_y) + legend_h

    parts: list[str] = [
        (
            f'<svg xmlns="http://www.w3.org/2000/svg" class="logic-svg net-topology-svg" '
            f'viewBox="0 0 {w} {h}" width="{w}" height="{h}" '
            'style="width:100%;max-width:100%;height:auto;background:var(--svg-bg, #FFFFFF);border:1px solid var(--border, #CFD5DE);border-radius:4px;">'
        ),
        f'<rect x="0" y="0" width="{w}" height="28" fill="var(--svg-box-hdr, #E8EDF3)" stroke="var(--svg-box-stroke, #CBD5E1)" stroke-width="1"/>',
        (
            f'<text x="12" y="18" font-family="{_esc(_SANS)}" font-size="11.5" font-weight="700" '
            'fill="var(--svg-var-lbl, #1E242B)">NETWORK TOPOLOGY</text>'
        ),
    ]

    # Edges first (behind boxes)
    for si, di, lbl in edges:
        sx, sy = placed[si]
        dx, dy = placed[di]
        x1 = sx + box_w // 2
        y1 = sy + box_h // 2
        x2 = dx + box_w // 2
        y2 = dy + box_h // 2
        mx = (x1 + x2) // 2
        my = (y1 + y2) // 2 - 6
        link_kind = _classify_link_kind(lbl)
        stroke_color = _NET_LINK_COLORS[link_kind]
        parts.append(
            f'<line class="net-link net-link-{link_kind}" x1="{x1}" y1="{y1}" x2="{x2}" y2="{y2}" '
            f'stroke="{stroke_color}" stroke-width="2"/>'
        )
        if lbl:
            parts.append(
                f'<rect x="{mx - 32}" y="{my - 10}" width="64" height="14" rx="3" '
                'fill="var(--svg-bg, #FFFFFF)" stroke="var(--svg-box-stroke, #CBD5E1)" stroke-width="0.8"/>'
                f'<text x="{mx}" y="{my}" text-anchor="middle" font-family="{_esc(_MONO)}" '
                f'font-size="8.5" fill="var(--svg-pin-lbl, #525D6B)">{_esc(_short(lbl, 14))}</text>'
            )

    # Nodes
    for nd, (px, py) in zip(nodes, placed, strict=True):
        hdr_fill = "var(--svg-box-hdr, #E2E8F0)" if nd["kind"] == "device" else "var(--accent-info-bg, #E0F2FE)"
        parts.append(
            f'<g class="net-node">'
            f'<rect x="{px}" y="{py}" width="{box_w}" height="{box_h}" rx="4" '
            'fill="var(--svg-box, #FFFFFF)" stroke="var(--svg-box-stroke, #525D6B)" stroke-width="1.4"/>'
            f'<rect x="{px}" y="{py}" width="{box_w}" height="22" rx="4" '
            f'fill="{hdr_fill}" stroke="var(--svg-box-stroke, #525D6B)" stroke-width="1"/>'
            f'<text x="{px + box_w // 2}" y="{py + 15}" text-anchor="middle" font-family="{_esc(_MONO)}" '
            f'font-size="10.5" font-weight="700" fill="var(--svg-var-lbl, #1E242B)">{_esc(_short(nd["title"], 22))}</text>'
            f'<text x="{px + box_w // 2}" y="{py + 40}" text-anchor="middle" font-family="{_esc(_SANS)}" '
            f'font-size="10" fill="var(--svg-pin-lbl, #525D6B)">{_esc(_short(nd["subtitle"], 26))}</text>'
            f'<text x="{px + box_w // 2}" y="{py + 56}" text-anchor="middle" font-family="{_esc(_MONO)}" '
            f'font-size="10" fill="var(--svg-var-lbl, #1E242B)">IP: {_esc(_short(nd["ip"], 20))}</text>'
            '</g>'
        )

    # Compact V9.1 link color legend
    ly = h - 12
    legend_items = [
        ("pc", "PC ↔ Device", 16),
        ("s7", "LOGO!/S7/HMI/CIM", 118),
        ("modbus", "Modbus TCP", 254),
        ("ro", "Read-only NI/NQ", 356),
    ]
    parts.append('<g class="net-legend">')
    for lkind, ltext, lx in legend_items:
        lcol = _NET_LINK_COLORS[lkind]
        parts.append(
            f'<line x1="{lx}" y1="{ly - 3}" x2="{lx + 18}" y2="{ly - 3}" stroke="{lcol}" stroke-width="2.5"/>'
            f'<text x="{lx + 24}" y="{ly}" font-family="{_esc(_SANS)}" font-size="9.5" '
            f'fill="var(--svg-pin-lbl, #525D6B)">{_esc(ltext)}</text>'
        )
    parts.append("</g>")
    parts.append("</svg>")
    return "".join(parts)
