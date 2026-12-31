# Changelog

All notable changes to `open-loguito` (`open-zba`) are documented in this file.

The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/) and [Semantic Versioning](https://semver.org/).

## [Unreleased]

## [0.10.1] - 2026-12-30

### Added
- Added translated Early Development (0.x) and AS-IS / no-warranty notices to both READMEs.

### Changed
- Prepared the 0.10.1 release by updating project/package version metadata, README version indicators, and the generated Pyodide demo bundle.
- Added CI coverage for Python 3.11–3.13 and Node tests; updated agent guidance for the v0.10.0 simulator and bundle rules; replaced the stale simulator migration plan with a sibling rollout checklist.
- Synced bilingual README content and v0.10.0 changelog entries.

## [0.10.0] - 2026-12-29

### Documentation
- **Doc & Screenshot Parity (`L9.9`):** Added `1280×800` ISA-101 Web UI demo screenshots (`docs/assets/isa101_web_ui.png`, `isa101_lcd_preview.png`, `isa101_hardware_dark.png`) and synced bilingual README embeds and `docs/architecture.md` links.

### Security
- **Security, Redaction & Bundle Hardening (`L10.5`):** Hardened XML parsing against UTF-16/UTF-32 DTD/entity payloads with expat declaration handlers; expanded case-insensitive token redaction (`password`, `psw`, `passwd`, `secret`, `token`, `accessKey`) recursively across settings, nested mappings/lists, and `.lma` root metadata; filtered lone surrogates/XML 1.0 non-characters in JavaSer, message text, and SVG/SFC/HTML escapers; neutralized CSV formula injection in hardware/network exports; enforced a shared cumulative decompressed ZIP budget across `wrapper_zip` reads and nested recursion; ignored disabled `0.0s` Stairs warning timers, marked nested sub-timers seen, and guarded empty `MSG` badges plus unbroken-token hard splits; added sandboxed viewer iframe, dossier CSP, Pyodide CORS `crossOrigin`, and full LCD/screen/light-button restore on simulator teardown; rebuilt demo assets and locked `web/demos/open_zba.zip` parity to `src/open_zba/*.py`.

### Changed
- **Automated Simulator E2E & Sample Runner (`L10.9`):** Extended `scripts/visual_verify.py` with headless Chromium checks for single-diagram diagram-picker hiding, `pump_control_fbd` `.hmi-screen` teardown restoration, live Compact/Classic + Dark/Light + ES/EN toggles while `motor_starter_kop` stays running with latched `Q1`, and sandboxed export sanity for HTML/CSV downloads plus `html`/`json`/`csv`/`st` options; added Node behavioral E2E tests for `STAIR`/`OFF_DELAY_PREWARN` lifecycle, scoped EN/DE multi-diagram `SINK` and LCD arrows, and analog `AMATH`→MSG/bargraph/backlight sweeps; added an opt-in `--sim` mode to `scripts/test_samples.py` that pipes each parsed non-UDF diagram through `SimAdapterLogo.loadLogoProgram()` and five 50 ms scans reporting JS exceptions, NaN analog outputs, and unsupported/entry counts.
- **GitHub Pages Workflow Hardening (`L10.7c`):** Split `.github/workflows/pages.yml` into separate `build` and `deploy` jobs with `cancel-in-progress: false` to prevent duplicate `github-pages` artifacts on re-runs.
- **Active-Diagram Simulation, `SINK` Opcode & LCD Arrows (`L10.8`):** Scoped multi-diagram simulation in `web/app.js` to the selected non-UDF diagram with a compact toolbar selector, Block Explorer `[data-jump-diagram]`/card selection sync, per-diagram SVG id binding, and active-card-only highlight scoping; added vendor-agnostic `SINK` to `web/sim_core.js` (terminates wires, never writes I/O even when named `Q1`, never unsupported/entry) and mapped LOGO! open connectors `X` to it; decoded LOGO! LCD arrow control bytes `\u0080`–`\u0083` to `↑`/`↓`/`←`/`→` in RTF/plain message lines.
- **LOGO! Adapter Fidelity (`L10.7`):** Hardened `web/sim_adapter_logo.js` so parameter block references canonicalize per-diagram against each diagram's own id map and only for reference-capable keys (`on`, `off`, `v1`–`v4`, `sp`, `kc`), never rewriting message text or comments; extended `.lma` / `.lsc` numeric pin mapping beyond `CTUD`/`CTU` to `TOF`, `TONR`, `WIPE`, `OFF_DELAY_PREWARN`, `RS`, `SR`, `PULSE`, and `AMUX` connector tables; registered UDF `IN` / `OUT` digital ranges for standalone `.lma` UDF simulation while skipping embedded `kind === "udf"` definition sub-diagrams in multi-diagram `.lsc` projects; mapped open connectors (`X`) and unnamed `CKEY`/`TD_KEY`/`KEY` blocks to unsupported manual-overridable sinks so they can never overwrite physical `Q` outputs; and improved RTF/LCD interpolation fidelity with escape-preserving `rtfToLines` (literal `\\`, `\{`, `\}`, blank lines, and alignment spaces), seconds-formatted `[Bxxx.Ta]` / `[Bxxx.ET]` values, bare counter `[Bxxx]` counts, and compact `[BAR:Bxxx]` bargraphs that keep the literal token when the block is absent.
- **Deterministic PLC Core & Cross-Vendor IR Contract (`L10.6`):** Hardened `web/sim_core.js` with last-write-wins coil assignments, retentive `SET_COIL` / `RESET_COIL`, implicit parameter/ladder dependency edges and memory-boundary cycle breaking, structured `sourcePin` outputs (`ET`, `TT`, `CV`, `QD`), an IR-declared symbolic/0-based/dot/colon tag registry, IEC dual-clock `CTUD` alongside vendor single-clock `DIR`, pulse-generator restart/analytic modulo timing, clamped timer elapsed values, `AMATH` wired-slot/scientific-notation/configurable divide-zero handling, four-slot `AMUX`, retentive `MOVE`, and cached `postScanHook` execution; extended `web/sim_panel.js` with configurable scan intervals, per-analog slider metadata, safe element references, and immediate manual-override cleanup.
- **Modular 3-Layer Simulator Split (`L10.1c`):** Split the browser simulator into vendor-agnostic `web/sim_core.js` (`PlcSimEngine` + canonical `SimProgramIR` / `loadIR`), LOGO!-specific `web/sim_adapter_logo.js` (`adaptLogoProgram` / `loadLogoProgram` + LCD Message Text/backlight `postScanHook`), and reusable `web/sim_panel.js` (`SimPanel` / `createSimPanel` callbacks) loaded in order by `web/index.html`; updated `scripts/smoke_test.py` and Node tests with raw `loadIR` and source-purity checks while preserving all existing UI and simulation behavior.
- **STAIR Off-Delay/Pre-Warning Timer (`L10.4`):** Added generic retriggerable `OFF_DELAY_PREWARN` support (`time`, optional `warn_at` / `warn_time`) in vendor-agnostic `web/sim_core.js`; mapped LOGO! `STAIR` to it in `web/sim_adapter_logo.js` so it is simulated (including pre-warning blink, expiry, retrigger, and LCD message switching) instead of appearing as an unsupported manual override; decoded real `StairsSwitchParameter` warning timer fields (`fTimerToWarning`, `fWarningTimer`) in `parser_lsc.py` without emitting duplicate orphan timer metadata.

### Added
- **Interactive Client-Side Simulator (`L10.1`):** Added zero-dependency `web/sim_core.js` (`LogoSimulator`) and wired an opt-in bilingual ISA-101.01 Simulate bar into the Web UI (`web/index.html`, `web/styles.css`, `web/app.js`) with `Run`/`Pause`/`Step`/`Reset`, auto-generated `I*`/`C*`/`F*` toggles, `AI*` sliders, `Q*`/`AQ*` indicators, Manual Overrides for unsupported blocks, live FBD/LAD SVG power-flow highlighting, and live LCD Message Text + `M25`/`M28`/`M29` backlight synchronization, verified with `node --test`, `pytest`, `smoke_test.py`, and headless Chromium.
- **Modular Simulator Architecture Doc (`docs/SIM_ARCHITECTURE.md`):** Documented the 3-layer split (`web/sim_core.js` canonical `SimProgramIR` + `PlcSimEngine`, thin per-inspector `web/sim_adapter_<vendor>.js`, and reusable `web/sim_panel.js` UI controller) and the `L10.1c` refactor plan for sibling reuse.
- **Clean-Room Technical Guides (`L9.3`):** Added source-verified `docs/LOGO_FORMAT.md` (containers, `0x77 0x71` → `OA004` cutoff, `limits.py` bounds, stackless JavaSer v5 reader, redaction, `.lma`/`.lnp`/`.mnp`, hardware/VM/LCD/`OA010`) and `docs/LOGO_PROGRAMMING_GUIDE.md` (block opcodes, parameter decoding, and `FBD`/`LAD`/`ST`/`IL`/`SFC` view mappings).
- **Demo SFC Exercise (`L9.3`):** Added chained `B006` (`TON`, `RampDelay`) to `pump_control_fbd` in `scripts/build_demos.py` (keeping the 5-demo shell count) so `scripts/visual_verify.py` actively runs its `.sfc-svg` `getBBox()` overflow and single-language title checks in both EN and ES.

### Fixed
- **Multi-Diagram `sourceId` Edge Collision (`L10.7b`):** Split `exactIdMap` and `sourceIdMap` in `PlcSimEngine.loadIR()` (`web/sim_core.js`) so duplicate `sourceId` values across multi-diagram projects cannot hijack edges.
- **MSG SVG Badge Wrapping (`L10.4`):** Flattened multi-line message badge text (preserving `[BAR:...]` tokens) and bounded wrapped sub-label lines to the block width in `render_svg.py`, preventing overflow past the block border or onto inverted input bubbles.
- **Theme-Aware HMI Card & LCD Framing (`L10.3`):** Made outer `.hmi-bezel-card` theme-aware across Light and Dark modes while keeping the inner `.hmi-lcd-wrap` physical LCD bezel dark, harmonized Simulate mini-LCD framing, and added automated contrast checks.
- **Motor Starter KOP Demo Wiring (`L10.2`):** Rebuilt `motor_starter_kop` in `scripts/build_demos.py` (and regenerated its demo assets) with 10 real KOP blocks (`POWER_RAIL`, `CONTACT`, `NC_CONTACT`, `COIL`) and 10 wires across 3 rungs (seal-in motor starter, run lamp, fault lamp), enabling valid LAD reconstruction, connected derived FBD, clean IEC 61131-3 ST, and live Simulate seal-in latching.
- **Light Mode LCD Pill Contrast (`L10.2`):** Fixed `.hmi-bezel-card` backlight pill contrast in `src/open_zba/render_html.py` (`#eef2f7` text, `#7c8ba1` border).

## [0.9.1] - 2026-12-28

### Fixed
- **Legacy Network I/O `KeyError: 'NAI'` (`L9.7`):** Handled `NI`/`NQ`/`NAI`/`NAQ` defensively on `0BA7`/`0BA6`/`0BA4` series in `compute_io_summary()` (`src/open_zba/parser_lsc.py`) with synthetic regression coverage.
- **Parallel Local Sample Runner (`scripts/test_samples.py`):** Added pure-stdlib `ProcessPoolExecutor` sample-archive runner with `-j`/`--workers` (`--workers 1` sequential mode) and `ProjectDossier.summary_counts()` alignment.

## [0.9.0] - 2026-12-28

### Added
- **Clean-Room Guides & Visual Parity (`L9.6`):** Consolidated `L9.3` technical guides and `L9.4`–`L9.5` visual verification updates.

## [0.8.3] - 2026-12-28

### Fixed
- **SFC SVG Bilingual Switching (`render_sfc.py`, `render_html.py`):** Added `lang: str = "en"` parameter to `extract_sfc_model()` and `render_diagram_sfc_svg()`, replacing hardcoded bilingual strings (`SFC (Inferred) / SFC (Inferido)`) with single-language EN/ES text backed by `data-en` / `data-es` attributes wired into the live `applyLang()` toggle.
- **SFC Step Box Dynamic Width (`render_sfc.py`):** Computed even dynamic `step_w = max(168, max_chars * 9 + 36)` across EN/ES initial-step labels and all step labels so `S0 · Initial step` / `S0 · Paso inicial` and long step labels fit cleanly inside the inner double border with `>= 14px` horizontal padding; updated `center_x`, `action_x`, connector stub, and SVG `viewBox` width dynamically so no step, action, or transition box clips or collides.

## [0.8.2] - 2026-12-27

### Added
- **Embedded UDF Sub-Diagram Extraction (`parser_lsc.py`):** Automatically extracts unique embedded UDF definitions (`DE.siemens.ad.udf.UDFBlock`: `fInDeputies`, `fOutDeputies`, `children`, internal wires, and decoded parameters) as first-class `udf` sub-diagrams in `dossier.diagrams`, deduplicated by `(name, topology_signature)`. Never emits `password`, `encryptedPassword`, or `udfFilePath`, and gracefully keeps black-box UDF nodes intact when internal payloads are absent.
- **Click-to-Jump UDF Drill-Down (`render_svg.py`, `render_html.py`):** Renders extracted embedded UDF sub-diagrams with the full viewer switcher (`FBD` / `LAD` / `ST` / `IL` + conditional `SFC (Inferred)`) and adds clickable `data-jump-diagram` attributes, pointer cursors, and subtle `↗` indicators on parent `UDF` blocks to jump directly to the sub-diagram and sync Block Explorer selection.

## [0.8.1] - 2026-12-27

### Added
- **0BA8 VM & Modbus TCP Reference (`render_hardware.py`):** Collapsible bilingual EN/ES card in the Hardware tab documenting the fixed `0BA8` VM address map (`V0–V850`, `984` diagnostics, `985–990` RTC, `I`/`AI`/`Q`/`AQ`/`M`/`AM`/`NI`/`NAI`/`NQ`/`NAQ`), Modbus TCP ports (`502–510`, dynamic `510`), and S7 TSAP ranges (`20.00–27.00` physical, `00.01–18.FF` dynamic, `02.00` SIMATIC HMI).
- **V9.1 Network View Link Colors (`render_hardware.py`):** ISA-101 muted link color coding and compact legend in the Hardware SVG Network Topology diagram (green = PC ↔ device, blue = LOGO!/S7/HMI/CIM, amber = Modbus TCP, gray = read-only NI/NQ).
- **On-Board AI/DI Pin-Overlap Lint (`lint.py`):** New `OA010` warning advisory when a diagram uses both `AI1`/`AI2` and `I7`/`I8`, or both `AI3`/`AI4` and `I1`/`I2` (shared terminals on `12/24RCE` and `24CE` base modules), wired into the HTML Lint tab.

### Fixed
- **SFC ISA-101 Theme & GRAFCET Geometry (`render_sfc.py`):** Switched SFC SVGs to the exact `--svg-bg`, `--svg-box`, `--svg-box-hdr`, `--svg-box-stroke`, `--svg-wire`, `--svg-var-lbl`, and `--svg-pin-lbl` tokens for native dark/light theme support; formatted real target IDs/names inside GRAFCET action boxes with horizontal step→action stubs and vertical qualifier dividers; routed the `loop / complete` return line cleanly above `S0` into its top center.

## [0.8.0] - 2026-12-27
### Added
- **IEC 61131-3 Instruction List (`IL`) Visualizer & Export (`L7.3`):** Added `src/open_zba/render_il.py` (`render_diagram_il()`, `export_project_il()`) supporting FBD, native KOP/LAD, and `.lma` UDF diagrams with standard mnemonics (`LD`, `LDN`, `AND`, `ANDN`, `OR`, `ORN`, `XOR`, `XORN`, `ST`, `S`, `R`, `CAL`, `(* ... *)`), topological ordering, parameter comments, and zero `JSerObject`/`DE.siemens.ad.` leaks.
- **Viewer Switcher, Copy Button & `.il` Export:** Added `IL` toggle (`data-toggle-view="il"`) alongside FBD/LAD/ST/SFC, Copy IL / Copy ST clipboard button feedback, `.il` download card in the Export tab, and `--il-out` on `open-zba report`.
- **Inferred SFC Badge Clarification:** Updated SFC toggle and SVG header to clearly badge `SFC (Inferred)` / `SFC (Inferido)`.
- **Smoke Test Hardening:** Updated `scripts/smoke_test.py` with explicit `--local` / `--live` modes and dynamic `open_zba.__version__` verification.

## [0.7.4] - 2026-12-27
### Added
- **Legacy MessageLine 4x12 Decoding & Dynamic LCD Backlights (`L7.2.3`):** Added legacy message extraction, per-screen backlight tracing, and clickable LCD tint previews.

## [0.7.3] - 2026-12-27
### Added
- **Real Message Dynamic References & FBD De-Overlap (`L7.2.2`):** Added control-code reference resolution and actual-size FBD SVG de-overlap padding.

## [0.7.2] - 2026-12-27
### Added
- **UDFBlockFigure Recovery, MessageLineRTF Decoding & LAD/HMI Polish (`L7.2.1`):** Recovered embedded UDF figures and wires, decoded structured message rows, linked message blocks, mapped HMI enum values, promoted LCD/TDE to a top-level tab, and preserved LAD pin wiring.

## [0.7.1] - 2026-12-27
### Added
- **Built-In LCD & TDE HMI Visualizer (`L7.2`):** Added LOGO! BM/TDE bezel cards, wired backlight flags, 0BA6/0BA7/0BA8/0BA3 geometry, and per-series I/O capacities.

## [0.7.0] - 2026-12-27
### Added
- **Hardware Profile, I/O Utilization & Ethernet/S7 Network (`L7.1`):**
  - Added `HardwareProfile` and `EthernetConnection` domain dataclasses in `model.py` (included in `to_dict()` and `summary_counts()`).
  - Extracted `NetworkConfiguration` (hardware model, IP, subnet, gateway, `fEthernetConnections`), `EthernetConnection` (`fClient`, TSAPs, remote IP, VM Read/Write transfers), and `CloudTransferSetting` (`cloud_enabled`, credentials redacted via `redact.py`) in `parser_lsc.py`, plus `Connector` endpoints/points merging in `parser_network.py`.
  - Computed `io_summary` (used vs. base/max capacity for `DI`/`DQ`/`AI`/`AQ`/`M`/`AM`/`NI`/`NQ`/`NAI`/`NAQ`, flagging `expansion_required`).
  - Added `src/open_zba/render_hardware.py` implementing ISA-101.01 Section 3g panels: Controller & I/O Utilization Card, Ethernet/S7 Connection Table, and dark/light-theme-aware SVG Network Topology Diagram (EN/ES labels synced + `hardware.csv` rows).
- **Carry-Over Fix:** Passed `primary_pin=_primary_pin_name(title_op)` inside `_lower_kop_to_lad()` so native `.lld` KOP FB boxes display real pin names (`IN`, `CU`, etc.) instead of defaulting to `EN`.

## [0.6.5] - 2026-12-27
### Added & Fixed
- **100% FBD Opcode & Parameter Coverage (`L6.5`):** Mapped all remaining `.lsc` opcodes (`FREQ`, `RAND`, `NAI`, `NI`, `ARAMP`, `NQ`, `STAIR`, `CLOCK`, `SHREG`, `DEPUTY`) and `.lma` opcodes (`44` -> `FREQ`, `16777344` -> `M`, `16777664` -> `X`), and decoded remaining parameter classes (`WipingRelayPECParameter`, `WipingRelayParameter`, `MessageParameter`, `PulseRelayParameter`, `AsymPulseGeneratorParameter`, `TriggerParameter`, `RandomParameter`, `StairsSwitchParameter`, `RampControlParameter`, `ShiftRegisterParameter`, `HoursCounterParameter`, `AstronomicalClockParameter`, `AverageValueParameter`, `MaxMinParameter`, `AnalogFilterParameter`, `StopWatchParameter`, `AnalogNetworkNodeParameter`/`NetworkNodeParameter` omitting `fIPAddress`).
- **LAD & ST Semantic Polish:** Lowered `AND_EDGE`/`NAND_EDGE` to IEC `R_TRIG`/`F_TRIG` (`CLK`) in both LAD and ST, added `LadNetwork.primary_pin` (`IN`/`S`/`CU`/`CLK`/`EN`), rendered analog LAD operands/targets inline, suppressed 0-wire `M`/`AM` coils in LAD, deduplicated LAD contact address labels, added `KEY`/`TD_KEY`/`CKEY` to `_IO_ADDR_OPCODES`, and formatted `MSG` inline badges.

## [0.6.4] - 2026-12-27
### Fixed
- **IEC 61131-3 `TIME` Literal Normalization (`fbd_to_st.py`):** Colon-formatted LOGO! timer presets (`MM:SS` / `HH:MM:SS`, including already-prefixed forms) now normalize to valid IEC `TIME` literals (`00:05` -> `T#5s`, `01:30` -> `T#1m30s`, `01:02:03` -> `T#1h2m3s`); valid unit literals (`2.0s`, `T#2.0s`, `500ms`) are preserved and non-literal references fall back safely to `T#0s`. Eliminated malformed `T#HH:MM` literals across the corpus (`0` remaining).
- **Git Workflow Safety (`AGENTS.md`):** Added explicit rule requiring agents to work on dedicated `feat/...` / `fix/...` branches and never edit on, commit to, merge into, or tag `main`.

## [0.6.3] - 2026-12-27
### Added
- **IEC 61131-3 Structured Text (`ST`) Lowering & Export (`L6.3`):** Added pure-stdlib `fbd_to_st.py` (`lower_diagram_to_st`, `export_project_st`) lowering FBD, KOP/LAD, and `.lma` UDF diagrams into deterministic `PROGRAM` / `FUNCTION_BLOCK` ST with typed `VAR_INPUT` / `VAR_OUTPUT` / `VAR` sections, timers, counters, analog blocks, KOP FB-instance contact resolution, numeric `.lma` pin mapping, and natural numeric symbol ordering.
- **HTML Dossier `ST` View & Copy ST:** Every diagram card now has an `ST` toggle alongside `FBD | Networks | LAD`, rendering `lower_diagram_to_st()` inside an ISA-101 `<pre><code>` code well with `Copy ST` and `Download .st` controls (EN/ES).
- **`.st` Export (CLI + Browser):** `open-zba report ... --st-out <path>` writes `export_project_st()` output; the Pyodide web shell Export dropdown adds `Export IEC ST (.st)` / `Exportar ST IEC (.st)` downloading `<project_stem>.st`, and all 5 demos include prebuilt `.st` artifacts.

## [0.6.2] - 2026-12-27
### Added & Fixed
- **Always-Visible I/O Terminal Addresses (`L6.2`):** Named I/O and marker blocks (`I`, `Q`, `M`, `AI`, `AQ`, `AM`, `NI`, `NQ`, `NAI`, `NAQ`, `X`) now display both their physical terminal address and symbolic name (e.g., `AI1 · SENSOR`, `AQ1 · VALVE`) in FBD boxes and LAD contacts/coils.
- **Full Wired `.lma` UDF FBD & IEC LAD Rendering:** Upgraded `parser_lma.py` to decode Siemens numeric opcodes (`UDF_IN`, `UDF_OUT`, `AND`, `OR`, `NAND`, `TON`, `RS`, `CTUD`, etc.), `<InConnector>` wires, `<Figures>` coordinates/comments, and `<Parameter>` tags into a full wired `Diagram` lowering cleanly to both FBD and IEC LAD (`12/12` corpus UDFs wired, `12/12` LAD OK, `0` raw numeric opcodes).
- **Weekly Timer (`CLOCK`) Cam Schedules:** Decoded `ClockBlock.fClockParameter` (`ClockParameter.fCam`) day/time schedules (`54/54` corpus `CLOCK` blocks decoded) into scalar `BlockNode.params` (`cam1`, `cam2`, …) with inline FBD/LAD badges and Block Explorer details.

## [0.6.1] - 2026-12-27
### Fixed & Added
- **Opcode Normalization & KOP Analog Blocks (`L6.1`):** Normalized 12 truncated/unmapped opcodes (`ATHR`, `WIPE`, `TD_KEY`, `KEY`, `SHREG`, `AMATH`, `APULSE`, `AND_EDGE`, `NAND_EDGE`, `AM`, `ANALOG_COIL`, `ANALOG_CONTACT`) with `0` remaining truncated opcodes across the `134`-diagram corpus. `TD_KEY`, `KEY`, and `ANALOG_CONTACT` are strictly source-only in LAD; `ANALOG_COIL` resolves output operands (`AQ1`, etc.) via `_resolve_kop_operand()`.
- **Parameter Decoding (`fInConnectors[i].fParameter`):** Added `_unwrap_int_or_ref()` for `IntegerOrBlockReference` / `AnalogOrBlockReference` and decoded scalar-only `BlockNode.params` for `CTUD` (`78/78`), `AMPLIFIER` (`27/27`), `PI` (`3/3`), `ATHR` (`233/233`), `ACMP` (`52/52`), `AMUX` (`76/76`), `AMATH` (`56/56`), and `.lld` `TON`/`TOF` timers (`14/14`).
- **Inline SVG Badges & Block Explorer Details:** Surfaced decoded badges in FBD/LAD boxes (via `format_params_badge()`) and Block Explorer detail strips with `0` `JSerObject(` leaks and `0` FBD block overlaps.

## [0.6.0] - 2026-12-27
### Milestone Summary (`0.5.x` -> `0.6.0`)
- **In-Browser Pyodide Drop Zone:** 100% client-side parsing & ISA-101.01 dossier rendering in browser RAM (zero server uploads).
- **1:1 Sibling UI & `.compact-shell` Parity:** Exact `open-awl` / `open-zap` outer shell, 6-tab bar (`Blocks & Diagrams`, `Symbol Table`, `Cross-Reference`, `Lint`, `Hardware`, `Export`), Block Explorer, Light/Dark + `EN | ES` + `Classic | Compact` with `localStorage` persistence, `Fit | 100%`, and `2x` HiDPI PNG export.
- **IEC 61131-3 LAD & Compact Split FBD Networks:** Clean-room FBD -> IEC LAD translator, native KOP (`.lld`) -> IEC LAD lowering, and `FBD | Networks | LAD` mode for `>= 40`-block sheets with topological column packing (`0` overlaps across `1,102` split network cards).
- **Parser & Safety Hardening:** `TimeUnit` / `Reference` timer presets, `0` `JSerObject(` leaks, `0` FBD overlaps across `127` corpus diagrams, `limits.py` bounded decompression, mandatory credential redaction (`<set>` / `<none>`), and `LOGO! 8.2` vs `8.3+` (`OA004`) metadata-only handling.

## [0.5.16] - 2026-12-27
### Changed
- **Compact per-card layout for split FBD Networks mode (`L5.36`):** `render_fbd_networks_svg()` now repacks each partitioned network card compactly from left to right by topological depth (preserving relative `y` ordering, `row_pitch = block_h + 24px`, `col_gap = 64px` or `96px` across cut-connectors), eliminating sparse mega-sheet vertical/horizontal gaps while keeping `0` block overlaps across all `1,102` split network cards.

## [0.5.15] - 2026-12-27

### Added
- **Split FBD Networks view (`render_svg.py`, `render_html.py`):** Added `partition_fbd_networks()` and `render_fbd_networks_svg()` to partition large FBD diagrams into numbered, banner-headed FBD Network cards (`Network N: <sink_label>`) by cutting `is_cut=True` edges, cloning shared source-only hub blocks (`I`, `AI`, `NI`, `NAI`, `CLOCK`, `HI`, `LO`, `KEY`) onto the left of each network that uses them, and splitting components `> 24` blocks by primary sink cones (depth `<= 4`). Large FBD diagrams (`>= 40` blocks and `>= 2` networks) expose a 3-way `FBD | Networks | LAD` toggle (ES: `FBD | Redes | LAD`) with `Save PNG`, `Copy PNG`, and `Fit | 100%` working on all three views.

### Fixed
- **Zero-overlap mega-diagram FBD layout (`render_svg.py`):** Raised `MAX_CANVAS_WIDTH` and `MAX_CANVAS_HEIGHT` from `4096` to `16384` so 160-block mega-diagrams never clamp blocks at the right edge. Computed true rendered block heights (`74px` / `82px`) upfront and added a deterministic top-to-bottom vertical cascade de-overlap pass (`>= 18px` vertical clearance) after horizontal cascade de-overlap. Achieved `0` block overlaps across all `127` corpus FBD diagrams (including all `4` previously capped 160-block diagrams).
- **Fan-out trunk wire continuity (`render_svg.py`):** Anchored every fan-out branch `<path>` strictly to its drawn `(trunk_x, sy)` trunk node instead of a per-connection `mx`, eliminating disconnected/dangling wire starts (`0` dangling endpoints across `127` corpus FBD diagrams).

## [0.5.14] - 2026-12-27

### Added
- **Native KOP (`.lld`) operand resolution & IEC LAD lowering (`parser_lsc.py`, `fbd_to_lad.py`, `render_svg.py`):** Mapped `LeftPowerRailBlock` → `POWER_RAIL`, `ContactBlock` → `CONTACT`, `NegativContactBlock` → `NC_CONTACT`, and `CoilBlock` → `COIL`. Added `_resolve_kop_operand()` tracing `fReferencedOutputBlock` and `fValueSourceInConnector.fPreviousConnector.fOwner` so `?0` coils and `NEGATIVCONTA` opcodes are eliminated. Added `_lower_kop_to_lad()` so native `.lld` diagrams render numbered IEC LAD networks directly in `render_dossier_views()` with a `LAD | FBD` toggle.
- **Clean-room architecture documentation (`docs/architecture.md`):** Documented the native KOP object model, `TimeUnit`/`Reference` timer presets, `JSerObject` wrapper suppression, `LOGO! 8.2` vs `8.3+` protection cutoff, and FBD layout invariants.

## [0.5.13] - 2026-12-27

### Fixed
- **Eliminate `JSerObject(...)` repr leaks (`parser_lsc.py`, `render_svg.py`, `render_html.py`):** `_as_str()` now only returns scalar primitives or explicitly unwrapped text fields (`iso`, `fText`, `fWholeText`, `fLineText`), never calling `str()` on wrapper `JSerObject`s like `CommentParameter` / `SimulationParameter`. `_esc()` in both SVG and HTML renderers also guards against non-scalars and literal `JSerObject(` strings.
- **Timer preset formatting (`parser_lsc.py`):** Extended `format_timer_preset()` to unwrap `DE.siemens.ad.logo.model.Reference` (`fTimeUnit`) and `TimeUnit` objects cleanly, and stopped storing raw `JSerObject`s in `TimerParam.param_time`.
- **Cut-stub clearance & obstacle wire detouring (`render_svg.py`):** Widened same-row cut-connector clearance from `72px` to `96px` and added `_pick_clear_channel()` to route horizontal segments through an open inter-row channel above or below intervening blocks.

## [0.5.12] - 2026-12-27

### Fixed
- **FBD horizontal cascade de-overlap pass (`render_svg.py`):** Added a deterministic left-to-right de-overlap relaxation pass (up to 16 iterations) after cut-connector stub clearance so downstream blocks on the same row cascade rightward (`>= 44px` clearance, `>= 72px` for cut-connector pairs) with zero border collisions or right-edge clipping.

## [0.5.11] - 2026-12-27

### Added
- **`localStorage` preference persistence (`web/app.js`, `render_html.py`):** Persists and restores `open_zba_theme`, `open_zba_lang`, and `open_zba_layout` immediately on load in both the outer GitHub Pages shell (syncing into `iframe#viewer` on demo load and Pyodide drops) and standalone HTML dossiers.
- **True sibling `.compact-shell` scrollable layout (`render_html.py`):** Matches `open-awl` 1:1 — `data-layout="compact"` hides the Classic header/tabs/workspace and shows a sticky `220px` `.compact-sidebar` with smooth-scroll EN/ES `.compact-nav` links alongside a full-width `.compact-main` containing stacked `.compact-section` and `.compact-block-card` panels.

### Fixed
- **Cut-connector stub clearance (`render_svg.py`):** Enforces `>= 72px` horizontal separation between facing cut-connector stubs and uses compact `10px` dashed lines with `8.5px` labels so adjacent stubs never overlap.

## [0.5.10] - 2026-12-27

### Added
- **Adaptive FBD box widths & stage X-clearance (`render_svg.py`):** Compact blocks without long names/comments size down to `124px` (up to `180px` only when needed), and forward edges preserve `dst.x >= src.x + src.w + 44px`.
- **Cut-connector stubs (`model.py`, `parser_lsc.py`, `render_svg.py`):** Added `ConnectionEdge.is_cut` and rendered short labeled stubs (`▸ target` / `source ▸`) instead of sheet-spanning wires while keeping logical edges intact in `Cross-Reference` and `fbd_to_lad.py`.
- **Real timer preset formatting (`parser_lsc.py`):** Added `format_timer_preset()` to extract clean strings (`2.0s`, `03:00`, etc.) from `Timer.fParamTime` (`HighResolutionSeconds`/`Seconds`/`Minutes`/`Hours`/`UnlimitedHours`).
- **Subtle pin labels (`render_svg.py`):** Multi-pin special blocks (`RS`, `TON`, `TOF`, `CTU`, `CTUD`, `PI`) show muted pin labels (`S`/`R`, `Trg`, `En`, `Cnt`/`R`) inside the left edge.

### Fixed
- **Obstacle-free bus corridors (`render_svg.py`):** Vertical fan-out trunks are placed strictly past each X-band's right edge (`+12px` margin + `5px` pitch), and cross-column horizontal wires detour through open inter-row gaps.
- **Deduplicated footer comments (`parser_lsc.py`, `render_svg.py`):** Only free-standing `CommentTextFigure` notes appear in the SVG footer `//` strip; block-attached comments are no longer repeated.

## [0.5.9] - 2026-12-27

### Added
- **Clean-room FBD → IEC 61131-3 LAD translation layer (`src/open_zba/fbd_to_lad.py`):** Lowers cleartext LOGO! FBD diagrams into numbered `LadNetwork` rungs with topological ordering (Kahn's algorithm), safe feedback cycle breaking, cut-connector tolerance, single-fanout pure gate inlining (`AND` series, `OR` parallel, `NOT`/`negated` NC contacts, De Morgan `NOR`/`NAND`), intermediate coils for multi-fanout gates/`XOR`, and IEC function block boxes with named pins (`EN`/`IN`/`S`/`R`/`Trg`) and parameter badges. Never emits source-only blocks (`I`, `AI`, `CLOCK`, `HI`, `LO`) as coils.
- **Numbered IEC LAD renderer (`render_lad_networks_svg`):** Renders network banners, power rails, NO/NC contacts, parallel branches, coils, and IEC FB boxes cleanly, enabling the `FBD | LAD` toggle across convertible `.lsc` diagrams (including `pump_control_fbd`).

### Fixed
- **FBD wire & pin routing optimization (`parser_lsc.py`, `render_svg.py`):** Eliminated doubled parallel wires caused by mismatched `fInConnectors` vs. `FixedElbowConnection` pin keys, suppressed bogus self-loops, staggered left-edge input pin Y slots across target block bodies, and routed fan-out outputs via a single shared vertical trunk per source block with junction dots (`r=2.5`).

## [0.5.8] - 2026-12-27

### Added
- **Exact 1:1 `open-awl` inner dossier header (`render_html.py`):** Two-line `.brand` stack (`20px` `h1` project stem + `open-zba ISA-101 Dossier` `.meta` line) and `.kpis` severity pill bar (`! Errors`, `▲ Warnings`, `◆ Info`, plus `Blocks`/`Symbols`/`Wires`) visible in both standalone and embedded modes while keeping `.header-controls` hidden when embedded.
- **Full ES KPI & Fit translations (`render_html.py`):** Added `Bloques`, `Símbolos`, `Conexiones`, `Errores`, `Advertencias`, and `Dossier ISA-101 open-zba`.
- **FBD SVG tidiness (`render_svg.py`):** Suppressed redundant identical-block self-loops, widened gutters (`+16px`), added `18px` X/Y coordinate snapping for parallel stage alignment, staggered wire bus lanes (`5px` pitch), solid junction dots (`r=2.5`) on fan-out (`>= 2`), and word-boundary two-line comment wrapping.

### Changed
- **Block Explorer row order parity (`render_html.py`):** Set `.be-item` to `justify-content: space-between` with `.be-name` on the left and `.be-badge` on the right inside a scrollable `.be-list` (`max-height: 600px`).

## [0.5.7] - 2026-12-27

### Added
- **`Fit | 100%` viewer toggle (`render_html.py`):** Diagram SVGs now fit the pane width by default (wide schematics are never clipped on the right); `100%` shows native size. `Save PNG` / `Copy PNG` still rasterize from the full `viewBox` at `2×`.
- **`OA004` header detail (`detector.py`, `parser_lsc.py`):** Protected `0x77 0x71` files now surface `zoom_percent` and `figure_count` (`body[2:18]` as `>4i`) when available; the header is the only part ever read.
- **Exact hardware cutoff in `OA004` message and READMEs:** target `LOGO! 8.2` or earlier writes cleartext `0x77 0x10`; `LOGO! 8.3` / `8.4` / `9.0`+ writes protected `0x77 0x71`.

### Changed
- **Honest derived `LAD` (`render_svg.py`):** Rungs are now built strictly from real connections (inputs as NO/NC contacts, `AND` as series, `OR` as parallel, `Q`/`M`/timers as coils/boxes). Diagrams with cut connectors, feedback, analog or other unsupported blocks show a disabled `LAD` button with an EN/ES tooltip instead of dummy rungs.

### Fixed
- Wide FBD SVGs (`> 1600px`) no longer force horizontal overflow in the viewer.

## [0.5.6] - 2026-12-27

### Added
- **Real `fDisplayBox` `(x, y)` FBD layout (`render_svg.py`):** Normalizes/scales real coordinates when blocks have a non-degenerate spread (with safe collision nudging) and falls back to grid layout when missing/degenerate.
- **Dynamic comment box height & `<title>` tooltips (`render_svg.py`):** Wraps long comments up to 2 lines with comfortable bottom padding (`82px` box height when wrapped) plus full-text `<title>` tooltips.
- **Inner `.lsc` diagram titles (`render_svg.py`, `render_html.py`):** `render_dossier_views()` preserves each diagram's real inner `.lsc` filename stem in the SVG header banner and Block Explorer.
- **`Save PNG` / `Copy PNG` (`render_html.py`):** Pure client-side `<svg>` → `<canvas>` (`2×` HiDPI, theme-matched background) PNG download and clipboard copy buttons with full `EN`/`ES` labels (`Guardar PNG` / `Copiar PNG`).
- **`FBD | LAD` view toggle (`render_svg.py`, `render_html.py`):** Convertible `.lsc`/`.lld` diagrams offer a segmented `FBD | LAD` switch between native and derived preview SVGs; hidden on `OA004`, network topology, and empty views.

### Fixed
- Fixed vertical clipping on `.be-detail` selected-block strip in Classic and Compact modes (`line-height: 1.45; min-height: 36px; overflow: visible; border-left: 3px solid #2563EB;`).

## [0.5.5] - 2026-12-27

### Changed
- Aligned inner dossier tab bar order, names, and live `(count)` badges 1:1 with `open-awl`: `Blocks & Diagrams (N)` (default active with Block Explorer + SVGs immediately visible), `Symbol Table (N)`, `Cross-Reference (N)` (new wires/connections table), `Lint (N)` (KPI strip + Project Summary + Diagnostics), `Hardware (N)`, and `Export` (`dossier.json`, redacted settings, drawing history).
- Full bilingual `EN`/`ES` parity for all 6 tab labels and new Cross-Reference/History card headings.
- Updated `tests/test_render_html.py`, `scripts/visual_verify.py`, rebuilt `web/demos/` + `web/demos/open_zba.zip`, and bumped cache-busting query strings to `?v=0.5.5`.

## [0.5.4] - 2026-12-27

### Fixed
- Guarded `_block_badge()` in `render_svg.py` with `_safe_scalar()` so non-primitive / cyclic `JSerObject` parameter values (`Timer.param_time`, `CounterParam.count`, `PidParam.setpoint`) never hang `str(...)` during SVG generation (`151/151` real corpus SVGs and HTML dossiers pass with `0` timeouts and `0` errors).
- Rebuilt `web/demos/open_zba.zip` and bumped cache-busting query strings to `?v=0.5.4`.

## [0.5.3] - 2026-12-27

### Fixed
- **Real Siemens `.lsc`/`.lld` extraction (`parser_lsc.py`):** Traverse `BlockFigure.fBlock` for real opcodes (`AND`, `OR`, `XOR`, `NOT`, `NAND`, `NOR`, `RS`, `TON`, `TOF`, `CTUD`, `AMUX`, `ACMP`, `PI`, `MSG`, `I`, `Q`, `M`, `AI`, `AQ`, `AM`, `NI`, `NQ`, `HI`, `LO`, `X`, etc. via `_OPCODE_MAP`), real block IDs (`fBlockNumberPrefix` + `fBlockNumber`), symbolic names (`fUserDefinedName`), comments (`fCommentFigure.fWholeText`/`fLineText`/`fCommentParameter.fText`), and coordinates (`fDisplayBox` / `fOriginX`/`fOriginY`).
- Extract real logical wires directly from `fBlock.fInConnectors` (`fPreviousConnector` / `fPreviousConnectors`, `fOwner`, `fConnectorName`, `fNegated`, and attached `fParameter`), using `id()`-based deduplication to avoid cyclic `JSerObject` equality hangs, plus `FixedElbowConnection` (`fStart`/`fEnd` -> `fBlockConnector.fOwner`) fallback.
- Added synthetic regression test in `tests/test_parser_lsc.py` matching the real Siemens `BlockFigure.fBlock` schema.
- Rebuilt `web/demos/open_zba.zip` and bumped cache-busting query strings to `?v=0.5.3`.

## [0.5.2] - 2026-12-27

### Changed
- Aligned `web/styles.css` outer shell pixel-for-pixel with `open-zap`: added missing Light/Dark tokens (`--accent-active-bg`, `--accent-error`, `--accent-error-bg`, `--accent-warn`, `--accent-info-bg`), `.shell-header` (`padding: 0 12px; gap: 8px;`), `.brand-name` (`16px`), `.gh-link` (`var(--accent-active)`), `.seg button + button` divider, inline SVG chevrons on `.shell-select` (Light/Dark/Export white), `.dropzone` (`min-width: 240px; padding: 5px 12px;`), and locked outer shell heights (`49px` header, `44px` toolbar) in Compact mode (density applies inside iframe dossier).
- Updated cache-busting query strings in `web/index.html` to `?v=0.5.2`.

## [0.5.1] - 2026-12-27

### Added
- **2-pane Block Explorer (`render_html.py`):** Exact `docs/design_guidelines.md` Section 2 Block Explorer sidebar (`260px` Classic / `220px` Compact) inside `#tab-diagrams` with live search/filter (`Filter blocks...` / `Filtrar bloques...`), grouped Diagrams/Blocks/UDFs/Network Devices rows, active `#2563EB` left accent border, inline detail strip, and clean `OA004` metadata-only empty state.
- Bilingual `EN`/`ES` labels for Block Explorer (`BLOCK EXPLORER` / `EXPLORADOR DE BLOQUES`, groups, placeholder, empty state).
- Exact Section 2 & 3e active tab colors (`#1D4ED8` Light / `#93C5FD` Dark), neutral slate badges, and `#333C48` dark table row hover.
- Strengthened `scripts/visual_verify.py` with Block Explorer presence and live filter assertions (`PressureLoop` → 1 match).

## [0.5.0] - 2026-12-27

### Added
- **In-browser Pyodide Drop Zone parsing (`web/app.js`, `scripts/build_demos.py`):** Lazy-loads Pyodide `v0.27.5` on first user file drop/select, unpacks pure-stdlib `web/demos/open_zba.zip` (`pkg_hash` cache-busted in `manifest.json`), parses `.lsc`/`.lld` (including `OA004` v8.4/v9.0+ metadata-only), `.lma`, `.lnp`/`.mnp`, and mixed `wrapper_zip` archives locally in browser RAM via `open_zba.cli.inspect_bytes()`, renders full HTML dossiers, and wires `#export-select` (`dossier.html`, `dossier.json`, `hardware.csv`) to the dropped file.
- `open_zba.cli.inspect_bytes()`: reusable bytes-level entrypoint with bounded `wrapper_zip` recursion (`MAX_ZIP_DEPTH = 3`, skipping companion `.pdf`/docs).
- Outer-shell `#status-banner` showing Pyodide loading/parsing progress and friendly CLI fallback hints if offline.
- Unit tests in `tests/test_pyodide_pkg.py` covering `inspect_bytes()` on `.lma`, `OA004` v8.4 `.lld`, and `wrapper_zip`.

### Changed
- Upgraded Compact mode CSS in `render_html.py` and `web/styles.css` for unmistakable full-width high-density layout parity (slimmer shell/dossier headers, tighter KPI strip, reduced card/table padding) with strengthened `visual_verify.py` density assertions.
- Updated `web/index.html` cache-busting query strings to `?v=0.5.0`.

## [0.4.2] - 2026-12-27

### Fixed
- Added cache-busting query strings (`?v=0.4.2`) to `styles.css` and `app.js` in `web/index.html` so updated embedded-control hiding and `Clásico`/`Compacto` ES translations load reliably without stale browser/CDN cache.
- Strengthened embedded hiding CSS specificity in `render_html.py` (`html[data-embedded="true"] .header-controls { display: none !important; }`).
- Added explicit outer-shell ES button assertions (`Clásico` / `Compacto`) in `scripts/visual_verify.py`.

## [0.4.1] - 2026-12-27

### Fixed
- Fixed Compact layout collapse in `render_html.py` (removed 2-column grid on `.workspace` so dossiers stay full width with tighter vertical spacing only).
- Hidden duplicate inner `.header-controls` and `.footer` when embedded inside the outer shell `iframe#viewer` (`data-embedded="true"`), while preserving standalone `open-zba report` controls.
- Completed Spanish (`ES`) translations for `Classic`/`Compact`, `Download SVG`/`hardware.csv`/`JSON`, Overview KPI/summary labels, and card headers across `render_html.py` and `web/app.js`.
- Polished `render_svg.py` FBD rendering: widened block boxes with 2-line wrapping for `MSG` labels, full-width responsive SVG header/canvas, and clean inter-row back-edge routing so negated pins on left-column blocks (e.g. `PI`) approach cleanly from the left.
- Strengthened `scripts/visual_verify.py` with Compact width (`>= 75%`), SVG width (`>= 400px`), embedded control deduplication, and `ES` translation assertions; hid iframe during demo switch to prevent blank flash.

## [0.4.0] - 2026-12-27

### Added
- `scripts/build_demos.py`: generates 5 clean-room synthetic demos (`pump_control_fbd`, `motor_starter_kop`, `valve_interlock_udf`, `plant_network_project`, `protected_v84_oa004`) plus `web/demos/manifest.json`, `.json`, and `_hardware.csv` exports.
- GitHub Pages 3-part outer shell (`web/index.html`, `web/styles.css`, `web/app.js`) matching `docs/design_guidelines.md` Section 2 (`.shell-label` + `#demo-select`, centered Drop Zone, reset-on-change `#export-select`, Light/Dark, EN/ES, Classic/Compact sync, inner footer deduplication).
- `scripts/visual_verify.py`: pure-stdlib headless Chromium CDP gate (`1368×768`) verifying 5 demos × 5 visual modes = `25/25`.
- `scripts/smoke_test.py`: local static server and `--live` GitHub Pages HTTP 200 smoke test.

## [0.3.0] - 2026-12-27

### Added
- `open_zba.model.rtf_to_plain_text()`: pure-stdlib RTF-to-plain-text helper for `MessageParameter$MessageText.fMessageLineRTF`, exposed as `plain_text` in `MessageText.to_dict()`.
- `open_zba.render_svg`: ISA-101.01 / IEC 61131-3 SVG renderers for FBD (`.lsc`), KOP/LAD (`.lld`), UDF (`.lma`), network topology (`.lnp`/`.mnp`), and `OA004` metadata-only fallback cards.
- `open_zba.render_html`: self-contained single-file ISA-101.01 HTML dossier generator with zero external CDN requests, Light/Dark, Classic/Compact, and EN/ES toggles, `hardware.csv` and `dossier.json` downloads, strict `html.escape()`, and mandatory credential redaction.
- `open-zba report <path> -o <out.html> [--svg-dir <dir>]` CLI subcommand.
- Synthetic clean-room tests (`tests/test_render_svg.py`, `tests/test_render_html.py`).

## [0.2.1] - 2026-12-27

### Fixed
- Eliminated `RecursionError` on deeply nested JavaSer v5 object graphs by converting `JavaSerReader.read_object()` to an explicit heap-stack generator trampoline (O(1) Python stack frames) while strictly enforcing `MAX_JSER_DEPTH = 512` via `LimitExceededError`.
- Made `model._json_safe()` depth-bounded and cycle-safe (`_MAX_JSON_SAFE_DEPTH = 32`, explicit `id()` cycle guard).
- Added synthetic deep-nesting regression tests (`depth = 450` parses cleanly; `depth = 600` raises `LimitExceededError`).

## [0.2.0] - 2026-12-27

### Added
- `open_zba.model`: unified pure-stdlib domain model (`ProjectDossier`, `Diagram`, `BlockNode`, `ConnectionEdge`, `CommentNote`, `TimerParam`, `CounterParam`, `PidParam`, `MessageText`, `VmMapping`, `UdfBlock`, `NetworkDevice`, `DrawingHistoryEntry`) with JSON-safe `_json_safe()` serialization and mandatory credential redaction.
- Full JavaSer v5 stream parser in `open_zba.javaser` (`TC_PROXYCLASSDESC`, `TC_ENUM`, `TC_CLASS`, `SC_EXTERNALIZABLE`, `Hashtable`, `ArrayList`, `Vector`, `Date`, optional `0xACED 0x0005` header handling, safe unhashable `Hashtable` keys, bounded `MAX_JSER_DEPTH = 512`).
- `open_zba.parser_lsc`: cleartext `.lsc`/`.lld` extraction (header, figures, comments, timers, counters, PID, message texts, VM mappings, version, hardware, redacted settings, drawing history) and metadata-only `0x77 0x71` → `OA004`.
- `open_zba.parser_lma`: `.lma` UDF XML parser (`<LOGO>`, `<UDFBlock>`, `<Block>`, `<Connector>`, `<InConnector>`).
- `open_zba.parser_network`: bounded `.lnp`/`.mnp` network project ZIP parser (`<Project lscVersion="...">`, `<Device>`, `<NetworkInfo>`, `<Figure>`, `<Connector>`, embedded `.lsc`), skipping non-LOGO! companion files cleanly.
- `wrapper_zip` classification in `open_zba.detector` for mixed sample archives containing companion files (e.g. `.pdf`) without a `<Project lscVersion="...">` manifest.
- Synthetic unit tests: `tests/test_parser_lsc.py`, `tests/test_parser_lma.py`, `tests/test_parser_network.py`.

## [0.1.0] - 2026-12-27

### Added
- Phase 0 clean-room scaffold (`open_zba` package, `open-zba` CLI, pure Python `>=3.11` stdlib only).
- `open_zba.limits`: 4-sibling archive parity bounds (`MAX_DECOMPRESSED_BYTES = 128 MiB`, `MAX_ZIP_TOTAL_BYTES = 256 MiB`, `MAX_ZIP_MEMBERS = 10,000`, `MAX_ZIP_DEPTH = 3`, `check_zip_limits()`, `decompress_zlib_bounded()`) plus JavaSer v5 bounds and `LimitExceededError`.
- `open_zba.diagnostics`: `Diagnostic` dataclass and `OA004` encrypted-archive warning helper.
- `open_zba.redact`: mandatory credential redaction (`<set>` / `<none>`) for `EmailSetting.password`, `DrawingProperties.fPassword`, `WiringDiagram.fPassword`, and `Modular0.uploadPsw`.
- `open_zba.xml_io`: safe stdlib XML parsing helper rejecting DTD/ENTITY declarations.
- `open_zba.javaser`, `open_zba.detector`, `open_zba.cli`, bilingual docs, and initial synthetic tests.
