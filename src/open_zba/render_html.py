"""Self-contained ISA-101.01 HTML dossier generator for open-zba (pure stdlib)."""

from __future__ import annotations

import base64
import csv
import html
import io
import json
import re

from open_zba.fbd_to_st import lower_diagram_to_st
from open_zba.lint import lint_dossier
from open_zba.model import ProjectDossier, rtf_to_plain_text
from open_zba.render_hardware import csv_safe_cell, render_hardware_panel_html
from open_zba.render_hmi import render_hmi_panel_html
from open_zba.render_il import export_project_il, render_diagram_il
from open_zba.render_svg import render_dossier_views

_CTRL_CHARS_RE = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\ud800-\udfff\ufffe\uffff]")


def _esc(val: object) -> str:
    if val is None or not isinstance(val, (str, int, float, bool)):
        return ""
    text = _CTRL_CHARS_RE.sub("", str(val))
    if "JSerObject(" in text:
        return ""
    return html.escape(text, quote=True)


def build_hardware_csv(dossier: ProjectDossier) -> str:
    """Build an ISA-101.01 Section 3g ``hardware.csv`` string for ``dossier``."""
    buf = io.StringIO()
    writer = csv.writer(buf)

    def safe_row(row: list[object]) -> list[object]:
        return [csv_safe_cell(cell) for cell in row]

    writer.writerow(["Name", "Model", "Category", "Address", "Details"])
    if dossier.hardware:
        writer.writerow(
            safe_row(
                [
                    dossier.path.rsplit("/", 1)[-1] or "LOGO",
                    dossier.hardware,
                    "CPU",
                    "-",
                    f"Format: {dossier.format_id.upper()}",
                ]
            )
        )
    for dev in dossier.network_devices:
        writer.writerow(
            safe_row(
                [
                    dev.name or dev.id,
                    dev.type or "LOGO",
                    "DEVICE",
                    dev.ip or "-",
                    f"Subnet: {dev.subnet or '-'} Gateway: {dev.gateway or '-'}",
                ]
            )
        )
    for ec in dossier.ethernet_connections:
        writer.writerow(
            safe_row(
                [
                    ec.name or "Conn",
                    ec.protocol or "S7",
                    f"ETH_{ec.role.upper() or 'PEER'}",
                    ec.remote_ip or "-",
                    f"Local TSAP: {ec.local_tsap or '-'} Remote TSAP: {ec.remote_tsap or '-'} Transfers: {len(ec.transfers)}",
                ]
            )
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
  --font-mono: ui-monospace, "Cascadia Code", "JetBrains Mono", Consolas, monospace;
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
  display: flex; align-items: center; justify-content: space-between; flex-wrap: wrap; gap: 12px;
  padding: 8px 18px;
  background: var(--bg-surface); border-bottom: 1px solid var(--border);
}
.brand { display: flex; flex-direction: column; gap: 2px; }
.brand h1 { margin: 0; font-size: 20px; font-weight: 700; letter-spacing: 0.01em; line-height: 1.2; }
.brand .meta { font-size: 12px; color: var(--ink-secondary); font-weight: 400; }
.header-right { display: flex; gap: 8px; align-items: center; flex-wrap: wrap; }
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
  font-family: inherit; font-size: 13px; font-weight: 600; line-height: 1.3;
  padding: 8px 12px; background: transparent; border: 0;
  border-bottom: 2px solid transparent; color: var(--ink-secondary); cursor: pointer;
}
.tab-btn.active { color: #1D4ED8; border-bottom-color: #2563EB; }
[data-theme="dark"] .tab-btn.active { color: #93C5FD; border-bottom-color: #2563EB; }
.kpis {
  display: flex; flex-wrap: wrap; gap: 8px; align-items: center;
}
.kpi-row { display: flex; flex-wrap: wrap; gap: 8px; margin-bottom: 12px; }
.kpi {
  display: inline-flex; align-items: center; gap: 4px; height: 26px; padding: 0 10px;
  font-size: 12px; font-weight: 600; border-radius: 4px; border: 1px solid #CFD5DE;
  background: #FFFFFF; color: #1E242B; white-space: nowrap; font-variant-numeric: tabular-nums;
}
[data-theme="dark"] .kpi {
  background: #2D3540; border-color: #38414D; color: #E2E6EC;
}
.badge {
  display: inline-flex; align-items: center; font-size: 11px; font-weight: 600;
  padding: 2px 7px; border-radius: 4px; border: 1px solid var(--border);
  background: var(--bg-surface); color: var(--ink-secondary); white-space: nowrap;
}
.sev-warning, .kpi.sev-warn { background: #FEF3C7; border-color: #D97706; color: #B45309; }
.sev-error, .kpi.sev-error { background: #FEE2E2; border-color: #DC2626; color: #B91C1C; }
.sev-info, .kpi.sev-info { background: #E0F2FE; border-color: #0369A1; color: #0369A1; }
[data-theme="dark"] .sev-warning, [data-theme="dark"] .kpi.sev-warn { background: rgba(217, 119, 6, 0.22); border-color: #F59E0B; color: #FCD34D; }
[data-theme="dark"] .sev-error, [data-theme="dark"] .kpi.sev-error { background: rgba(220, 38, 38, 0.22); border-color: #EF4444; color: #FCA5A5; }
[data-theme="dark"] .sev-info, [data-theme="dark"] .kpi.sev-info { background: rgba(3, 105, 161, 0.24); border-color: #38BDF8; color: #93C5FD; }
.workspace { padding: 12px; width: 100%; max-width: none; }
html[data-layout="compact"] .workspace { padding: 6px 8px; width: 100%; max-width: none; }
html[data-layout="compact"] .kpi-row { gap: 4px; margin-bottom: 6px; }
html[data-layout="compact"] .card { margin-bottom: 6px; border-radius: 4px; }
html[data-layout="compact"] .card-head { padding: 4px 8px; font-size: 11.5px; }
html[data-layout="compact"] th, html[data-layout="compact"] td { padding: 3px 6px; font-size: 11.5px; line-height: 1.25; }
html[data-layout="compact"] .tab-btn { padding: 4px 8px; font-size: 11.5px; }
html[data-layout="compact"] .svg-wrap { padding: 4px 6px; }
html[data-embedded="true"] .header-controls { display: none !important; }
html[data-embedded="true"] .footer { display: none !important; }
html[data-embedded="true"] .compact-theme-btn { display: none !important; }
/* Compact Sidebar Layout Mode (1:1 parity with open-awl) */
.compact-shell { display: none; }
[data-layout="compact"] header.top-header,
[data-layout="compact"] nav.tab-bar,
[data-layout="compact"] main.workspace { display: none !important; }
[data-layout="compact"] .compact-shell {
  display: grid;
  grid-template-columns: 220px minmax(0, 1fr);
  min-height: 100vh;
  width: 100%;
  background: var(--bg-canvas);
}
.compact-sidebar {
  background: var(--bg-surface);
  border-right: 1px solid var(--border);
  padding: 16px 14px;
  position: sticky;
  top: 0;
  height: 100vh;
  overflow-y: auto;
  display: flex;
  flex-direction: column;
  gap: 14px;
}
.compact-brand-title { font-weight: 700; font-size: 16px; color: var(--ink-primary); word-break: break-word; }
.compact-brand-sub { font-size: 12px; color: var(--ink-secondary); }
.compact-nav { display: flex; flex-direction: column; gap: 2px; }
.compact-nav a {
  color: var(--ink-primary);
  text-decoration: none;
  padding: 6px 10px;
  border-radius: 5px;
  font-size: 13px;
  font-weight: 500;
}
.compact-nav a:hover { background: var(--bg-canvas); color: var(--accent-active); }
.compact-main {
  padding: 20px 24px 40px;
  max-width: none;
  width: 100%;
  min-width: 0;
}
.compact-overview-head {
  display: flex;
  justify-content: space-between;
  align-items: center;
  flex-wrap: wrap;
  gap: 10px;
  margin-bottom: 14px;
}
.compact-overview-head h1 { margin: 0; font-size: 20px; font-weight: 700; color: var(--ink-primary); }
.kpi-grid {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(175px, 1fr));
  gap: 10px;
  margin-bottom: 6px;
}
.kpi-card {
  background: var(--bg-surface);
  border: 1px solid var(--border);
  border-radius: 5px;
  padding: 10px 12px;
}
.kpi-card-label {
  font-size: 11px;
  text-transform: uppercase;
  letter-spacing: 0.04em;
  color: var(--ink-secondary);
}
.kpi-card-value {
  font-size: 16px;
  font-weight: 700;
  margin-top: 3px;
  color: var(--ink-primary);
  font-variant-numeric: tabular-nums;
  word-break: break-word;
}
.compact-section {
  background: var(--bg-elevated);
  border: 1px solid var(--border);
  border-radius: 5px;
  padding: 16px 18px;
  margin-bottom: 18px;
}
.compact-section h2 {
  margin: 0 0 12px;
  font-size: 16px;
  font-weight: 700;
  color: var(--ink-primary);
  border-bottom: 1px solid var(--border);
  padding-bottom: 6px;
}
.compact-block-card {
  border: 1px solid var(--border);
  border-radius: 5px;
  background: var(--bg-surface);
  padding: 10px 12px;
  margin-bottom: 12px;
}
.compact-block-head {
  display: flex;
  justify-content: space-between;
  align-items: center;
  flex-wrap: wrap;
  gap: 8px;
  margin-bottom: 8px;
  font-size: 13px;
  font-weight: 600;
}
.compact-block-card .svg-wrap { padding: 6px; border-radius: 4px; border: 1px solid var(--border); }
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
.card.zoom-100 .svg-wrap svg { width: auto; max-width: none; }
.seg button:disabled { opacity: 0.45; cursor: not-allowed; }
.svg-wrap svg.lad-svg { width: 100%; }
table { width: 100%; border-collapse: collapse; }
th {
  font-size: 11px; font-weight: 700; text-transform: uppercase; letter-spacing: 0.04em;
  text-align: left; padding: 7px 10px; background: var(--bg-surface);
  color: var(--ink-secondary); border-bottom: 1px solid var(--border);
}
td { font-size: 13px; padding: 7px 10px; border-bottom: 1px solid var(--border); }
.be-layout {
  display: grid;
  grid-template-columns: 260px minmax(0, 1fr);
  gap: 12px;
  align-items: start;
}
html[data-layout="compact"] .be-layout {
  grid-template-columns: 220px minmax(0, 1fr);
  gap: 8px;
}
.block-explorer {
  background: var(--bg-elevated);
  border: 1px solid var(--border);
  border-radius: 6px;
  overflow: hidden;
}
.be-title {
  font-size: 11px; font-weight: 700; text-transform: uppercase; letter-spacing: 0.05em;
  padding: 8px 12px; background: var(--bg-surface); color: var(--ink-secondary);
  border-bottom: 1px solid var(--border);
}
.be-filter-wrap { padding: 8px 10px; border-bottom: 1px solid var(--border); }
.be-filter {
  width: 100%; height: 28px; padding: 0 8px;
  font-family: inherit; font-size: 12px;
  color: var(--ink-primary); background: var(--bg-elevated);
  border: 1px solid var(--border); border-radius: 4px;
}
.be-filter:focus-visible { outline: 2px solid #2563EB; outline-offset: 1px; }
.be-group-lbl {
  font-size: 10.5px; font-weight: 700; text-transform: uppercase; letter-spacing: 0.05em;
  padding: 8px 10px 4px; color: var(--ink-secondary);
}
.be-list { overflow-y: auto; max-height: 600px; }
.blk-jump:hover rect:first-of-type { stroke: #2563EB; stroke-width: 2.2; }
.be-item {
  width: 100%; display: flex; align-items: center; justify-content: space-between; gap: 8px;
  text-align: left; font-family: inherit; font-size: 13px; font-weight: 400;
  padding: 7px 10px; background: transparent; color: var(--ink-primary);
  border: 0; border-left: 3px solid transparent; cursor: pointer;
}
.be-item:hover { background: #F7F8FA; }
[data-theme="dark"] .be-item:hover { background: #333C48; }
.be-item.active {
  border-left-color: #2563EB; font-weight: 600;
  color: #1D4ED8; background: #DBEAFE;
}
[data-theme="dark"] .be-item.active {
  color: #E2E6EC; background: rgba(37, 99, 235, 0.24);
}
.be-item.active:hover { background: #DBEAFE; }
[data-theme="dark"] .be-item.active:hover { background: rgba(37, 99, 235, 0.24); }
.be-badge {
  font-family: inherit; font-size: 11px; font-weight: 600; letter-spacing: 0.03em;
  text-transform: uppercase; padding: 2px 6px; border-radius: 4px;
  border: 1px solid #CFD5DE; background: #F7F8FA; color: #525D6B;
  white-space: nowrap; flex-shrink: 0;
}
[data-theme="dark"] .be-badge {
  border-color: #38414D; background: #252B33; color: #CBD5E1;
}
.be-item.active .be-badge {
  color: #1D4ED8; background: #FFFFFF; border-color: #93C5FD;
}
[data-theme="dark"] .be-item.active .be-badge {
  color: #E2E6EC; background: rgba(37, 99, 235, 0.18); border-color: #3B82F6;
}
.be-name { overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.be-empty {
  padding: 10px 12px; font-size: 12px; color: var(--ink-secondary);
}
.viewer-pane { min-width: 0; width: 100%; }
.be-detail {
  display: none; padding: 8px 14px; font-size: 12px; line-height: 1.45;
  min-height: 36px; overflow: visible; word-break: break-word;
  background: var(--bg-surface); border: 1px solid var(--border);
  border-left: 3px solid #2563EB;
  border-radius: 6px; margin-bottom: 10px; color: var(--ink-primary);
}
html[data-layout="compact"] .be-detail {
  min-height: 28px; padding: 5px 10px; line-height: 1.35; margin-bottom: 6px;
}
.be-detail.visible { display: flex; align-items: center; gap: 10px; flex-wrap: wrap; }
.card-actions { display: flex; align-items: center; gap: 6px; flex-wrap: wrap; }
.code-head {
  display: flex; align-items: center; justify-content: space-between; flex-wrap: wrap; gap: 8px;
  padding: 8px 14px; min-height: 44px;
  background: var(--bg-surface); border-bottom: 1px solid var(--border);
}
.st-wrap, .il-wrap { background: var(--bg-elevated); }
.svg-view-alt, .svg-view-nets, .svg-view-sfc, .svg-view-st, .svg-view-il { display: none; }
.card.show-alt .svg-view-native, .card.show-alt .svg-view-nets, .card.show-alt .svg-view-sfc, .card.show-alt .svg-view-st, .card.show-alt .svg-view-il { display: none; }
.card.show-alt .svg-view-alt { display: block; }
.card.show-nets .svg-view-native, .card.show-nets .svg-view-alt, .card.show-nets .svg-view-sfc, .card.show-nets .svg-view-st, .card.show-nets .svg-view-il { display: none; }
.card.show-nets .svg-view-nets { display: block; }
.card.show-sfc .svg-view-native, .card.show-sfc .svg-view-alt, .card.show-sfc .svg-view-nets, .card.show-sfc .svg-view-st, .card.show-sfc .svg-view-il { display: none; }
.card.show-sfc .svg-view-sfc { display: block; }
.card.show-st .svg-view-native, .card.show-st .svg-view-alt, .card.show-st .svg-view-nets, .card.show-st .svg-view-sfc, .card.show-st .svg-view-il { display: none; }
.card.show-st .svg-view-st { display: block; }
.card.show-il .svg-view-native, .card.show-il .svg-view-alt, .card.show-il .svg-view-nets, .card.show-il .svg-view-sfc, .card.show-il .svg-view-st { display: none; }
.card.show-il .svg-view-il { display: block; }
tbody tr:hover td { background: #F7F8FA; }
[data-theme="dark"] tbody tr:hover td { background: #333C48; }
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
.hmi-bezel-card { border: 1px solid var(--border); border-radius: 8px; background: var(--bg-surface); color: var(--ink-primary); padding: 10px; margin: 8px 0; }
.hmi-bezel-head, .hmi-meta, .hmi-controls { display:flex; align-items:center; gap:6px; flex-wrap:wrap; }
.hmi-bezel-head { justify-content:space-between; }
.hmi-family { margin-left:6px; font:700 11px var(--font-mono); color:var(--ink-secondary); }
.hmi-pill { border:1px solid var(--border); border-radius:999px; padding:2px 7px; font:11px var(--font-mono); background:var(--bg-elevated); color:var(--ink-primary); }
.hmi-device { border:1px solid var(--border); background:var(--bg-elevated); color:var(--ink-primary); border-radius:4px; padding:3px 8px; cursor:pointer; }
.hmi-device.hmi-active { background:var(--accent-active); border-color:var(--accent-active); color:#FFFFFF; }
.hmi-device:focus-visible, .hmi-screen:focus-visible { outline:2px solid var(--accent-active); outline-offset:1px; }
[data-theme="dark"] .hmi-device:focus-visible, [data-theme="dark"] .hmi-screen:focus-visible { outline-color:#60A5FA; }
.hmi-light-btn { cursor:pointer; color:var(--ink-primary); }
.hmi-light-btn:hover { border-color:var(--accent-active); background:var(--accent-active-bg); }
.hmi-light-btn:focus-visible { outline:2px solid var(--accent-active); outline-offset:1px; }
[data-theme="dark"] .hmi-light-btn:focus-visible { outline-color:#60A5FA; }
.hmi-light-btn.hmi-active { outline:2px solid var(--accent-active); background:#1D4ED8; border-color:#1D4ED8; color:#FFFFFF; }
[data-theme="dark"] .hmi-light-btn.hmi-active { outline-color:#60A5FA; border-color:#93C5FD; }
.hmi-screen { max-width:180px; border:1px solid var(--border); border-radius:4px; padding:3px 6px; background:var(--bg-elevated); color:var(--ink-primary); font:inherit; font-size:12px; }
.hmi-screen option { background:var(--bg-elevated); color:var(--ink-primary); }
.hmi-lcd-wrap { margin:10px auto; width:max-content; max-width:100%; padding:10px 14px; background:#20242a; border:3px solid #111827; border-radius:12px; box-shadow:inset 0 0 16px #0009; overflow:auto; color:#E5E7EB; }
.hmi-lcd { background:var(--hmi-tint, #DFF4CE); color:#17202A; padding:5px 8px; border:1px solid #718096; font:700 14px/1.25 var(--font-mono); letter-spacing:.08em; white-space:pre; }
.hmi-lcd-row { height:1.25em; }
.hmi-tde-lcd { display:none; }
.hmi-tde-mode .hmi-lcd[data-hmi-bm] { display:none; }
.hmi-tde-mode .hmi-tde-lcd { display:block; }
.hmi-geometry { text-align:center; font:11px var(--font-mono); color:var(--ink-secondary); }
.hmi-fallback { margin-top:8px; color:var(--ink-primary); }
.hmi-fallback summary { cursor:pointer; }
.hmi-fallback table { color:var(--ink-primary); background:var(--bg-elevated); }
"""

_JS = r"""
(function () {
  var root = document.documentElement;
  function readPref(k, fb) {
    try { return localStorage.getItem(k) || fb; } catch (e) { return fb; }
  }
  function writePref(k, v) {
    try { localStorage.setItem(k, v); } catch (e) {}
  }
  var isEmbedded = false;
  try { isEmbedded = window.self !== window.top; } catch (e) { isEmbedded = true; }
  if (isEmbedded) root.setAttribute('data-embedded', 'true');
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
  function toggleTheme() {
    var next = root.getAttribute('data-theme') === 'dark' ? 'light' : 'dark';
    root.setAttribute('data-theme', next);
    if (!isEmbedded) writePref('open_zba_theme', next);
  }
  var themeBtn = document.getElementById('theme-toggle');
  if (themeBtn) themeBtn.addEventListener('click', toggleTheme);
  var compactThemeBtn = document.getElementById('compact-theme-toggle');
  if (compactThemeBtn) compactThemeBtn.addEventListener('click', toggleTheme);
  function applyLayout(mode, persist) {
    root.setAttribute('data-layout', mode);
    if (persist && !isEmbedded) writePref('open_zba_layout', mode);
    document.querySelectorAll('[data-set-layout]').forEach(function (x) {
      x.classList.toggle('active', x.getAttribute('data-set-layout') === mode);
    });
  }
  document.querySelectorAll('[data-set-layout]').forEach(function (b) {
    b.addEventListener('click', function () {
      applyLayout(b.getAttribute('data-set-layout'), true);
    });
  });
  document.querySelectorAll('.compact-nav a[href^="#"]').forEach(function (link) {
    link.addEventListener('click', function (e) {
      var id = link.getAttribute('href').slice(1);
      var target = document.getElementById(id);
      if (!target) return;
      e.preventDefault();
      target.scrollIntoView({ behavior: 'smooth', block: 'start' });
    });
  });
  var i18n = {
    en: {
      tab_blocks: 'Blocks & Diagrams', tab_symbols: 'Symbol Table',
      tab_xref: 'Cross-Reference', tab_lint: 'Lint',
      tab_hardware: 'Hardware', tab_export: 'Export',
      nav_overview: 'Overview',
      theme: 'Toggle Theme', classic: 'Classic', compact: 'Compact',
      download_svg: 'Download SVG', save_png: 'Save PNG', copy_png: 'Copy PNG',
      copy_st: 'Copy ST', download_st: 'Download .st',
      copy_il: 'Copy IL', download_il: 'Download .il',
      sfc_inferred: 'SFC (Inferred)',
      fit: 'Fit', zoom100: '100%', lad_not_conv: 'Native FBD only \u2014 not faithfully convertible to LAD',
      fbd_nets: 'Networks',
      copied_png: 'Copied!', copied_st: 'Copied!', copy_blocked: 'Clipboard blocked',
      download_csv: 'Download hardware.csv', download_json: 'Download JSON',
      kpi_format: 'Format', kpi_version: 'Version', kpi_blocks: 'Blocks',
      kpi_connections: 'Connections', kpi_comments: 'Comments', kpi_udfs: 'UDFs',
      kpi_devices: 'Devices', kpi_diagnostics: 'Diagnostics',
      dossier_meta: 'open-zba ISA-101 Dossier',
      kpi_blocks_lbl: 'Blocks', kpi_symbols_lbl: 'Symbols', kpi_wires_lbl: 'Wires',
      kpi_errors_lbl: 'Errors', kpi_warnings_lbl: 'Warnings', kpi_info_lbl: 'Info',
      project_summary: 'Project Summary', lbl_hardware: 'Hardware',
      lbl_metadata_only: 'Metadata Only', lbl_diagrams: 'Diagrams', lbl_vm_mappings: 'VM Mappings',
      card_blocks: 'Blocks', card_messages: 'Message Texts (LCD / TDE)',
      card_vm: 'VM Mappings', card_settings: 'Settings (Redacted)',
      card_xref: 'Cross-Reference (Wires & Connections)',
      card_history: 'Drawing History',
      card_hw: 'DEVICES & MODULES', card_diagnostics: 'Diagnostics & Lint',
      card_ctrl_profile: 'CONTROLLER & I/O UTILIZATION', lbl_family: 'Family',
      lbl_ip: 'IP Address', lbl_subnet_gw: 'Subnet / Gateway',
      hw_expansion: 'Expansion Required', hw_base_unit: 'Base Unit',
      hw_cloud_on: 'Cloud Enabled', hw_cloud_off: 'Cloud Off',
      card_eth_s7: 'ETHERNET / S7 CONNECTIONS', card_topology: 'NETWORK TOPOLOGY',
      be_title: 'BLOCK EXPLORER', be_filter: 'Filter blocks...',
      be_diagrams: 'Diagrams', be_blocks: 'Blocks', be_udfs: 'UDFs',
      be_devices: 'Network Devices',
      be_empty_oa004: 'No blocks (OA004 metadata-only)',
      be_empty: 'No blocks extracted'
    },
    es: {
      tab_blocks: 'Bloques y Diagramas', tab_symbols: 'Tabla de Símbolos',
      tab_xref: 'Referencias Cruzadas', tab_lint: 'Lint',
      tab_hardware: 'Hardware', tab_export: 'Exportar',
      nav_overview: 'Resumen',
      theme: 'Cambiar Tema', classic: 'Clásico', compact: 'Compacto',
      download_svg: 'Descargar SVG', fit: 'Ajustar', zoom100: '100%',
      copy_st: 'Copiar ST', download_st: 'Descargar .st',
      copy_il: 'Copiar IL', download_il: 'Descargar .il',
      sfc_inferred: 'SFC (Inferido)',
      fbd_nets: 'Redes',
      lad_not_conv: 'Solo FBD nativo \u2014 no convertible fielmente a LAD', save_png: 'Guardar PNG', copy_png: 'Copiar PNG',
      copied_png: '¡Copiado!', copied_st: '¡Copiado!', copy_blocked: 'Portapapeles bloqueado',
      download_csv: 'Descargar hardware.csv', download_json: 'Descargar JSON',
      kpi_format: 'Formato', kpi_version: 'Versión', kpi_blocks: 'Bloques',
      kpi_connections: 'Conexiones', kpi_comments: 'Comentarios', kpi_udfs: 'UDFs',
      kpi_devices: 'Dispositivos', kpi_diagnostics: 'Diagnóstico',
      dossier_meta: 'Dossier ISA-101 open-zba',
      kpi_blocks_lbl: 'Bloques', kpi_symbols_lbl: 'Símbolos', kpi_wires_lbl: 'Conexiones',
      kpi_errors_lbl: 'Errores', kpi_warnings_lbl: 'Advertencias', kpi_info_lbl: 'Info',
      project_summary: 'Resumen del Proyecto', lbl_hardware: 'Hardware',
      lbl_metadata_only: 'Solo Metadatos', lbl_diagrams: 'Diagramas', lbl_vm_mappings: 'Mapeos VM',
      card_blocks: 'Bloques', card_messages: 'Textos de Mensaje (LCD / TDE)',
      card_vm: 'Mapeos VM', card_settings: 'Configuración (Redactada)',
      card_xref: 'Referencias Cruzadas (Cables y Conexiones)',
      card_history: 'Historial del Proyecto',
      card_hw: 'DISPOSITIVOS Y MÓDULOS', card_diagnostics: 'Diagnóstico y Lint',
      card_ctrl_profile: 'CONTROLADOR Y USO DE E/S', lbl_family: 'Familia',
      lbl_ip: 'Dirección IP', lbl_subnet_gw: 'Subred / Puerta de enlace',
      hw_expansion: 'Requiere Expansión', hw_base_unit: 'Unidad Base',
      hw_cloud_on: 'Nube Activa', hw_cloud_off: 'Nube Inactiva',
      card_eth_s7: 'CONEXIONES ETHERNET / S7', card_topology: 'TOPOLOGÍA DE RED',
      be_title: 'EXPLORADOR DE BLOQUES', be_filter: 'Filtrar bloques...',
      be_diagrams: 'Diagramas', be_blocks: 'Bloques', be_udfs: 'UDFs',
      be_devices: 'Dispositivos de Red',
      be_empty_oa004: 'Sin bloques (solo metadatos OA004)',
      be_empty: 'Sin bloques extraídos'
    }
  };
  function applyLang(lang, persist) {
    root.setAttribute('lang', lang);
    if (persist && !isEmbedded) writePref('open_zba_lang', lang);
    document.querySelectorAll('[data-set-lang]').forEach(function (x) {
      x.classList.toggle('active', x.getAttribute('data-set-lang') === lang);
    });
    var dict = i18n[lang] || i18n.en;
    document.querySelectorAll('[data-i18n]').forEach(function (el) {
      var key = el.getAttribute('data-i18n');
      if (dict[key]) el.textContent = dict[key];
    });
    document.querySelectorAll('[data-en][data-es]').forEach(function (el) {
      var val = el.getAttribute(lang === 'es' ? 'data-es' : 'data-en');
      if (val !== null) el.textContent = val;
    });
    document.querySelectorAll('[data-i18n-title]').forEach(function (el) {
      var key = el.getAttribute('data-i18n-title');
      if (dict[key]) el.setAttribute('title', dict[key]);
    });
    document.querySelectorAll('[data-i18n-placeholder]').forEach(function (el) {
      var key = el.getAttribute('data-i18n-placeholder');
      if (dict[key]) el.setAttribute('placeholder', dict[key]);
    });
  }
  document.querySelectorAll('[data-set-lang]').forEach(function (b) {
    b.addEventListener('click', function () {
      applyLang(b.getAttribute('data-set-lang'), true);
    });
  });
  if (!isEmbedded) {
    var sTheme = readPref('open_zba_theme', 'light') === 'dark' ? 'dark' : 'light';
    var sLayout = readPref('open_zba_layout', 'classic') === 'compact' ? 'compact' : 'classic';
    var sLang = readPref('open_zba_lang', 'en') === 'es' ? 'es' : 'en';
    root.setAttribute('data-theme', sTheme);
    applyLayout(sLayout, false);
    applyLang(sLang, false);
  }
  var beFilter = document.getElementById('be-filter');
  if (beFilter) {
    beFilter.addEventListener('input', function () {
      var q = beFilter.value.trim().toLowerCase();
      document.querySelectorAll('.be-item').forEach(function (item) {
        var text = (item.getAttribute('data-search') || item.textContent || '').toLowerCase();
        item.style.display = (!q || text.indexOf(q) !== -1) ? 'flex' : 'none';
      });
    });
  }
  var beDetail = document.getElementById('be-detail');
  document.querySelectorAll('.be-item').forEach(function (item) {
    item.addEventListener('click', function () {
      document.querySelectorAll('.be-item').forEach(function (x) { x.classList.remove('active'); });
      item.classList.add('active');
      var targetId = item.getAttribute('data-target-card');
      if (targetId) {
        var card = document.getElementById(targetId);
        if (card) card.scrollIntoView({ behavior: 'smooth', block: 'start' });
      }
      var info = item.getAttribute('data-detail');
      if (beDetail && info) {
        beDetail.textContent = info;
        beDetail.classList.add('visible');
      } else if (beDetail) {
        beDetail.classList.remove('visible');
      }
    });
  });
  // Click-to-jump from embedded UDF block nodes to their extracted sub-diagram
  document.querySelectorAll('[data-jump-diagram]').forEach(function (el) {
    el.addEventListener('click', function () {
      var name = el.getAttribute('data-jump-diagram');
      if (!name) return;
      var targetCard = null;
      document.querySelectorAll('.card[data-diagram-name]').forEach(function (c) {
        if (c.getAttribute('data-diagram-name') === name) targetCard = c;
      });
      if (targetCard) {
        targetCard.scrollIntoView({ behavior: 'smooth', block: 'start' });
        var tid = targetCard.id;
        document.querySelectorAll('.be-item').forEach(function (x) {
          x.classList.toggle('active', x.getAttribute('data-target-card') === tid);
        });
      }
    });
  });
  // FBD <-> Networks <-> LAD <-> ST view toggle per diagram card
  document.querySelectorAll('[data-toggle-view]').forEach(function (btn) {
    btn.addEventListener('click', function () {
      var mode = btn.getAttribute('data-toggle-view');
      var card = btn.closest('.card');
      if (!card) return;
      card.classList.toggle('show-alt', mode === 'alt');
      card.classList.toggle('show-nets', mode === 'nets');
      card.classList.toggle('show-sfc', mode === 'sfc');
      card.classList.toggle('show-st', mode === 'st');
      card.classList.toggle('show-il', mode === 'il');
      card.querySelectorAll('[data-toggle-view]').forEach(function (x) {
        x.classList.toggle('active', x.getAttribute('data-toggle-view') === mode);
      });
    });
  });
  // Fit | 100% zoom toggle per diagram card (default Fit)
  document.querySelectorAll('[data-zoom]').forEach(function (btn) {
    btn.addEventListener('click', function () {
      var card = btn.closest('.card');
      if (!card) return;
      var z = btn.getAttribute('data-zoom');
      card.classList.toggle('zoom-100', z === '100');
      card.querySelectorAll('[data-zoom]').forEach(function (x) {
        x.classList.toggle('active', x.getAttribute('data-zoom') === z);
      });
    });
  });
  // Pure client-side SVG -> 2x HiDPI PNG rasterizer (Save PNG & Copy PNG)
  function svgToPngBlob(card, cb) {
    var activeWrap = card.classList.contains('show-nets')
      ? card.querySelector('.svg-view-nets')
      : card.classList.contains('show-alt')
        ? card.querySelector('.svg-view-alt')
        : card.classList.contains('show-sfc')
          ? card.querySelector('.svg-view-sfc')
          : card.querySelector('.svg-view-native');
    var svg = activeWrap ? activeWrap.querySelector('svg') : card.querySelector('svg');
    if (!svg) return;
    var vb = (svg.getAttribute('viewBox') || '').split(/\s+/).map(Number);
    var w = (vb.length === 4 && vb[2] > 0) ? vb[2] : (svg.getBoundingClientRect().width || 800);
    var h = (vb.length === 4 && vb[3] > 0) ? vb[3] : (svg.getBoundingClientRect().height || 400);
    var isDark = root.getAttribute('data-theme') === 'dark';
    var cs = getComputedStyle(root);
    var clone = svg.cloneNode(true);
    var raw = new XMLSerializer().serializeToString(clone);
    var tokens = ['--svg-bg','--svg-box','--svg-box-hdr','--svg-box-stroke','--svg-rail','--svg-wire','--svg-sym','--svg-var-lbl','--svg-pin-lbl'];
    tokens.forEach(function (t) {
      var val = cs.getPropertyValue(t).trim();
      if (val) raw = raw.split('var(' + t + ',').join(val + '/*');
    });
    var bgFill = isDark ? '#2D3540' : '#FFFFFF';
    var img = new Image();
    var svgBlob = new Blob([new XMLSerializer().serializeToString(svg)], { type: 'image/svg+xml;charset=utf-8' });
    var url = URL.createObjectURL(svgBlob);
    img.onload = function () {
      var scale = 2;
      var canvas = document.createElement('canvas');
      canvas.width = Math.ceil(w * scale);
      canvas.height = Math.ceil(h * scale);
      var ctx = canvas.getContext('2d');
      ctx.fillStyle = bgFill;
      ctx.fillRect(0, 0, canvas.width, canvas.height);
      ctx.scale(scale, scale);
      ctx.drawImage(img, 0, 0, w, h);
      URL.revokeObjectURL(url);
      canvas.toBlob(function (blob) { if (blob) cb(blob); }, 'image/png');
    };
    img.onerror = function () { URL.revokeObjectURL(url); };
    img.src = url;
  }
  document.querySelectorAll('[data-save-png]').forEach(function (btn) {
    btn.addEventListener('click', function () {
      var card = btn.closest('.card');
      var pngName = btn.getAttribute('data-save-png') || 'diagram.png';
      if (!card) return;
      svgToPngBlob(card, function (blob) {
        var a = document.createElement('a');
        var u = URL.createObjectURL(blob);
        a.href = u; a.download = pngName;
        document.body.appendChild(a); a.click(); a.remove();
        setTimeout(function () { URL.revokeObjectURL(u); }, 1000);
      });
    });
  });
  document.querySelectorAll('[data-copy-png]').forEach(function (btn) {
    btn.addEventListener('click', function () {
      var card = btn.closest('.card');
      if (!card) return;
      var lang = root.getAttribute('lang') || 'en';
      var dict = i18n[lang] || i18n.en;
      var orig = btn.textContent;
      svgToPngBlob(card, function (blob) {
        if (navigator.clipboard && window.ClipboardItem) {
          navigator.clipboard.write([new ClipboardItem({ 'image/png': blob })]).then(function () {
            btn.textContent = dict.copied_png;
            setTimeout(function () { btn.textContent = orig; }, 1400);
          }).catch(function () {
            btn.textContent = dict.copy_blocked;
            setTimeout(function () { btn.textContent = orig; }, 1600);
          });
        } else {
          btn.textContent = dict.copy_blocked;
          setTimeout(function () { btn.textContent = orig; }, 1600);
        }
      });
    });
  });
  document.querySelectorAll('[data-copy-st]').forEach(function (btn) {
    btn.addEventListener('click', function () {
      var targetId = btn.getAttribute('data-copy-st');
      var target = targetId ? document.getElementById(targetId) : null;
      if (!target) return;
      var text = target.textContent || '';
      var lang = root.getAttribute('lang') || 'en';
      var dict = i18n[lang] || i18n.en;
      var orig = btn.textContent;
      function finish(ok) {
        btn.textContent = ok ? dict.copied_st : dict.copy_blocked;
        setTimeout(function () { btn.textContent = orig; }, 1400);
      }
      if (navigator.clipboard && navigator.clipboard.writeText) {
        navigator.clipboard.writeText(text).then(function () { finish(true); }).catch(function () { finish(false); });
      } else {
        finish(false);
      }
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

    # Build Diagram cards with optional FBD|Networks|LAD|ST toggle + Save PNG + Copy PNG + Download SVG
    svg_cards: list[str] = []
    for pos, view in enumerate(views):
        idx = pos + 1
        fname = view["fname"] or f"view_{idx}.svg"
        svg_xml = view["svg"] or ""
        alt_kind = view["alt_kind"]
        alt_svg = view["alt_svg"]
        alt_nets_svg = view.get("alt_nets_svg")
        sfc_svg = view.get("sfc_svg")
        vkind = view["kind"] or "FBD"
        vtitle = view["title"] or fname
        svg_b64 = base64.b64encode(svg_xml.encode("utf-8")).decode("ascii")
        png_name = fname[:-4] + ".png" if fname.lower().endswith(".svg") else f"{fname}.png"
        card_id = f"diag-card-{idx}"
        diagram = diagram_for_view.get(pos)
        st_text = lower_diagram_to_st(diagram) if diagram is not None else None
        il_text = render_diagram_il(diagram) if diagram is not None else None
        st_btn = (
            '<button type="button" data-toggle-view="st">ST</button>'
            if st_text is not None
            else ""
        )
        il_btn = (
            '<button type="button" data-toggle-view="il">IL</button>'
            if il_text is not None
            else ""
        )
        toggle_html = ""
        alt_wrap_html = ""
        nets_wrap_html = ""
        st_wrap_html = ""
        il_wrap_html = ""
        nets_btn = (
            '<button type="button" data-toggle-view="nets" data-i18n="fbd_nets">Networks</button>'
            if alt_nets_svg
            else ""
        )
        sfc_btn = (
            '<button type="button" data-toggle-view="sfc" data-i18n="sfc_inferred">SFC (Inferred)</button>'
            if sfc_svg
            else ""
        )
        sfc_wrap_html = f'<div class="svg-wrap svg-view-sfc">{sfc_svg}</div>' if sfc_svg else ""
        if view.get("alt_hint") == "lad_not_convertible":
            toggle_html = (
                '<div class="seg">'
                f'<button type="button" class="active" data-toggle-view="native">{_esc(vkind)}</button>'
                f'{nets_btn}'
                f'{sfc_btn}'
                '<button type="button" disabled data-toggle-view="alt" data-lad-disabled="1" '
                'title="Native FBD only \u2014 not faithfully convertible to LAD" '
                'data-i18n-title="lad_not_conv">LAD</button>'
                f'{st_btn}'
                f'{il_btn}'
                '</div>'
            )
        if alt_kind and alt_svg:
            toggle_html = (
                '<div class="seg">'
                f'<button type="button" class="active" data-toggle-view="native">{_esc(vkind)}</button>'
                f'{nets_btn}'
                f'{sfc_btn}'
                f'<button type="button" data-toggle-view="alt">{_esc(alt_kind)}</button>'
                f'{st_btn}'
                f'{il_btn}'
                '</div>'
            )
            alt_wrap_html = f'<div class="svg-wrap svg-view-alt">{alt_svg}</div>'
        if (st_btn or il_btn or sfc_btn) and not toggle_html:
            toggle_html = (
                '<div class="seg">'
                f'<button type="button" class="active" data-toggle-view="native">{_esc(vkind)}</button>'
                f'{sfc_btn}'
                f'{st_btn}'
                f'{il_btn}'
                '</div>'
            )
        if alt_nets_svg:
            nets_wrap_html = f'<div class="svg-wrap svg-view-nets">{alt_nets_svg}</div>'
        if st_text is not None:
            st_name = fname[:-4] + ".st" if fname.lower().endswith(".svg") else f"{fname}.st"
            st_id = f"st-code-{idx}"
            st_b64 = base64.b64encode(st_text.encode("utf-8")).decode("ascii")
            st_wrap_html = (
                '<div class="st-wrap svg-view-st">'
                '<div class="code-head">'
                f'<span class="mono">{_esc(st_name)}</span>'
                '<div class="card-actions">'
                f'<button type="button" class="btn" data-copy-st="{st_id}" '
                'data-i18n="copy_st">Copy ST</button>'
                f'<a class="btn btn-primary" download="{_esc(st_name)}" data-i18n="download_st" '
                f'href="data:text/plain;base64,{st_b64}">Download .st</a>'
                '</div></div>'
                f'<pre class="code-well"><code id="{st_id}">{_esc(st_text)}</code></pre>'
                '</div>'
            )
        if il_text is not None:
            il_name = fname[:-4] + ".il" if fname.lower().endswith(".svg") else f"{fname}.il"
            il_id = f"il-code-{idx}"
            il_b64 = base64.b64encode(il_text.encode("utf-8")).decode("ascii")
            il_wrap_html = (
                '<div class="il-wrap svg-view-il">'
                '<div class="code-head">'
                f'<span class="mono">{_esc(il_name)}</span>'
                '<div class="card-actions">'
                f'<button type="button" class="btn" data-copy-st="{il_id}" '
                'data-i18n="copy_il">Copy IL</button>'
                f'<a class="btn btn-primary" download="{_esc(il_name)}" data-i18n="download_il" '
                f'href="data:text/plain;base64,{il_b64}">Download .il</a>'
                '</div></div>'
                f'<pre class="code-well"><code id="{il_id}">{_esc(il_text)}</code></pre>'
                '</div>'
            )
        svg_cards.append(
            f'<div class="card" id="{card_id}" data-diagram-name="{_esc(vtitle)}">'
            f'<div class="card-head"><span class="mono">{_esc(vtitle)}</span>'
            '<div class="card-actions">'
            f'{toggle_html}'
            '<div class="seg"><button type="button" class="active" data-zoom="fit" data-i18n="fit">Fit</button>'
            '<button type="button" data-zoom="100" data-i18n="zoom100">100%</button></div>'
            f'<button type="button" class="btn" data-copy-png="1" data-i18n="copy_png">Copy PNG</button>'
            f'<button type="button" class="btn" data-save-png="{_esc(png_name)}" data-i18n="save_png">Save PNG</button>'
            f'<a class="btn" download="{_esc(fname)}" data-i18n="download_svg" '
            f'href="data:image/svg+xml;base64,{svg_b64}">Download SVG</a>'
            '</div></div>'
            f'<div class="svg-wrap svg-view-native">{svg_xml}</div>'
            f'{nets_wrap_html}'
            f'{alt_wrap_html}'
            f'{sfc_wrap_html}'
            f'{st_wrap_html}'
            f'{il_wrap_html}</div>'
        )

    # Build Block Explorer sidebar items (Section 2 canonical layout)
    be_items: list[str] = []
    if views:
        be_items.append('<div class="be-group-lbl" data-i18n="be_diagrams">Diagrams</div>')
        for idx, view in enumerate(views, start=1):
            fname = view["fname"] or f"view_{idx}.svg"
            vtitle = view["title"] or fname
            badge_lbl = view["kind"] or "FBD"
            active_cls = " active" if idx == 1 else ""
            search_key = f"{badge_lbl} {vtitle} {fname}".lower()
            be_items.append(
                f'<button type="button" class="be-item{active_cls}" '
                f'data-target-card="diag-card-{idx}" data-search="{_esc(search_key)}">'
                f'<span class="be-name">{_esc(vtitle)}</span>'
                f'<span class="be-badge">{_esc(badge_lbl)}</span></button>'
            )
    block_be: list[str] = []
    for diag in dossier.diagrams:
        for blk in diag.blocks:
            bname = blk.name or blk.id
            params_str = ""
            if blk.params:
                pairs = [
                    f"{k}={v}"
                    for k, v in blk.params.items()
                    if isinstance(v, (str, int, float, bool)) and "JSerObject(" not in str(v)
                ]
                if pairs:
                    params_str = f" [{', '.join(pairs)}]"
            detail = (
                f"{blk.opcode or 'BLK'} {blk.id} — {bname}"
                + params_str
                + (f" ({blk.comment})" if blk.comment else "")
            )
            search_key = f"{blk.opcode} {blk.id} {bname} {blk.comment}".lower()
            block_be.append(
                f'<button type="button" class="be-item" data-search="{_esc(search_key)}" '
                f'data-detail="{_esc(detail)}">'
                f'<span class="be-name">{_esc(bname)}</span>'
                f'<span class="be-badge">{_esc(blk.opcode or "BLK")}</span></button>'
            )
    if block_be:
        be_items.append('<div class="be-group-lbl" data-i18n="be_blocks">Blocks</div>')
        be_items.extend(block_be)
    if dossier.udfs:
        be_items.append('<div class="be-group-lbl" data-i18n="be_udfs">UDFs</div>')
        for u in dossier.udfs:
            uname = u.identifier or u.guid_value
            detail = f"UDF {uname} (v{u.version or '-'}, IN:{u.in_counter or 0}, OUT:{u.out_counter or 0})"
            be_items.append(
                f'<button type="button" class="be-item" data-search="{_esc(uname.lower())}" '
                f'data-detail="{_esc(detail)}">'
                f'<span class="be-name">{_esc(uname)}</span>'
                '<span class="be-badge">UDF</span></button>'
            )
    if dossier.network_devices:
        be_items.append('<div class="be-group-lbl" data-i18n="be_devices">Network Devices</div>')
        for dev in dossier.network_devices:
            dname = dev.name or dev.id
            detail = f"{dname} · {dev.type or 'LOGO'} · IP {dev.ip or '-'}"
            be_items.append(
                f'<button type="button" class="be-item" data-search="{_esc((dname + " " + dev.ip).lower())}" '
                f'data-detail="{_esc(detail)}">'
                f'<span class="be-name">{_esc(dname)}</span>'
                '<span class="be-badge">NET</span></button>'
            )
    if not block_be and not dossier.udfs and not dossier.network_devices:
        if dossier.metadata_only and any(d.code == "OA004" for d in dossier.diagnostics):
            be_items.append('<div class="be-empty" data-i18n="be_empty_oa004">No blocks (OA004 metadata-only)</div>')
        else:
            be_items.append('<div class="be-empty" data-i18n="be_empty">No blocks extracted</div>')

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

    # Build compact stacked diagram cards (1:1 parity with open-awl .compact-block-card)
    compact_diag_cards: list[str] = []
    for idx, view in enumerate(views, start=1):
        vtitle = view["title"] or view["fname"] or f"view_{idx}"
        vkind = view["kind"] or "FBD"
        svg_xml = view["svg"] or ""
        compact_diag_cards.append(
            f'<article class="compact-block-card">'
            f'<div class="compact-block-head"><span class="mono">{_esc(vtitle)}</span>'
            f'<span class="badge">{_esc(vkind)}</span></div>'
            f'<div class="svg-wrap">{svg_xml}</div></article>'
        )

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
