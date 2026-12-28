"""ISA-101.01 Section 3g hardware profile, I/O utilization & Ethernet/S7 topology renderer."""

from __future__ import annotations

import html
import math
from typing import Any

from open_zba.model import EthernetConnection, NetworkDevice, ProjectDossier

_MONO = "ui-monospace, SFMono-Regular, Menlo, Consolas, monospace"
_SANS = "ui-sans-serif, system-ui, -apple-system, Segoe UI, Roboto, sans-serif"


def _esc(val: Any) -> str:
    if val is None or isinstance(val, (dict, list, tuple)):
        return ""
    s = str(val)
    if "JSerObject(" in s:
        return ""
    return html.escape(s, quote=True)


def _short(text: str, max_len: int) -> str:
    s = text or ""
    return s if len(s) <= max_len else s[: max_len - 1] + "…"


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
    w = max(480, max_x)
    h = max(180, max_y)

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
        parts.append(
            f'<line x1="{x1}" y1="{y1}" x2="{x2}" y2="{y2}" '
            'stroke="var(--svg-wire, #2563EB)" stroke-width="1.8"/>'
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

    parts.append("</svg>")
    return "".join(parts)


def render_hardware_panel_html(dossier: ProjectDossier) -> str:
    """Render ISA-101.01 Section 3g Controller, I/O Utilization, Ethernet/S7 & Topology cards."""
    sections: list[str] = []
    hp = dossier.hardware_profile

    if hp is not None:
        exp_needed = any(
            isinstance(v, dict) and v.get("expansion_required") for v in hp.io_summary.values()
        )
        unit_badge = (
            '<span class="badge warn" data-i18n="hw_expansion">Expansion Required</span>'
            if exp_needed
            else '<span class="badge ok" data-i18n="hw_base_unit">Base Unit</span>'
        )
        cloud_badge = (
            '<span class="badge info" data-i18n="hw_cloud_on">Cloud Enabled</span>'
            if hp.cloud_enabled
            else '<span class="badge" data-i18n="hw_cloud_off">Cloud Off</span>'
        )
        bar_rows: list[str] = []
        for key in ("DI", "DQ", "AI", "AQ", "M", "AM", "NI", "NQ", "NAI", "NAQ"):
            entry = hp.io_summary.get(key)
            if not isinstance(entry, dict):
                continue
            used = int(entry.get("used", 0))
            base = int(entry.get("base", 0))
            mx = int(entry.get("max", base or 1))
            if used == 0 and key in ("NI", "NQ", "NAI", "NAQ"):
                continue
            pct = min(100, round((used / mx) * 100)) if mx > 0 else 0
            bar_color = "var(--accent-warn, #D97706)" if entry.get("expansion_required") else "var(--accent-active, #2563EB)"
            bar_rows.append(
                f'<tr><td class="mono" style="width:60px;font-weight:600;">{_esc(key)}</td>'
                f'<td class="mono" style="width:90px;">{used} / {base} <span style="color:var(--ink-secondary);font-size:11px;">(max {mx})</span></td>'
                '<td><div style="width:100%;height:8px;background:var(--bg-canvas, #ECEEF2);border-radius:4px;overflow:hidden;">'
                f'<div style="width:{pct}%;height:100%;background:{bar_color};"></div></div></td></tr>'
            )

        sections.append(
            '<div class="card"><div class="card-head">'
            f'<span data-i18n="card_ctrl_profile">CONTROLLER &amp; I/O UTILIZATION</span>'
            f'<span style="display:flex;gap:6px;align-items:center;">{unit_badge}{cloud_badge}</span>'
            '</div>'
            '<table style="margin-bottom:8px;"><tbody>'
            f'<tr><th style="width:140px;" data-i18n="lbl_hardware">Hardware</th><td class="mono">{_esc(hp.model or "-")}</td>'
            f'<th style="width:120px;" data-i18n="lbl_family">Family</th><td>{_esc(hp.family or "-")}</td></tr>'
            f'<tr><th data-i18n="lbl_ip">IP Address</th><td class="mono">{_esc(hp.ip or "-")}</td>'
            f'<th data-i18n="lbl_subnet_gw">Subnet / Gateway</th><td class="mono">{_esc(hp.subnet or "-")} / {_esc(hp.gateway or "-")}</td></tr>'
            '</tbody></table>'
            '<table><thead><tr><th>I/O</th><th>Used / Base</th><th>Utilization</th></tr></thead>'
            f'<tbody>{"".join(bar_rows)}</tbody></table></div>'
        )

    if dossier.ethernet_connections:
        conn_rows: list[str] = []
        for ec in dossier.ethernet_connections:
            if not isinstance(ec, EthernetConnection):
                continue
            role_cls = "info" if ec.role == "Client" else "ok"
            tx_html = ""
            if ec.transfers:
                tx_items = []
                for tx in ec.transfers:
                    d = _esc(tx.get("direction", ""))
                    la = _esc(tx.get("local_address", "-"))
                    ra = _esc(tx.get("remote_address", "-"))
                    ln = int(tx.get("length", 0))
                    tx_items.append(f'<div class="mono" style="font-size:11px;">{d}: {la} &harr; {ra} ({ln} B)</div>')
                tx_html = "".join(tx_items)
            else:
                tx_html = "-"
            conn_rows.append(
                f'<tr><td class="mono">{_esc(ec.name)}</td>'
                f'<td><span class="badge {role_cls}">{_esc(ec.role)}</span></td>'
                f'<td class="mono">{_esc(ec.protocol)}</td>'
                f'<td class="mono">{_esc(ec.local_tsap or "-")}</td>'
                f'<td class="mono">{_esc(ec.remote_ip or "-")}</td>'
                f'<td class="mono">{_esc(ec.remote_tsap or "-")}</td>'
                f'<td>{tx_html}</td></tr>'
            )
        sections.append(
            '<div class="card"><div class="card-head" data-i18n="card_eth_s7">ETHERNET / S7 CONNECTIONS</div>'
            '<table><thead><tr><th>Name</th><th>Role</th><th>Protocol</th><th>Local TSAP</th>'
            '<th>Remote IP</th><th>Remote TSAP</th><th>VM Transfers</th></tr></thead>'
            f'<tbody>{"".join(conn_rows)}</tbody></table></div>'
        )

    topo_svg = render_topology_svg(dossier)
    if topo_svg:
        sections.append(
            '<div class="card"><div class="card-head" data-i18n="card_topology">NETWORK TOPOLOGY</div>'
            f'<div style="padding:10px;">{topo_svg}</div></div>'
        )

    return "".join(sections)


def format_network_devices_csv_rows(devices: list[NetworkDevice]) -> list[list[str]]:
    """Helper returning CSV rows for network devices."""
    rows: list[list[str]] = []
    for dev in devices:
        rows.append(
            [
                dev.name or dev.id,
                dev.type or "LOGO",
                "DEVICE",
                dev.ip or "-",
                f"Subnet: {dev.subnet or '-'} Gateway: {dev.gateway or '-'}",
            ]
        )
    return rows
