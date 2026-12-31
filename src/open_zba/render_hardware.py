"""Hardware HTML panel and CSV presentation helpers."""

from __future__ import annotations

from open_zba.model import EthernetConnection, NetworkDevice, ProjectDossier
from open_zba.render_hardware_common import _esc, csv_safe_cell
from open_zba.render_hardware_svg import render_topology_svg


def render_vm_modbus_reference_card_html() -> str:
    """Render a compact collapsible 0BA8 VM & Modbus TCP/TSAP reference card (EN/ES)."""
    vm_rows = [
        ("V0–V850", "User VM / VM de usuario"),
        ("984", "Diagnostic Bits (1B) / Bits de diagnóstico"),
        ("985–990", "RTC Y/M/D/H/m/s"),
        ("1024–1031", "I (Digital Inputs / Entradas digitales)"),
        ("1032–1063", "AI (Analog Inputs / Entradas analógicas)"),
        ("1064–1071", "Q (Digital Outputs / Salidas digitales)"),
        ("1072–1103", "AQ (Analog Outputs / Salidas analógicas)"),
        ("1104–1117", "M (Flags / Marcas)"),
        ("1118–1245", "AM (Analog Flags / Marcas analógicas)"),
        ("1246–1261", "NI (Network Inputs / Entradas de red)"),
        ("1262–1389", "NAI (Network Analog Inputs / Ent. analóg. red)"),
        ("1390–1405", "NQ (Network Outputs / Salidas de red)"),
        ("1406–1469", "NAQ (Network Analog Outputs / Sal. analóg. red)"),
    ]
    rows_html = "".join(
        f'<tr><td class="mono" style="width:120px;font-weight:600;">{_esc(addr)}</td>'
        f"<td>{_esc(desc)}</td></tr>"
        for addr, desc in vm_rows
    )
    return (
        '<div class="card">'
        '<details class="vm-ref-details">'
        '<summary class="card-head" style="cursor:pointer;user-select:none;" '
        'data-i18n="card_vm_modbus_ref">0BA8 VM &amp; Modbus TCP Reference / Referencia VM y Modbus TCP</summary>'
        '<div style="padding:8px 10px;">'
        '<table style="margin-bottom:8px;"><thead><tr><th>VM Address</th><th>Area / Área</th></tr></thead>'
        f"<tbody>{rows_html}</tbody></table>"
        '<table><thead><tr><th>Protocol / Protocolo</th><th>Ports / TSAP Ranges</th></tr></thead><tbody>'
        '<tr><td class="mono" style="width:120px;font-weight:600;">Modbus TCP</td>'
        '<td class="mono">Ports 502–510 (dynamic 510)</td></tr>'
        '<tr><td class="mono" style="font-weight:600;">S7 TSAP</td>'
        '<td class="mono">20.00–27.00 physical &middot; 00.01–18.FF dynamic &middot; 02.00 SIMATIC HMI</td></tr>'
        "</tbody></table>"
        "</div></details></div>"
    )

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

    sections.append(render_vm_modbus_reference_card_html())
    return "".join(sections)

def format_network_devices_csv_rows(devices: list[NetworkDevice]) -> list[list[str]]:
    """Helper returning CSV rows for network devices."""
    rows: list[list[str]] = []
    for dev in devices:
        rows.append(
            [
                csv_safe_cell(dev.name or dev.id),
                csv_safe_cell(dev.type or "LOGO"),
                "DEVICE",
                csv_safe_cell(dev.ip or "-"),
                csv_safe_cell(f"Subnet: {dev.subnet or '-'} Gateway: {dev.gateway or '-'}"),
            ]
        )
    return rows

__all__ = ["csv_safe_cell", "format_network_devices_csv_rows", "render_hardware_panel_html", "render_topology_svg", "render_vm_modbus_reference_card_html"]
