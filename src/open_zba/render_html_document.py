"""Self-contained dossier document assembly."""

from __future__ import annotations

import base64
import json

from open_zba.model import ProjectDossier
from open_zba.render_hardware import render_hardware_panel_html
from open_zba.render_hmi import render_hmi_panel_html
from open_zba.render_html_cards import (
    _build_compact_diagram_cards,
    _build_diagram_cards_and_explorer,
)
from open_zba.render_html_csv import build_hardware_csv
from open_zba.render_html_rows import _build_table_rows
from open_zba.render_html_script import _JS
from open_zba.render_html_styles import _CSS
from open_zba.render_html_utils import _esc
from open_zba.render_il import export_project_il
from open_zba.render_svg import render_dossier_views


def render_html_dossier(dossier: ProjectDossier) -> str:
    """Render a self-contained single-file ISA-101.01 HTML dossier."""
    safe_dict = dossier.to_dict()
    json_str = json.dumps(safe_dict, indent=2)
    json_b64 = base64.b64encode(json_str.encode("utf-8")).decode("ascii")
    hw_csv = build_hardware_csv(dossier)
    hw_csv_b64 = base64.b64encode(hw_csv.encode("utf-8")).decode("ascii")
    il_all = export_project_il(dossier)
    il_all_b64 = base64.b64encode(il_all.encode("utf-8")).decode("ascii")

    views = render_dossier_views(dossier)
    counts = dossier.summary_counts()
    ver = (
        f"{dossier.version.major}.{dossier.version.minor}"
        if dossier.version.major is not None and dossier.version.minor is not None
        else "unknown"
    )
    title_name = dossier.path.rsplit("/", 1)[-1] or "LOGO! Project"

    # Pair each rendered diagram card with its source Diagram for the ST view.
    diagram_for_view: dict[int, object] = {}
    diagram_view_positions = [
        pos for pos, view in enumerate(views) if view.get("kind") in ("FBD", "LAD")
    ]
    if len(diagram_view_positions) == len(dossier.diagrams):
        for pos, diagram in zip(diagram_view_positions, dossier.diagrams):
            diagram_for_view[pos] = diagram

    svg_cards, be_items = _build_diagram_cards_and_explorer(dossier, views, diagram_for_view)

    rows = _build_table_rows(dossier, safe_dict, title_name)
    (
        block_rows, _msg_rows, vm_rows, setting_rows, hw_rows, all_diagnostics,
        diag_rows, xref_rows, hist_rows,
    ) = rows

    # Tab counts (matching open-awl canonical tab bar)
    n_blocks_tab = len(views)
    n_symbols_tab = len(block_rows) + len(vm_rows)
    n_xref_tab = len(xref_rows)
    n_lint_tab = len(diag_rows)
    n_hw_tab = len(hw_rows)
    n_err = sum(1 for d in all_diagnostics if d.severity.lower() == "error")
    n_warn = sum(1 for d in all_diagnostics if d.severity.lower() in ("warning", "warn"))
    n_info = len(all_diagnostics) - n_err - n_warn
    project_stem = title_name.rsplit(".", 1)[0] if "." in title_name else title_name
    meta_extra = f" &middot; {_esc(dossier.hardware)}" if dossier.hardware else f" &middot; {_esc(dossier.format_id.upper())}"

    compact_diag_cards = _build_compact_diagram_cards(views)

    parts = [
        '<!DOCTYPE html><html lang="en" data-theme="light" data-layout="classic"><head>',
        '<meta charset="utf-8"/>',
        '<meta name="viewport" content="width=device-width, initial-scale=1"/>',
        '<meta http-equiv="Content-Security-Policy" content="default-src \'none\'; img-src \'self\' data: blob:; style-src \'unsafe-inline\'; script-src \'unsafe-inline\';"/>',
        f'<title>open-zba — {_esc(title_name)}</title>',
        f'<style>{_CSS}</style></head><body>',
        (
            '<script>try{if(window.self!==window.top){document.documentElement.setAttribute("data-embedded","true");}'
            'else{var _t=localStorage.getItem("open_zba_theme");if(_t==="dark"||_t==="light")'
            'document.documentElement.setAttribute("data-theme",_t);'
            'var _l=localStorage.getItem("open_zba_layout");if(_l==="compact"||_l==="classic")'
            'document.documentElement.setAttribute("data-layout",_l);}}catch(e){}</script>'
        ),
        '<header class="top-header">',
        (
            '<div class="brand">'
            f'<h1>{_esc(project_stem)}</h1>'
            f'<div class="meta"><span data-i18n="dossier_meta">open-zba ISA-101 Dossier</span>'
            f' &middot; LOGO!Soft Comfort v{_esc(ver)}{meta_extra}</div>'
            '</div>'
        ),
        (
            '<div class="kpis" id="kpi-bar">'
            f'<span class="kpi">{counts["blocks"]} <span data-i18n="kpi_blocks_lbl">Blocks</span></span>'
            f'<span class="kpi">{n_symbols_tab} <span data-i18n="kpi_symbols_lbl">Symbols</span></span>'
            f'<span class="kpi">{counts["connections"]} <span data-i18n="kpi_wires_lbl">Wires</span></span>'
            f'<span class="kpi sev-error">! {n_err} <span data-i18n="kpi_errors_lbl">Errors</span></span>'
            f'<span class="kpi sev-warn">&#9650; {n_warn} <span data-i18n="kpi_warnings_lbl">Warnings</span></span>'
            f'<span class="kpi sev-info">&#9670; {n_info} <span data-i18n="kpi_info_lbl">Info</span></span>'
            '</div>'
        ),
        '<div class="header-right"><div class="header-controls">',
        ('<div class="seg"><button type="button" class="active" data-set-layout="classic" data-i18n="classic">Classic</button>'
        '<button type="button" data-set-layout="compact" data-i18n="compact">Compact</button></div>'),
        ('<div class="seg"><button type="button" class="active" data-set-lang="en">EN</button>'
        '<button type="button" data-set-lang="es">ES</button></div>'),
        '<button type="button" id="theme-toggle" class="btn" data-i18n="theme">Toggle Theme</button>',
        '</div></div></header>',
        '<nav class="tab-bar">',
        f'<button type="button" class="tab-btn active" data-tab="tab-blocks"><span data-i18n="tab_blocks">Blocks &amp; Diagrams</span> ({n_blocks_tab})</button>',
        f'<button type="button" class="tab-btn" data-tab="tab-symbols"><span data-i18n="tab_symbols">Symbol Table</span> ({n_symbols_tab})</button>',
        f'<button type="button" class="tab-btn" data-tab="tab-xref"><span data-i18n="tab_xref">Cross-Reference</span> ({n_xref_tab})</button>',
        f'<button type="button" class="tab-btn" data-tab="tab-lint"><span data-i18n="tab_lint">Lint</span> ({n_lint_tab})</button>',
        f'<button type="button" class="tab-btn" data-tab="tab-hmi"><span data-i18n="card_messages">LCD / TDE</span> ({sum(len(d.messages) for d in dossier.diagrams)})</button>',
        f'<button type="button" class="tab-btn" data-tab="tab-hardware"><span data-i18n="tab_hardware">Hardware</span> ({n_hw_tab})</button>',
        '<button type="button" class="tab-btn" data-tab="tab-export"><span data-i18n="tab_export">Export</span></button>',
        '</nav><main class="workspace">',
        # 1. Blocks & Diagrams tab (default active, 2-pane Block Explorer + Viewer Pane)
        '<section id="tab-blocks" class="panel active">',
        '<div class="be-layout">',
        '<aside class="block-explorer" aria-label="Block Explorer">',
        '<div class="be-title" data-i18n="be_title">BLOCK EXPLORER</div>',
        ('<div class="be-filter-wrap">'
        '<input type="search" id="be-filter" class="be-filter" '
        'placeholder="Filter blocks..." data-i18n-placeholder="be_filter"/></div>'),
        '<div class="be-list">',
        "".join(be_items),
        '</div>',
        '</aside>',
        '<div class="viewer-pane">',
        '<div id="be-detail" class="be-detail" role="status"></div>',
        "".join(svg_cards),
        '</div></div>',
        '</section>',
        # 2. Symbol Table tab
        '<section id="tab-symbols" class="panel">',
        ('<div class="card"><div class="card-head" data-i18n="card_blocks">Blocks</div>'
        '<table><thead><tr><th>ID</th><th>Opcode</th><th>Name</th><th>Comment</th></tr></thead><tbody>'),
        "".join(block_rows) or '<tr><td colspan="4">No blocks extracted.</td></tr>',
        '</tbody></table></div>',
        ('<div class="card"><div class="card-head" data-i18n="card_messages">Message Texts (LCD / TDE)</div>'
        + (render_hmi_panel_html(dossier) or '<div data-i18n="hmi_empty">No message texts or backlight flags.</div>')
        + '</div>'),
        ('<div class="card"><div class="card-head" data-i18n="card_vm">VM Mappings</div>'
        '<table><thead><tr><th>Address</th><th>Length</th><th>Param Item</th></tr></thead><tbody>'),
        "".join(vm_rows) or '<tr><td colspan="3">No VM mappings.</td></tr>',
        '</tbody></table></div></section>',
        # 3. Cross-Reference tab
        '<section id="tab-xref" class="panel">',
        ('<div class="card"><div class="card-head" data-i18n="card_xref">Cross-Reference (Wires &amp; Connections)</div>'
        '<table><thead><tr><th>Source Block</th><th>Source Pin</th><th>Target Block</th>'
        '<th>Target Pin</th><th>Negated</th><th>Kind</th></tr></thead><tbody>'),
        "".join(xref_rows) or '<tr><td colspan="6">No connections extracted.</td></tr>',
        '</tbody></table></div></section>',
        # 4. Lint tab (KPI strip + Project Summary + Diagnostics)
        '<section id="tab-lint" class="panel">',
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
        '</tbody></table></div>',
        ('<div class="card"><div class="card-head" data-i18n="card_diagnostics">Diagnostics &amp; Lint</div>'
        '<table><thead><tr><th>Severity</th><th>Code</th><th>Message</th><th>Location</th></tr></thead><tbody>'),
        "".join(diag_rows) or '<tr><td colspan="4">No diagnostics emitted.</td></tr>',
        '</tbody></table></div></section>',
        '<section id="tab-hmi" class="panel">',
        ('<div class="card"><div class="card-head" data-i18n="card_messages">Message Texts (LCD / TDE)</div>'
        + (render_hmi_panel_html(dossier) or '<div data-i18n="hmi_empty">No message texts or backlight flags.</div>')
        + '</div></section>'),
        # 5. Hardware tab
        '<section id="tab-hardware" class="panel">',
        render_hardware_panel_html(dossier),
        ('<div class="card"><div class="card-head"><span data-i18n="card_hw">DEVICES &amp; MODULES</span>'
        f'<a class="btn btn-primary" download="hardware.csv" data-i18n="download_csv" '
        f'href="data:text/csv;base64,{hw_csv_b64}">Download hardware.csv</a></div>'
        '<table><thead><tr><th>Name</th><th>Model</th><th>Category</th><th>Address</th><th>Details</th></tr></thead><tbody>'),
        "".join(hw_rows) or '<tr><td colspan="5">No hardware inventory available.</td></tr>',
        '</tbody></table></div></section>',
        # 6. Export tab (dossier.json + .il + redacted settings + drawing history)
        '<section id="tab-export" class="panel">',
        ('<div class="card"><div class="card-head"><span class="mono">dossier.json</span>'
        f'<a class="btn btn-primary" download="dossier.json" data-i18n="download_json" '
        f'href="data:application/json;base64,{json_b64}">Download JSON</a></div>'
        f'<pre class="code-well">{_esc(json_str)}</pre></div>'),
        ('<div class="card"><div class="card-head"><span class="mono">program.il</span>'
        '<div class="card-actions">'
        '<button type="button" class="btn" data-copy-st="export-il-code" data-i18n="copy_il">Copy IL</button>'
        f'<a class="btn btn-primary" download="program.il" data-i18n="download_il" '
        f'href="data:text/plain;base64,{il_all_b64}">Download .il</a>'
        '</div></div>'
        f'<pre class="code-well"><code id="export-il-code">{_esc(il_all)}</code></pre></div>'),
        ('<div class="card"><div class="card-head" data-i18n="card_settings">Settings (Redacted)</div>'
        '<table><thead><tr><th>Key</th><th>Value</th></tr></thead><tbody>'),
        "".join(setting_rows) or '<tr><td colspan="2">No settings extracted.</td></tr>',
        '</tbody></table></div>',
        ('<div class="card"><div class="card-head" data-i18n="card_history">Drawing History</div>'
        '<table><thead><tr><th>Author</th><th>Date</th><th>Comment</th></tr></thead><tbody>'),
        "".join(hist_rows) or '<tr><td colspan="3">No drawing history recorded.</td></tr>',
        '</tbody></table></div></section>',
        '</main>',
        # True sibling .compact-shell scrollable sidebar layout (1:1 parity with open-awl)
        '<div class="compact-shell" id="compact-shell">',
        '<aside class="compact-sidebar">',
        (
            f'<div><div class="compact-brand-title">{_esc(project_stem)}</div>'
            f'<div class="compact-brand-sub">open-zba &middot; LOGO!Soft Comfort v{_esc(ver)}</div></div>'
        ),
        '<nav class="compact-nav" id="compact-nav">',
        '<a href="#compact-overview" data-i18n="nav_overview">Overview</a>',
        f'<a href="#compact-blocks"><span data-i18n="tab_blocks">Blocks &amp; Diagrams</span> ({n_blocks_tab})</a>',
        f'<a href="#compact-symbols"><span data-i18n="tab_symbols">Symbol Table</span> ({n_symbols_tab})</a>',
        '<a href="#compact-hmi" data-i18n="card_messages">LCD / TDE</a>',
        f'<a href="#compact-xref"><span data-i18n="tab_xref">Cross-Reference</span> ({n_xref_tab})</a>',
        f'<a href="#compact-lint"><span data-i18n="tab_lint">Lint</span> ({n_lint_tab})</a>',
        f'<a href="#compact-hardware"><span data-i18n="tab_hardware">Hardware</span> ({n_hw_tab})</a>',
        '<a href="#compact-export" data-i18n="tab_export">Export</a>',
        '</nav>',
        '<button type="button" class="btn compact-theme-btn" id="compact-theme-toggle" data-i18n="theme">Toggle Theme</button>',
        '</aside>',
        '<div class="compact-main">',
        '<section id="compact-overview" class="compact-section">',
        '<div class="compact-overview-head">',
        f'<h1>{_esc(project_stem)}</h1>',
        (
            '<div class="kpis">'
            f'<span class="kpi">{counts["blocks"]} <span data-i18n="kpi_blocks_lbl">Blocks</span></span>'
            f'<span class="kpi">{n_symbols_tab} <span data-i18n="kpi_symbols_lbl">Symbols</span></span>'
            f'<span class="kpi">{counts["connections"]} <span data-i18n="kpi_wires_lbl">Wires</span></span>'
            f'<span class="kpi sev-error">! {n_err} <span data-i18n="kpi_errors_lbl">Errors</span></span>'
            f'<span class="kpi sev-warn">&#9650; {n_warn} <span data-i18n="kpi_warnings_lbl">Warnings</span></span>'
            f'<span class="kpi sev-info">&#9670; {n_info} <span data-i18n="kpi_info_lbl">Info</span></span>'
            '</div>'
        ),
        '</div>',
        '<div class="kpi-grid">',
        f'<div class="kpi-card"><div class="kpi-card-label" data-i18n="kpi_format">Format</div><div class="kpi-card-value">{_esc(dossier.format_id.upper())}</div></div>',
        f'<div class="kpi-card"><div class="kpi-card-label" data-i18n="kpi_version">Version</div><div class="kpi-card-value">{_esc(ver)}</div></div>',
        f'<div class="kpi-card"><div class="kpi-card-label" data-i18n="lbl_hardware">Hardware</div><div class="kpi-card-value">{_esc(dossier.hardware or "-")}</div></div>',
        f'<div class="kpi-card"><div class="kpi-card-label" data-i18n="lbl_diagrams">Diagrams</div><div class="kpi-card-value">{counts["diagrams"]}</div></div>',
        f'<div class="kpi-card"><div class="kpi-card-label" data-i18n="kpi_comments">Comments</div><div class="kpi-card-value">{counts["comments"]}</div></div>',
        f'<div class="kpi-card"><div class="kpi-card-label" data-i18n="kpi_udfs">UDFs</div><div class="kpi-card-value">{counts["udfs"]}</div></div>',
        '</div></section>',
        f'<section id="compact-blocks" class="compact-section"><h2><span data-i18n="tab_blocks">Blocks &amp; Diagrams</span> ({n_blocks_tab})</h2>'
        + "".join(compact_diag_cards)
        + '</section>',
        f'<section id="compact-symbols" class="compact-section"><h2><span data-i18n="tab_symbols">Symbol Table</span> ({n_symbols_tab})</h2>'
        '<div style="overflow-x:auto"><table><thead><tr><th>ID</th><th>Opcode</th><th>Name</th><th>Comment</th></tr></thead><tbody>'
        + ("".join(block_rows) or '<tr><td colspan="4">No blocks extracted.</td></tr>')
        + '</tbody></table></div></section>',
        '<section id="compact-hmi" class="compact-section"><h2 data-i18n="card_messages">Message Texts (LCD / TDE)</h2>'
        + (render_hmi_panel_html(dossier) or '<div data-i18n="hmi_empty">No message texts or backlight flags.</div>')
        + '</section>',
        f'<section id="compact-xref" class="compact-section"><h2><span data-i18n="tab_xref">Cross-Reference</span> ({n_xref_tab})</h2>'
        '<div style="overflow-x:auto"><table><thead><tr><th>Source Block</th><th>Source Pin</th><th>Target Block</th>'
        '<th>Target Pin</th><th>Negated</th><th>Kind</th></tr></thead><tbody>'
        + ("".join(xref_rows) or '<tr><td colspan="6">No connections extracted.</td></tr>')
        + '</tbody></table></div></section>',
        f'<section id="compact-lint" class="compact-section"><h2><span data-i18n="tab_lint">Lint</span> ({n_lint_tab})</h2>'
        '<div style="overflow-x:auto"><table><thead><tr><th>Severity</th><th>Code</th><th>Message</th><th>Location</th></tr></thead><tbody>'
        + ("".join(diag_rows) or '<tr><td colspan="4">No diagnostics emitted.</td></tr>')
        + '</tbody></table></div></section>',
        f'<section id="compact-hardware" class="compact-section"><h2><span data-i18n="tab_hardware">Hardware</span> ({n_hw_tab})</h2>'
        f'{render_hardware_panel_html(dossier)}'
        f'<div style="margin-bottom:8px"><a class="btn btn-primary" download="hardware.csv" data-i18n="download_csv" '
        f'href="data:text/csv;base64,{hw_csv_b64}">Download hardware.csv</a></div>'
        '<div style="overflow-x:auto"><table><thead><tr><th>Name</th><th>Model</th><th>Category</th><th>Address</th><th>Details</th></tr></thead><tbody>'
        + ("".join(hw_rows) or '<tr><td colspan="5">No hardware inventory available.</td></tr>')
        + '</tbody></table></div></section>',
        '<section id="compact-export" class="compact-section"><h2 data-i18n="tab_export">Export</h2>'
        '<div style="margin-bottom:8px"><a class="btn btn-primary" download="dossier.json" data-i18n="download_json" '
        f'href="data:application/json;base64,{json_b64}">Download JSON</a></div>'
        '<div style="overflow-x:auto;margin-bottom:12px"><table><thead><tr><th>Key</th><th>Value</th></tr></thead><tbody>'
        + ("".join(setting_rows) or '<tr><td colspan="2">No settings extracted.</td></tr>')
        + f'</tbody></table></div><pre class="code-well">{_esc(json_str)}</pre></section>',
        '</div></div>',
        ('<footer class="footer">open-loguito / open-zba · Clean-room MIT offline inspector · '
        'Not affiliated with Siemens AG · Credentials redacted to &lt;set&gt;/&lt;none&gt;.</footer>'),
        f'<script>{_JS}</script></body></html>',
    ]
    return "".join(parts)
