# Roadmap (`open-loguito` / `open-zba`)

All tasks use the `L*` roadmap prefix.

## Phase 0 (`v0.1.0`) — Clean-Room Scaffold
- [x] `L0.1` Repository layout, `pyproject.toml`, `LICENSE`, `design_guidelines.md` copy (byte-for-byte from `open-awl`)
- [x] `L0.2` `limits.py` (4-sibling parity + JavaSer v5 bounds + `LimitExceededError`)
- [x] `L0.3` `detector.py`, `redact.py`, `diagnostics.py`, `xml_io.py`, `javaser.py` skeleton
- [x] `L0.4` `open-zba` CLI (`--version`, `inspect [--json]`) and bilingual docs

## Phase 1 (`v0.2.0`) — Full Pure-Stdlib Parsers & Corpus Verification
- [x] `L1.1` Unified domain model (`model.py`) with JSON-safe redacted serialization
- [x] `L1.2` Full JavaSer v5 reader + `parser_lsc.py` (`.lsc` / `.lld`, `0x77 0x71` → `OA004`)
- [x] `L1.3` `.lma` UDF XML (`parser_lma.py`) and `.lnp` / `.mnp` network ZIP (`parser_network.py`)
- [x] `L1.4` CLI wiring, synthetic parser tests, and bump to `v0.2.0`
- [x] `L1.5` Read-only anonymized local corpus sweep (nested ZIPs, `wrapper_zip`, 0 redaction leaks)
- [x] `L1.6` Docs sync and local commit on `main`
- [x] `L1.7` Eliminate `RecursionError` via stackless JavaSer heap trampoline & cycle-safe `_json_safe()`
- [x] `L1.8` Bump `v0.2.1`, re-verify 0-error corpus sweep, and commit locally on `main`

## Phase 2 (`v0.3.0`) — ISA-101.01 HTML Report & SVG Visualizers
- [x] `L2.1` Pre-render data hygiene audit (`0` clipped fields) + pure-stdlib `rtf_to_plain_text()`
- [x] `L2.2` SVG diagram renderers (`render_svg.py`: FBD, KOP/LAD, UDF, Network, `OA004` card)
- [x] `L2.3` Self-contained ISA-101.01 HTML dossier (`render_html.py`: Light/Dark/Classic/Compact/EN/ES, `hardware.csv`)
- [x] `L2.4` CLI `open-zba report` command and version bump to `0.3.0`
- [x] `L2.5` Synthetic clean-room demo tests (`test_render_svg.py`, `test_render_html.py`)
- [x] `L2.6` Full read-only corpus HTML/SVG sweep (`0` HTML errors, `0` SVG XML errors, `0` redaction leaks)
- [x] `L2.7` Docs sync and local commit on `main`

## Phase 3 (`v0.4.0`) — GitHub Pages Shell & Visual Verification
- [x] `L3.1` 5 synthetic clean-room demos + `web/demos/manifest.json` (`scripts/build_demos.py`)
- [x] `L3.2` GitHub Pages 3-part outer shell (`web/index.html`, `web/styles.css`, `web/app.js`)
- [x] `L3.3` Headless Chromium CDP visual verification (`scripts/visual_verify.py`, `25/25` @ `1368×768`)
- [x] `L3.4` Smoke test (`scripts/smoke_test.py` local + `--live`) and bump to `0.4.0`
- [x] `L3.5` Docs sync and local commit on `main`
- [x] `L3.6` GitHub Pages workflow (`.github/workflows/pages.yml`)
- [x] `L3.7` Live GitHub Pages deploy & `smoke_test.py --live` (`9/9`)
- [x] `L3.8`–`L3.12` `v0.4.1` Compact layout, embedded control dedupe, ES i18n, FBD SVG polish, and strengthened `visual_verify.py`

## Phase 4 (`v0.5.0`) — Browser Pyodide & Verification
- [x] `L4.1` In-browser Pyodide Drop Zone parsing + `web/demos/open_zba.zip` bundle
- [x] `L4.2` Full-width sibling Compact view density parity + persistence
- [x] `L4.3` Strengthened `visual_verify.py`, `smoke_test.py` (`open_zba.zip`), and `v0.5.0` release

## Phase 5 (`v0.5.7`) — Finishing Polish
- [x] `L5.14` Fit-to-width SVG + `Fit | 100%` toggle
- [x] `L5.15` `OA004` zoom/figure count + exact `LOGO! 8.2` vs `8.3+` cutoff
- [x] `L5.16` Honest derived `LAD` (hidden when not faithfully convertible)
- [x] `L5.17` Tests, rebuild, `v0.5.7` release

## Phase 5 (`v0.5.8`) — `open-awl` Inner Header, Block Explorer & FBD Tidiness
- [x] `L5.18` Exact 1:1 `open-awl` two-line inner header + `.kpis` severity pills
- [x] `L5.19` Block Explorer row order parity (name left, badge right, scrollable list)
- [x] `L5.20` FBD SVG tidiness (self-loop suppression, gutters, snapping, bus lanes, junction dots, word wrap)
- [x] `L5.21` 151-file corpus sweep, tests, rebuild, `v0.5.8` release

## Phase 5 (`v0.5.9`) — FBD → IEC 61131-3 LAD Translator & Wire Routing
- [x] `L5.22` Clean-room `fbd_to_lad.py` IEC 61131-3 LAD translation layer + `render_lad_networks_svg`
- [x] `L5.23` FBD wire deduplication, staggered input pin slots & shared source trunks
- [x] `L5.24` 151-file corpus sweep & regression tests (`test_fbd_to_lad.py`)
- [x] `L5.25` Rebuild, bump `v0.5.9`, verify, tag & push

## Phase 5 (`v0.5.10`) — Deep FBD Optimization
- [x] `L5.26` Adaptive box widths & stage X-clearance relaxation
- [x] `L5.27` Column-safe vertical trunks, inter-row channels & cut-connector stubs
- [x] `L5.28` Real timer preset formatting, subtle pin labels & deduplicated footer comments
- [x] `L5.29` 151-file corpus audit, tests, rebuild, `v0.5.10` release

## Phase 5 (`v0.5.11`) — Persistence & True Sibling Compact Shell
- [x] `L5.30` Persist `open_zba_theme`, `open_zba_lang`, `open_zba_layout` in `localStorage`
- [x] `L5.31` True sibling `.compact-shell` scrollable layout matching `open-awl` 1:1
- [x] `L5.32` Cut-connector stub horizontal clearance polish + horizontal cascade de-overlap pass (`v0.5.12`, 0 corpus overlaps)
- [x] `L5.33` Tests, rebuild, `v0.5.11` release & live smoke check
- [x] `L5.33` Eliminate `JSerObject(...)` repr leaks, `TimeUnit`/`Reference` timer presets, `96px` cut-stub gap & obstacle wire detouring (`v0.5.13`)
- [x] `L5.34` Native KOP (`.lld`) operand resolution, native LAD lowering & full architecture/docs sync (`v0.5.14`)
- [x] `L5.35` Zero-overlap mega-diagram FBD layout (`16384px` cap, vertical cascade de-overlap, trunk wire continuity) & split FBD Networks mode (`v0.5.15`, `0` overlaps & `0` dangling wires across `127` corpus FBD diagrams)
- [x] `L5.36` Compact per-card layout for split FBD Networks mode (`v0.5.16`, topological column packing, `0` overlaps across `1,102` split network cards)
- [x] `L6.0` Promote `open-loguito` to `v0.6.0` milestone release & GitHub Release
- [x] `L6.1` Normalize truncated opcodes (`ANALOGTRIGGE`, `WIPINGRELAYP`, `TDFUNCTIONKE`, `SHIFTREGISTE`, `ANALOGMATHS`, `ASYMPULSEGEN`, `PECAND`, `PECNAND`, `ANALOG_COIL`, `ANALOG_CONTACT`) + decode `CTUD`/`AMPLIFIER`/`PI`/`ATHR`/`ACMP`/`AMUX`/`AMATH`/`.lld` timer parameters (`v0.6.1`, `100%` decoded across `134` diagrams)
- [x] `L6.2` Always-visible I/O addresses, full wired `.lma` UDF FBD/LAD rendering (`12/12`), and weekly `CLOCK` cam schedule decoding (`54/54`) (`v0.6.2`)
- [x] `L6.3` Clean-room FBD/LAD -> IEC 61131-3 `ST` view & `.st` export (`v0.6.3`)
- [x] `L6.3.1` Normalize colon-formatted LOGO! timer presets to IEC `TIME` literals and harden ST generation (`v0.6.4`)
- [x] `L6.5` 100% FBD opcode/parameter coverage (`FREQ`, `RAND`, `NAI`, `NI`, `ARAMP`, `NQ`, `STAIR`, `CLOCK`, `SHREG`, `DEPUTY`, `.lma` `44`/`16777344`/`16777664`, remaining parameter classes) + LAD/ST `R_TRIG`/`F_TRIG`, real FB primary pins, inline analog LAD, 0-wire `M`/`AM` suppression, deduplicated contact labels, `KEY`/`TD_KEY`/`CKEY` & `MSG` badge (`v0.6.5`)
- [x] `L7.1` LOGO! Hardware profile, I/O utilization bars, Ethernet/S7 connections & Section 3g SVG network topology (`v0.7.0`)
- [x] `L7.2` LOGO! Built-In LCD & TDE HMI visualizer + V9.1 series capacities (`v0.7.1`)
- [x] `L7.2.1` UDFBlockFigure recovery, `MessageLineRTF` decoding, linked message blocks, HMI enum mapping, top-level LCD/TDE tab, and LAD pin wiring (`v0.7.2`, `06e97ea`)
- [x] `L7.2.2` Real message dynamic control-code reference resolution and actual-size FBD SVG de-overlap padding (`v0.7.3`, `b1882cb`)
- [x] `L7.2.3` Legacy `MessageLine` 4x12 decoding, dynamic LCD backlights, and clickable LCD tint previews (`v0.7.4`, `fe1af4d`, `30b5b41`)
- [x] `L7.3` IEC 61131-3 `IL` visualizer & `.il` export (`render_il.py`), conditional `SFC (Inferred)` / `SFC (Inferido)` GRAFCET views (`render_sfc.py`), Copy ST/IL buttons, and `smoke_test.py` `--local`/`--live` modes (`v0.8.0`, `cdaa637`, `d8110c7`, `805b9d3`)
- [x] `L7.4` 0BA8 VM & Modbus TCP reference card, V9.1 Network View link colors & legend, `OA010` on-board AI/DI pin-overlap lint (`lint.py`), and SFC ISA-101 theme/GRAFCET geometry fixes (`v0.8.1`, `5fd3f72`)
- [x] `L7.5` Embedded UDF sub-diagram extraction (`parser_lsc.py`) and click-to-jump drill-down (`render_svg.py`, `render_html.py`) (`v0.8.2`, `ef41a85`)
- [x] `L9.1` SFC SVG bilingual `data-en`/`data-es` live switching (`render_sfc.py`, `render_html.py`) and dynamic even `step_w` step-box sizing (`v0.8.3`, `15ede68`, `15f8862`)
- [x] `L9.2` Backfill `docs/TODO.md` (`v0.7.2`–`v0.8.3`) and add `.sfc-svg` overflow & mixed-language title guard to `scripts/visual_verify.py` (`f881603`)
- [x] `L9.3` Add clean-room `docs/LOGO_FORMAT.md` and `docs/LOGO_PROGRAMMING_GUIDE.md`, and chain a second `TON` timer (`B006`) in `pump_control_fbd` so `visual_verify.py` actively exercises `.sfc-svg` in EN & ES
- [x] `L10.1` (`2326620`, `525e162`) Client-side interactive LOGO! Web UI simulator (`web/sim_core.js`, bilingual ISA-101 Simulate panel, live FBD/LAD power-flow highlights, live LCD Message Text + `M25`/`M28`/`M29` backlight sync; `16/16` Node + `116/116` Pytest + `17/17` smoke + `26/26` headless Chromium)
- [x] `L10.2` (`9e9777c`) Rebuilt built-in `motor_starter_kop` demo with 10 real KOP blocks/wires across 3 rungs (valid LAD/FBD/ST + live seal-in latch) and fixed Light Mode `.hmi-bezel-card` backlight pill contrast (`#eef2f7` text, `#7c8ba1` border)
- [x] `L10.3` (`3d9868b`) Made outer `.hmi-bezel-card` theme-aware across Light and Dark modes (keeping only the inner `.hmi-lcd-wrap` physical LCD bezel dark) and harmonized Simulate mini-LCD framing
- [x] `L10.1c` Pure modular refactor splitting `web/sim_core.js` and Simulate UI into `web/sim_core.js`, `web/sim_adapter_logo.js`, and `web/sim_panel.js` per `docs/SIM_ARCHITECTURE.md` before sibling rollout
- [x] `L10.4` Generic retriggerable off-delay/pre-warning timer primitive (`OFF_DELAY_PREWARN`) in vendor-agnostic `web/sim_core.js`, LOGO! `STAIR` adapter mapping + real `StairsSwitchParameter` warning timer decoding (`time`, `warn_at`, `warn_time`), and `MSG` SVG badge newline flattening/wrapping fix preserving `[BAR:...]` tokens
- [x] `L10.5` Security, redaction, UTF-8/SVG hardening & bundle sync: UTF-16/UTF-32 DTD/entity XML defense, recursive secret-token redaction, surrogate/non-character filtering, CSV formula neutralization, shared cumulative ZIP decompression budget, StairsSwitch 0ms/nested sub-timer and SVG edge-case fixes, sandboxed iframe + dossier CSP + LCD restore, and rebuilt `open_zba.zip` parity tests
- [x] `L10.6` Deterministic PLC core & cross-vendor `SimProgramIR` contract: last-write-wins coils + `SET_COIL`/`RESET_COIL`, implicit dependency scan order with memory-boundary cycle breaking, structured `sourcePin` outputs, symbolic/0-based/dot/colon tag registry, IEC dual-clock `CTUD`, pulse/timer/analog math fixes, retentive `MOVE`, cached `postScanHook`, configurable panel scan interval/analog metadata, and 36/36 Node regression tests
- [x] `L10.7` LOGO! adapter fidelity: per-diagram `canonicalizeParamRefs` restricted to reference-capable keys, complete `.lma`/`.lsc` numeric pin tables (`TOF`/`TONR`/`WIPE`/`OFF_DELAY_PREWARN`/`RS`/`SR`/`PULSE`/`AMUX`), standalone UDF `IN`/`OUT` digital ranges with embedded UDF sub-diagram skipping, open-connector `X` and unnamed key isolation from physical outputs, and RTF/LCD interpolation fidelity (escape-preserving `rtfToLines`, seconds-formatted `Ta`/`ET`, bare counter refs, `[BAR:]` bargraphs) with 43/43 Node regression tests
- [x] `L10.7b` Split `exactIdMap` and `sourceIdMap` in `PlcSimEngine.loadIR()` (`web/sim_core.js`) so duplicate `sourceId` values across multi-diagram projects cannot hijack edges
- [x] `L10.7c` Split `.github/workflows/pages.yml` into `build` and `deploy` jobs with `cancel-in-progress: false` to prevent duplicate `github-pages` artifacts on re-runs
- [x] `L10.8` Active-diagram simulator scope, generic `SINK` opcode and LOGO! LCD arrows: multi-diagram projects simulate only the selected diagram via a compact toolbar selector, Block Explorer diagram clicks sync the selection, and SVG/LAD highlights are scoped to the active diagram card; `SINK` terminates open connectors without writing I/O or appearing in `unsupportedBlocks`/`entryBlocks`; LCD arrow control bytes `\u0080`–`\u0083` decode to `↑`/`↓`/`←`/`→`; 45/45 Node regression tests
- [x] `L10.9` Automated simulator E2E coverage: headless Chromium checks for single-diagram picker hiding, LCD teardown restore, live Compact/Theme/Language toggles during Run, and sandboxed export downloads; Node behavioral E2E tests for STAIR lifecycle, scoped EN/DE `SINK`/LCD arrows, and analog `AMATH`→MSG/backlight pipelines; optional `--sim` sample-corpus runner with Node `loadLogoProgram()` 5×50 ms scans and exception/NaN/I/O summary counts; 48/48 Node regression tests

## Known Limitations / Backlog
- Protected `0x77 0x71` (LOGO! 8.3/8.4/9.0+) archives remain metadata-only (`OA004`) by clean-room policy.
