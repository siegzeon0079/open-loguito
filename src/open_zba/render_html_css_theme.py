"""Theme CSS for the generated dossier."""

from __future__ import annotations

_CSS_THEME = """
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
"""
