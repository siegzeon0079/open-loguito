"""Table row and diagnostic HTML fragment builder."""

from __future__ import annotations

import json

from open_zba.lint import lint_dossier
from open_zba.model import ProjectDossier, rtf_to_plain_text
from open_zba.render_html_utils import _esc


def _build_table_rows(
    dossier: ProjectDossier, safe_dict: dict, title_name: str
) -> tuple[list[str], ...]:
    # Blocks table
    block_rows: list[str] = []
    for diag in dossier.diagrams:
        for blk in diag.blocks:
            block_rows.append(
                f'<tr><td class="mono">{_esc(blk.id)}</td>'
                f'<td class="mono">{_esc(blk.opcode)}</td>'
                f'<td>{_esc(blk.name)}</td><td>{_esc(blk.comment)}</td></tr>'
            )
    for udf in dossier.udfs:
        for blk in udf.blocks:
            block_rows.append(
                f'<tr><td class="mono">{_esc(blk.id)}</td>'
                f'<td class="mono">{_esc(blk.opcode)}</td>'
                f'<td>{_esc(blk.name)}</td><td>UDF: {_esc(udf.identifier)}</td></tr>'
            )

    # Message texts table (plain + escaped)
    msg_rows: list[str] = []
    for diag in dossier.diagrams:
        for m in diag.messages:
            plain = rtf_to_plain_text(m.message_line_rtf)
            msg_rows.append(
                f'<tr><td class="mono">{_esc(m.block_id)}</td>'
                f'<td class="num">{_esc(m.text_id)}</td>'
                f'<td>{_esc(plain)}</td></tr>'
            )

    # VM mappings table
    vm_rows = [
        f'<tr><td class="mono num">{_esc(v.address)}</td>'
        f'<td class="num">{_esc(v.length)}</td>'
        f'<td class="mono">{_esc(v.param_item)}</td></tr>'
        for v in dossier.vm_mappings
    ]

    # Redacted settings table
    setting_rows = [
        f'<tr><td class="mono">{_esc(k)}</td>'
        f'<td class="mono">{_esc(json.dumps(v) if isinstance(v, (dict, list)) else v)}</td></tr>'
        for k, v in sorted(safe_dict.get("settings", {}).items())
    ]

    # Hardware & Network rows
    hw_rows: list[str] = []
    if dossier.hardware:
        hw_rows.append(
            f'<tr><td class="mono">{_esc(title_name)}</td>'
            f'<td class="mono">{_esc(dossier.hardware)}</td>'
            '<td><span class="badge">CPU</span></td>'
            f'<td class="mono num">-</td><td>Format {_esc(dossier.format_id.upper())}</td></tr>'
        )
    for dev in dossier.network_devices:
        hw_rows.append(
            f'<tr><td class="mono">{_esc(dev.name or dev.id)}</td>'
            f'<td class="mono">{_esc(dev.type or "LOGO")}</td>'
            '<td><span class="badge">DEVICE</span></td>'
            f'<td class="mono num">{_esc(dev.ip or "-")}</td>'
            f'<td>Subnet {_esc(dev.subnet or "-")} · GW {_esc(dev.gateway or "-")}</td></tr>'
        )

    # Diagnostics rows (parser diagnostics + static lint advisories)
    all_diagnostics = list(dossier.diagnostics)
    seen_diags = {(d.code, d.location, d.message) for d in all_diagnostics}
    for d in lint_dossier(dossier):
        key = (d.code, d.location, d.message)
        if key not in seen_diags:
            seen_diags.add(key)
            all_diagnostics.append(d)

    diag_rows: list[str] = []
    for d in all_diagnostics:
        sev_cls = f"sev-{d.severity.lower()}" if d.severity.lower() in ("warning", "error", "info") else ""
        diag_rows.append(
            f'<tr><td><span class="badge {sev_cls}">{_esc(d.severity)}</span></td>'
            f'<td class="mono">{_esc(d.code)}</td>'
            f'<td>{_esc(d.message)}</td>'
            f'<td class="mono">{_esc(d.location)}</td></tr>'
        )

    # Cross-Reference rows (wires/connections)
    xref_rows: list[str] = []
    for diag in dossier.diagrams:
        for conn in diag.connections:
            neg_badge = '<span class="badge sev-warning">NOT</span>' if conn.negate else '<span class="badge">DIRECT</span>'
            xref_rows.append(
                f'<tr><td class="mono">{_esc(conn.source_block)}</td>'
                f'<td class="mono">{_esc(conn.source_pin or "-")}</td>'
                f'<td class="mono">{_esc(conn.target_block)}</td>'
                f'<td class="mono">{_esc(conn.target_pin or "-")}</td>'
                f'<td>{neg_badge}</td>'
                f'<td class="mono">{_esc(conn.kind)}</td></tr>'
            )

    # Drawing history rows
    hist_rows = [
        f'<tr><td>{_esc(h.author)}</td><td class="mono num">{_esc(h.date)}</td><td>{_esc(h.comment)}</td></tr>'
        for h in dossier.history
    ]

    return (
        block_rows, msg_rows, vm_rows, setting_rows, hw_rows, all_diagnostics,
        diag_rows, xref_rows, hist_rows,
    )
