"""Layout and component CSS for the generated dossier."""

from __future__ import annotations

_CSS_COMPONENTS = """  font-variant-numeric: tabular-nums;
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
