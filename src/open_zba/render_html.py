"""Self-contained ISA-101.01 HTML dossier generator for open-zba (pure stdlib)."""

from __future__ import annotations

import base64
import csv
import html
import io
import json

from open_zba.model import ProjectDossier, rtf_to_plain_text
from open_zba.render_svg import render_dossier_svgs


def _esc(val: object) -> str:
    return html.escape(str(val if val is not None else ""), quote=True)


def build_hardware_csv(dossier: ProjectDossier) -> str:
    """Build an ISA-101.01 Section 3g ``hardware.csv`` string for ``dossier``."""
    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(["Name", "Model", "Category", "Address", "Details"])
    if dossier.hardware:
        writer.writerow(
            [
                dossier.path.rsplit("/", 1)[-1] or "LOGO",
                dossier.hardware,
                "CPU",
                "-",
                f"Format: {dossier.format_id.upper()}",
            ]
        )
    for dev in dossier.network_devices:
        writer.writerow(
            [
                dev.name or dev.id,
                dev.type or "LOGO",
                "DEVICE",
                dev.ip or "-",
                f"Subnet: {dev.subnet or '-'} Gateway: {dev.gateway or '-'}",
            ]
        )
    return buf.getvalue()


_CSS = """
:root, [data-theme="light"] {
  --bg-canvas: #ECEEF2;
  --bg-surface: #F7F8FA;
  --bg-elevated: #FFFFFF;
  --ink-primary: #1E242B;
  --ink-secondary: #525D6B;
  --border: #CFD5DE;
  --accent-active: #2563EB;
  --accent-active-bg: #DBEAFE;
  --accent-error: #DC2626;
  --accent-warn: #D97706;
  --accent-info: #0369A1;
  --svg-bg: #FFFFFF;
  --svg-box: #FFFFFF;
  --svg-box-hdr: #E2E8F0;
  --svg-box-stroke: #525D6B;
  --svg-rail: #1E242B;
  --svg-wire: #525D6B;
  --svg-sym: #1E242B;
  --svg-var-lbl: #1E242B;
  --svg-pin-lbl: #525D6B;
  --font-ui: "Segoe UI", system-ui, -apple-system, Arial, sans-serif;
  --font-mono: ui-monospace, "Cascadia Code", Consolas, monospace;
}
[data-theme="dark"] {
  --bg-canvas: #1C2026;
  --bg-surface: #252B33;
  --bg-elevated: #2D3540;
  --ink-primary: #E2E6EC;
  --ink-secondary: #98A2B3;
  --border: #38414D;
  --accent-active: #2563EB;
  --accent-active-bg: rgba(37, 99, 235, 0.24);
  --svg-bg: #2D3540;
  --svg-box: #252B33;
  --svg-box-hdr: #333C48;
  --svg-box-stroke: #98A2B3;
  --svg-rail: #CBD5E1;
  --svg-wire: #98A2B3;
  --svg-sym: #E2E6EC;
  --svg-var-lbl: #E2E6EC;
  --svg-pin-lbl: #98A2B3;
}
* { box-sizing: border-box; }
body {
  margin: 0;
  font-family: var(--font-ui);
  font-size: 14px;
  line-height: 1.5;
  color: var(--ink-primary);
  background: var(--bg-canvas);
}
.mono { font-family: var(--font-mono); }
.num { font-variant-numeric: tabular-nums; }
.top-header {
  display: flex; align-items: center; justify-content: space-between; gap: 12px;
  padding: 8px 18px; min-height: 49px;
  background: var(--bg-surface); border-bottom: 1px solid var(--border);
}
.brand { display: flex; align-items: center; gap: 10px; font-weight: 700; font-size: 16px; }
.header-controls { display: flex; align-items: center; gap: 8px; flex-wrap: wrap; }
.seg { display: inline-flex; border: 1px solid var(--border); border-radius: 4px; overflow: hidden; }
.seg button {
  background: var(--bg-elevated); color: var(--ink-primary);
  font-family: inherit; font-size: 12px; font-weight: 600;
  padding: 4px 9px; border: 0; cursor: pointer;
}
.seg button.active { background: #2563EB; color: #FFFFFF; }
.btn {
  display: inline-flex; align-items: center; gap: 4px;
  font-family: inherit; font-size: 12px; font-weight: 600;
  padding: 5px 10px; border-radius: 4px; cursor: pointer; text-decoration: none;
  border: 1px solid var(--border); background: var(--bg-elevated); color: var(--ink-primary);
}
.btn-primary { background: #2563EB; border-color: #2563EB; color: #FFFFFF; }
.tab-bar {
  display: flex; align-items: center; gap: 4px; padding: 0 14px;
  background: var(--bg-surface); border-bottom: 1px solid var(--border); overflow-x: auto;
}
.tab-btn {
  font-family: inherit; font-size: 13px; font-weight: 600;
  padding: 8px 12px; background: transparent; border: 0;
  border-bottom: 2px solid transparent; color: var(--ink-secondary); cursor: pointer;
}
.tab-btn.active { color: var(--accent-active); border-bottom-color: var(--accent-active); }
.kpi-row { display: flex; flex-wrap: wrap; gap: 8px; margin-bottom: 12px; }
.kpi {
  display: inline-flex; align-items: center; gap: 4px; height: 26px; padding: 0 10px;
  font-size: 12px; font-weight: 600; border-radius: 4px; border: 1px solid var(--border);
  background: var(--bg-elevated); color: var(--ink-primary); font-variant-numeric: tabular-nums;
}
.badge {
  display: inline-flex; align-items: center; font-size: 11px; font-weight: 600;
  padding: 2px 7px; border-radius: 4px; border: 1px solid var(--border);
  background: var(--bg-surface); color: var(--ink-secondary); white-space: nowrap;
}
.sev-warning { background: #FEF3C7; border-color: #D97706; color: #B45309; }
.sev-error { background: #FEE2E2; border-color: #DC2626; color: #B91C1C; }
.sev-info { background: #E0F2FE; border-color: #0369A1; color: #0369A1; }
[data-theme="dark"] .sev-warning { background: rgba(217, 119, 6, 0.22); border-color: #F59E0B; color: #FCD34D; }
[data-theme="dark"] .sev-error { background: rgba(220, 38, 38, 0.22); border-color: #EF4444; color: #FCA5A5; }
[data-theme="dark"] .sev-info { background: rgba(3, 105, 161, 0.24); border-color: #38BDF8; color: #93C5FD; }
.workspace { padding: 12px; width: 100%; max-width: none; }
html[data-layout="compact"] .top-header { min-height: 30px; padding: 3px 10px; }
html[data-layout="compact"] .brand { font-size: 13px; }
html[data-layout="compact"] .workspace { padding: 6px 8px; width: 100%; max-width: none; }
html[data-layout="compact"] .kpi-row { gap: 4px; margin-bottom: 6px; }
html[data-layout="compact"] .kpi { height: 20px; padding: 0 6px; font-size: 11px; }
html[data-layout="compact"] .card { margin-bottom: 6px; border-radius: 4px; }
html[data-layout="compact"] .card-head { padding: 4px 8px; font-size: 11.5px; }
html[data-layout="compact"] th, html[data-layout="compact"] td { padding: 3px 6px; font-size: 11.5px; line-height: 1.25; }
html[data-layout="compact"] .tab-btn { padding: 4px 8px; font-size: 11.5px; }
html[data-layout="compact"] .svg-wrap { padding: 4px 6px; }
html[data-embedded="true"] .header-controls { display: none !important; }
html[data-embedded="true"] .footer { display: none !important; }
html[data-embedded="true"] .top-header { min-height: 34px; padding: 4px 12px; }
html[data-embedded="true"] .brand { font-size: 13.5px; }
.panel { display: none; }
.panel.active { display: block; width: 100%; }
.card {
  background: var(--bg-elevated); border: 1px solid var(--border);
  border-radius: 6px; overflow: hidden; margin-bottom: 12px;
}
.card-head {
  display: flex; align-items: center; justify-content: space-between; gap: 8px;
  padding: 8px 12px; background: var(--bg-surface); border-bottom: 1px solid var(--border);
  font-size: 13px; font-weight: 600;
}
.svg-wrap { padding: 8px 10px; overflow-x: auto; background: var(--bg-elevated); }
.svg-wrap svg { width: 100%; max-width: 100%; height: auto; display: block; }
.svg-wrap svg.wide-svg { width: auto; max-width: none; }
.svg-wrap svg.lad-svg { width: 100%; }
table { width: 100%; border-collapse: collapse; }
th {
  font-size: 11px; font-weight: 700; text-transform: uppercase; letter-spacing: 0.04em;
  text-align: left; padding: 7px 10px; background: var(--bg-surface);
  color: var(--ink-secondary); border-bottom: 1px solid var(--border);
}
td { font-size: 13px; padding: 7px 10px; border-bottom: 1px solid var(--border); }
tbody tr:hover td { background: var(--bg-surface); }
pre.code-well {
  margin: 0; padding: 12px 14px; overflow-x: auto;
  font-family: var(--font-mono); font-size: 13px; line-height: 1.5;
  background: #F1F3F6; color: #1E242B;
}
[data-theme="dark"] pre.code-well { background: #161A20; color: #E2E6EC; }
.footer {
  font-size: 11px; color: var(--ink-secondary); padding: 8px 14px;
  background: var(--bg-surface); border-top: 1px solid var(--border);
}
"""

_JS = """
(function () {
  var root = document.documentElement;
  function setActiveTab(id) {
    document.querySelectorAll('.tab-btn').forEach(function (b) {
      b.classList.toggle('active', b.getAttribute('data-tab') === id);
    });
    document.querySelectorAll('.panel').forEach(function (p) {
      p.classList.toggle('active', p.id === id);
    });
  }
  document.querySelectorAll('.tab-btn').forEach(function (b) {
    b.addEventListener('click', function () { setActiveTab(b.getAttribute('data-tab')); });
  });
  var themeBtn = document.getElementById('theme-toggle');
  if (themeBtn) {
    themeBtn.addEventListener('click', function () {
      var next = root.getAttribute('data-theme') === 'dark' ? 'light' : 'dark';
      root.setAttribute('data-theme', next);
    });
  }
  document.querySelectorAll('[data-set-layout]').forEach(function (b) {
    b.addEventListener('click', function () {
      var mode = b.getAttribute('data-set-layout');
      root.setAttribute('data-layout', mode);
      document.querySelectorAll('[data-set-layout]').forEach(function (x) {
        x.classList.toggle('active', x.getAttribute('data-set-layout') === mode);
      });
    });
  });
  var i18n = {
    en: {
      overview: 'Overview', diagrams: 'Diagrams', tables: 'Data Tables',
      hardware: 'Hardware & Network', diagnostics: 'Diagnostics', export: 'Export',
      theme: 'Toggle Theme', classic: 'Classic', compact: 'Compact',
      download_svg: 'Download SVG', download_csv: 'Download hardware.csv', download_json: 'Download JSON',
      kpi_format: 'Format', kpi_version: 'Version', kpi_blocks: 'Blocks',
      kpi_connections: 'Connections', kpi_comments: 'Comments', kpi_udfs: 'UDFs',
      kpi_devices: 'Devices', kpi_diagnostics: 'Diagnostics',
      project_summary: 'Project Summary', lbl_hardware: 'Hardware',
      lbl_metadata_only: 'Metadata Only', lbl_diagrams: 'Diagrams', lbl_vm_mappings: 'VM Mappings',
      card_blocks: 'Blocks', card_messages: 'Message Texts (Plain)',
      card_vm: 'VM Mappings', card_settings: 'Settings (Redacted)',
      card_hw: 'DEVICES & MODULES', card_diagnostics: 'Diagnostics'
    },
    es: {
      overview: 'Resumen', diagrams: 'Diagramas', tables: 'Tablas',
      hardware: 'Hardware y Red', diagnostics: 'Diagnóstico', export: 'Exportar',
      theme: 'Cambiar Tema', classic: 'Clásico', compact: 'Compacto',
      download_svg: 'Descargar SVG', download_csv: 'Descargar hardware.csv', download_json: 'Descargar JSON',
      kpi_format: 'Formato', kpi_version: 'Versión', kpi_blocks: 'Bloques',
      kpi_connections: 'Conexiones', kpi_comments: 'Comentarios', kpi_udfs: 'UDFs',
      kpi_devices: 'Dispositivos', kpi_diagnostics: 'Diagnóstico',
      project_summary: 'Resumen del Proyecto', lbl_hardware: 'Hardware',
      lbl_metadata_only: 'Solo Metadatos', lbl_diagrams: 'Diagramas', lbl_vm_mappings: 'Mapeos VM',
      card_blocks: 'Bloques', card_messages: 'Textos de Mensaje (Plano)',
      card_vm: 'Mapeos VM', card_settings: 'Configuración (Redactada)',
      card_hw: 'DISPOSITIVOS Y MÓDULOS', card_diagnostics: 'Diagnóstico'
    }
  };
  document.querySelectorAll('[data-set-lang]').forEach(function (b) {
    b.addEventListener('click', function () {
      var lang = b.getAttribute('data-set-lang');
      root.setAttribute('lang', lang);
      document.querySelectorAll('[data-set-lang]').forEach(function (x) {
        x.classList.toggle('active', x.getAttribute('data-set-lang') === lang);
      });
      var dict = i18n[lang] || i18n.en;
      document.querySelectorAll('[data-i18n]').forEach(function (el) {
        var key = el.getAttribute('data-i18n');
        if (dict[key]) el.textContent = dict[key];
      });
    });
  });
})();
"""


def render_html_dossier(dossier: ProjectDossier) -> str:
    """Render a self-contained single-file ISA-101.01 HTML dossier."""
    safe_dict = dossier.to_dict()
    json_str = json.dumps(safe_dict, indent=2)
    json_b64 = base64.b64encode(json_str.encode("utf-8")).decode("ascii")
    hw_csv = build_hardware_csv(dossier)
    hw_csv_b64 = base64.b64encode(hw_csv.encode("utf-8")).decode("ascii")

    svgs = render_dossier_svgs(dossier)
    counts = dossier.summary_counts()
    ver = (
        f"{dossier.version.major}.{dossier.version.minor}"
        if dossier.version.major is not None and dossier.version.minor is not None
        else "unknown"
    )
    title_name = dossier.path.rsplit("/", 1)[-1] or "LOGO! Project"

    # Build Diagram cards
    svg_cards: list[str] = []
    for fname, svg_xml in svgs:
        svg_b64 = base64.b64encode(svg_xml.encode("utf-8")).decode("ascii")
        svg_cards.append(
            '<div class="card">'
            f'<div class="card-head"><span class="mono">{_esc(fname)}</span>'
            f'<a class="btn" download="{_esc(fname)}" data-i18n="download_svg" '
            f'href="data:image/svg+xml;base64,{svg_b64}">Download SVG</a></div>'
            f'<div class="svg-wrap">{svg_xml}</div></div>'
        )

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

    # Diagnostics rows
    diag_rows: list[str] = []
    for d in dossier.diagnostics:
        sev_cls = f"sev-{d.severity.lower()}" if d.severity.lower() in ("warning", "error", "info") else ""
        diag_rows.append(
            f'<tr><td><span class="badge {sev_cls}">{_esc(d.severity)}</span></td>'
            f'<td class="mono">{_esc(d.code)}</td>'
            f'<td>{_esc(d.message)}</td>'
            f'<td class="mono">{_esc(d.location)}</td></tr>'
        )

    parts = [
        '<!DOCTYPE html><html lang="en" data-theme="light" data-layout="classic"><head>',
        '<meta charset="utf-8"/>',
        '<meta name="viewport" content="width=device-width, initial-scale=1"/>',
        f'<title>open-zba — {_esc(title_name)}</title>',
        f'<style>{_CSS}</style></head><body>',
        '<header class="top-header">',
        (f'<div class="brand"><span>open-zba</span><span class="badge">{_esc(dossier.format_id.upper())}</span>'
        f'<span>{_esc(title_name)}</span></div>'),
        '<div class="header-controls">',
        ('<div class="seg"><button type="button" class="active" data-set-layout="classic" data-i18n="classic">Classic</button>'
        '<button type="button" data-set-layout="compact" data-i18n="compact">Compact</button></div>'),
        ('<div class="seg"><button type="button" class="active" data-set-lang="en">EN</button>'
        '<button type="button" data-set-lang="es">ES</button></div>'),
        '<button type="button" id="theme-toggle" class="btn" data-i18n="theme">Toggle Theme</button>',
        '</div></header>',
        '<nav class="tab-bar">',
        '<button type="button" class="tab-btn active" data-tab="tab-overview" data-i18n="overview">Overview</button>',
        '<button type="button" class="tab-btn" data-tab="tab-diagrams" data-i18n="diagrams">Diagrams</button>',
        '<button type="button" class="tab-btn" data-tab="tab-tables" data-i18n="tables">Data Tables</button>',
        '<button type="button" class="tab-btn" data-tab="tab-hardware" data-i18n="hardware">Hardware &amp; Network</button>',
        '<button type="button" class="tab-btn" data-tab="tab-diagnostics" data-i18n="diagnostics">Diagnostics</button>',
        '<button type="button" class="tab-btn" data-tab="tab-export" data-i18n="export">Export</button>',
        '</nav><main class="workspace">',
        # Overview tab
        '<section id="tab-overview" class="panel active">',
        '<div class="kpi-row">',
        f'<span class="kpi"><span data-i18n="kpi_format">Format</span>: {_esc(dossier.format_id.upper())}</span>',
        f'<span class="kpi"><span data-i18n="kpi_version">Version</span>: {_esc(ver)}</span>',
        f'<span class="kpi"><span data-i18n="kpi_blocks">Blocks</span>: {counts["blocks"]}</span>',
        f'<span class="kpi"><span data-i18n="kpi_connections">Connections</span>: {counts["connections"]}</span>',
        f'<span class="kpi"><span data-i18n="kpi_comments">Comments</span>: {counts["comments"]}</span>',
        f'<span class="kpi"><span data-i18n="kpi_udfs">UDFs</span>: {counts["udfs"]}</span>',
        f'<span class="kpi"><span data-i18n="kpi_devices">Devices</span>: {counts["network_devices"]}</span>',
        f'<span class="kpi"><span data-i18n="kpi_diagnostics">Diagnostics</span>: {counts["diagnostics"]}</span>',
        '</div>',
        '<div class="card"><div class="card-head" data-i18n="project_summary">Project Summary</div>',
        '<table><tbody>',
        f'<tr><th data-i18n="lbl_hardware">Hardware</th><td class="mono">{_esc(dossier.hardware or "-")}</td></tr>',
        f'<tr><th data-i18n="lbl_metadata_only">Metadata Only</th><td>{_esc(dossier.metadata_only)}</td></tr>',
        f'<tr><th data-i18n="lbl_diagrams">Diagrams</th><td class="num">{counts["diagrams"]}</td></tr>',
        f'<tr><th data-i18n="lbl_vm_mappings">VM Mappings</th><td class="num">{counts["vm_mappings"]}</td></tr>',
        '</tbody></table></div></section>',
        # Diagrams tab
        '<section id="tab-diagrams" class="panel">',
        "".join(svg_cards),
        '</section>',
        # Data Tables tab
        '<section id="tab-tables" class="panel">',
        ('<div class="card"><div class="card-head" data-i18n="card_blocks">Blocks</div>'
        '<table><thead><tr><th>ID</th><th>Opcode</th><th>Name</th><th>Comment</th></tr></thead><tbody>'),
        "".join(block_rows) or '<tr><td colspan="4">No blocks extracted.</td></tr>',
        '</tbody></table></div>',
        ('<div class="card"><div class="card-head" data-i18n="card_messages">Message Texts (Plain)</div>'
        '<table><thead><tr><th>Block</th><th>Text ID</th><th>Plain Text</th></tr></thead><tbody>'),
        "".join(msg_rows) or '<tr><td colspan="3">No message texts.</td></tr>',
        '</tbody></table></div>',
        ('<div class="card"><div class="card-head" data-i18n="card_vm">VM Mappings</div>'
        '<table><thead><tr><th>Address</th><th>Length</th><th>Param Item</th></tr></thead><tbody>'),
        "".join(vm_rows) or '<tr><td colspan="3">No VM mappings.</td></tr>',
        '</tbody></table></div>',
        ('<div class="card"><div class="card-head" data-i18n="card_settings">Settings (Redacted)</div>'
        '<table><thead><tr><th>Key</th><th>Value</th></tr></thead><tbody>'),
        "".join(setting_rows) or '<tr><td colspan="2">No settings extracted.</td></tr>',
        '</tbody></table></div></section>',
        # Hardware tab
        '<section id="tab-hardware" class="panel">',
        ('<div class="card"><div class="card-head"><span data-i18n="card_hw">DEVICES &amp; MODULES</span>'
        f'<a class="btn btn-primary" download="hardware.csv" data-i18n="download_csv" '
        f'href="data:text/csv;base64,{hw_csv_b64}">Download hardware.csv</a></div>'
        '<table><thead><tr><th>Name</th><th>Model</th><th>Category</th><th>Address</th><th>Details</th></tr></thead><tbody>'),
        "".join(hw_rows) or '<tr><td colspan="5">No hardware inventory available.</td></tr>',
        '</tbody></table></div></section>',
        # Diagnostics tab
        '<section id="tab-diagnostics" class="panel">',
        ('<div class="card"><div class="card-head" data-i18n="card_diagnostics">Diagnostics</div>'
        '<table><thead><tr><th>Severity</th><th>Code</th><th>Message</th><th>Location</th></tr></thead><tbody>'),
        "".join(diag_rows) or '<tr><td colspan="4">No diagnostics emitted.</td></tr>',
        '</tbody></table></div></section>',
        # Export tab
        '<section id="tab-export" class="panel">',
        ('<div class="card"><div class="card-head"><span class="mono">dossier.json</span>'
        f'<a class="btn btn-primary" download="dossier.json" data-i18n="download_json" '
        f'href="data:application/json;base64,{json_b64}">Download JSON</a></div>'
        f'<pre class="code-well">{_esc(json_str)}</pre></div></section>'),
        '</main>',
        ('<footer class="footer">open-loguito / open-zba · Clean-room MIT offline inspector · '
        'Not affiliated with Siemens AG · Credentials redacted to &lt;set&gt;/&lt;none&gt;.</footer>'),
        f'<script>{_JS}</script></body></html>',
    ]
    return "".join(parts)
