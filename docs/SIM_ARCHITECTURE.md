# Modular Client-Side Simulator Architecture

This document defines the 3-layer modular simulator architecture designed for byte-for-byte reuse across all five offline PLC inspector web applications (`open-loguito`, `open-smc2`, `open-ab`, `open-zap`, and `open-awl`).

---

## Design Goals

1. **Zero external dependencies:** Pure ES/browser JavaScript (no `package.json`, no `node_modules`, no build step) and zero DOM access in the execution core.
2. **Deterministic scan-cycle semantics:** Explicit `step(dtMs)` progression with deterministic timers, edge triggers, latches, counters, and feedback handling.
3. **Strict separation of concerns:** Vendor-specific file formats, quirks, and custom HMI views live in thin per-inspector adapters rather than inside the scan engine or the shared UI panel.
4. **ISA-101.01 UI consistency:** A single reusable Simulate bar and I/O control panel shared across all sibling inspectors.

---

## 3-Layer Architecture

```text
+-------------------------------------------------------------------+
| Layer 3: web/sim_panel.js                                         |
| Reusable ISA-101 Simulate UI Controller                           |
| - Run/Pause, Step, Reset, scanCount, simTimeMs, setInterval       |
| - Digital toggles, Analog sliders, Output LEDs, Manual Overrides  |
| - Delegates onHighlightDiagram(snapshot) & onCustomView(snapshot) |
+---------------------------------+---------------------------------+
                                  |
                                  v
+-------------------------------------------------------------------+
| Layer 2: web/sim_adapter_<vendor>.js (~150-300 LOC)               |
| Thin Per-Inspector Translator & Optional postScanHook             |
| - Translates parsed dossier JSON -> Canonical SimProgramIR        |
| - open-loguito: sim_adapter_logo.js                               |
| - siblings: sim_adapter_smc2.js, _ab.js, _zap.js, _awl.js         |
+---------------------------------+---------------------------------+
                                  |
                                  v
+-------------------------------------------------------------------+
| Layer 1: web/sim_core.js (byte-for-byte shared)                   |
| Vendor-Agnostic IEC 61131-3 Scan Engine (PlcSimEngine)            |
| - Zero vendor logic, zero DOM, zero npm dependencies              |
| - Canonical SimProgramIR + deterministic step(dtMs)               |
+-------------------------------------------------------------------+
```

### Layer 1 — `web/sim_core.js` (Vendor-Agnostic Engine, Byte-for-Byte Shared)

`web/sim_core.js` contains **zero vendor logic**, **zero DOM references**, and **zero npm dependencies**. It is intended to be copied byte-for-byte across all five offline PLC inspectors and run identically in Node (`node --test`) and in the browser.

#### Canonical `SimProgramIR`

```js
{
  nodes: [
    { id, kind, op, params, inputs, initialState }
  ],
  edges: [
    { id, from, to, pin, inverted, visualCut? }
  ],
  io: {
    digitalInputs:  [...],
    digitalOutputs: [...],
    analogInputs:   [...],
    analogOutputs:  [...],
    markers:        [...],
    unsupported:    [...],
    analogMeta: { [addr]: { min, max, step } } // optional UI slider hints
  },
  divZeroValue: 0, // optional analog divide-by-zero result (vendor adapters may override)
  postScanHook(snapshot, state) // optional vendor callback
}
```

- `nodes`: Canonical execution nodes with explicit `id`, `kind`, `op`, normalized `params`, `inputs`, and optional `initialState`.
- `edges`: Directed signal/power-flow connections (`from` -> `to` on `pin`, with optional `sourcePin` for structured FB outputs, `inverted` negation flag, and optional `visualCut` marker for sheet-break rendering stubs).
- `io`: Discovered I/O and diagnostic sets. Every declared tag is accepted verbatim (symbolic, 0-based, dot, or colon forms); undeclared simple prefix-range addresses fall back to the built-in ranges. `analogMeta` optionally supplies slider `min` / `max` / `step` per analog address.
- `divZeroValue`: Configurable analog divide-by-zero/non-finite fallback. The vendor-agnostic default is `0`; a vendor adapter may pass its own value.
- `postScanHook(snapshot, state)`: Optional hook executed once per `loadIR()` / `reset()` / `step()` / `setInput()` state change. Its result is cached so read-only `getSnapshot()` UI calls never re-run vendor logic.

#### Deterministic Scan Semantics

- The scan order is a Kahn topological sort over explicit wires plus implicit dependencies from block-reference parameters (`on`, `off`, `v1`..`v4`, and `[Block]` tokens) and prior-rung coil writers feeding later contacts.
- Cycles are broken preferentially at state/memory boundaries (latches, timers, counters, coils, and `Q`/`M` feedback), so combinational readers consume the previous scan state. This preserves one-scan marker edge pulses and seal-in latch behavior.
- Standard `COIL`, `Q`, and `M` digital assignments use PLC last-write-wins semantics. `SET_COIL` and `RESET_COIL` are retentive and only write their address while their rung is energized.
- Structured FB outputs are resolved through `edge.sourcePin`: `ET`/`ACC` return elapsed milliseconds, `TT` returns timer-running state, `CV` returns the counter value, and `QD` returns count-down-done; `Q`, `DN`, and `QU` return the block output.
- `CTUD` supports both cross-vendor modes: distinct IEC `CU` and `CD` clock inputs with independent edge tracking, or a single-clock count input plus `DIR` pin / `dir` parameter for vendor counter behavior.
- `loadIR()` resolves edges against `exactIdMap` first and falls back to `sourceId` only when unique; duplicate `sourceId` values across multi-diagram projects are marked ambiguous and never hijack edges.

#### Canonical IEC 61131-3 Primitives (`PlcSimEngine`)

- **Logic & Ladder:** `POWER_RAIL`, `CONTACT`, `NC_CONTACT`, `COIL`, `SET_COIL`, `RESET_COIL`, `AND`, `NAND`, `OR`, `NOR`, `XOR`, `NOT`, `R_TRIG`, `F_TRIG`
- **Latches & Relays:** `RS`, `SR`, `TOGGLE`, `WIPING`
- **Deterministic `dtMs` Timers:** `TON`, `TOF`, `TON_TOF`, `TONR`, `TP`, `APULSE`, `SPULSE`, `PULSEGEN`, `OFF_DELAY_PREWARN` (retriggerable off-delay with optional pre-warning blink window)
- **Counters:** `CTU`, `CTD`, `CTUD` (IEC dual-clock or vendor single-clock `DIR`)
- **Analog & Math:** `ACMP`, `ATHR`, `AAMP`, `AMUX` (four fixed slots), `AMATH` (wired-slot substitution and scientific notation), `MOVE` (retentive enable)
- **Fallback & Termination:** `UNSUPPORTED` nodes with manual-override support so downstream logic remains testable; `SINK` terminates a wire (returns `asBool(wiredInput)`, never writes any I/O address, and never appears in `unsupportedBlocks` or `entryBlocks`)

#### Public API

- `loadIR(ir)` — Load a canonical `SimProgramIR` program and reset scan state.
- `step(dtMs)` — Execute one deterministic scan cycle advancing simulation time by `dtMs`.
- `reset()` — Reset all internal block states, latches, timers, counters, and scan counters.
- `setInput(addr, val)` — Set a digital (`boolean`) or analog (`number`) input value.
- `setManualOverride(id, val)` — Force the output of an `UNSUPPORTED` (or overridden) node.
- `clearManualOverride(id)` — Remove a manual override on a node.
- `getSnapshot()` — Return an immutable snapshot of I/O states, node states, wire states, overrides, `scanCount`, `simTimeMs`, and any `postScanHook` outputs.

---

### Layer 2 — `web/sim_adapter_<vendor>.js` (Thin Per-Inspector Translator, ~150–300 LOC)

Each inspector ships a small vendor adapter that translates its parsed dossier JSON into `SimProgramIR` and optionally provides a `postScanHook`:

- **`web/sim_adapter_logo.js` (`open-loguito`):**
  - Translates `.lsc` / `.lld` / `.lma` diagrams into `SimProgramIR`, handling native KOP `POWER_RAIL` / `CONTACT` / `COIL` bindings, `is_cut` visual stubs, `C*` / `F*` cursor and TDE keys, `.lma` numeric connector tables (`CTUD` `"0"` → `R`, `"1"` → `CU`, `"2"` → `DIR`; plus `TOF`/`TONR`/`WIPE`/`OFF_DELAY_PREWARN` `"0"` → `IN`, `"1"` → `R`; `RS`/`SR` `"0"` → `S`, `"1"` → `R`; `PULSE` `"0"` → `IN`, `"1"` → `R`; `AMUX` `"0"` → `EN`, `"1"` → `S1`, `"2"` → `S2`), per-diagram parameter reference canonicalization restricted to `on`/`off`/`v1`–`v4`/`sp`/`kc`, standalone UDF `IN`/`OUT` digital ranges (embedded `kind === "udf"` definition sub-diagrams are skipped in multi-diagram projects), open-connector `X` mapped to the generic `SINK` opcode (never writing physical I/O) and unnamed key blocks kept as unsupported manual-overridable sinks, RTF/LCD Message Text interpolation (`Ta`/`ET` in seconds, bare counter counts, `[BAR:]` bargraphs, and arrow control-byte glyphs `\u0080`–`\u0083` → `↑`/`↓`/`←`/`→`), dynamic block-reference analog parameters, the vendor `divZeroValue`, and `STAIR` mapping onto the generic `OFF_DELAY_PREWARN` timer (`time`, `warn_at`, `warn_time`).
  - Provides `postScanHook` for LOGO! Message Text (`[B002.Ta]` / block-reference) interpolation and `M25` / `M28` / `M29` LCD backlight state.
- **Future Sibling Adapters:**
  - `web/sim_adapter_smc2.js` (`open-smc2`, with optional `postMessage` `sim_frame` hook to `smc2-3d-viewer`)
  - `web/sim_adapter_ab.js` (`open-ab`)
  - `web/sim_adapter_zap.js` (`open-zap`)
  - `web/sim_adapter_awl.js` (`open-awl`)

---

### Layer 3 — `web/sim_panel.js` (Reusable ISA-101 Simulate UI Controller)

`web/sim_panel.js` encapsulates the reusable ISA-101.01 Simulate UI and timer lifecycle so `web/app.js` stays minimal:

- Owns the collapsible Simulate bar (`Run` / `Pause`, `Step`, `Reset`, `scanCount`, `simTimeMs`) with a configurable `options.scanIntervalMs` (default `50`).
- Auto-generates digital input toggles, analog input sliders with numeric readouts (`io.analogMeta` `min` / `max` / `step`, default `0..1000` step `1`), output LEDs, and Manual Override controls from `snapshot`.
- Manages the `setInterval` scan loop and deterministic teardown on demo switch, archive load, or toggle-off.
- Delegates diagram and custom-panel updates through two clean callbacks:
  - `onHighlightDiagram(snapshot)` — Energize/de-energize blocks, contacts, coils, and wires only inside the active diagram card, so highlights never bleed onto sibling variant cards in multi-diagram archives.
  - `onCustomView(snapshot)` — Update inspector-specific views (such as the LOGO! LCD preview or 3D viewer bridge).
- In `web/app.js`, multi-diagram projects expose a compact toolbar diagram `<select>` (shown only when more than one non-UDF diagram exists) and pass a single-diagram scoped copy of the dossier JSON to the engine factory; Block Explorer diagram clicks and `[data-jump-diagram]` jumps keep the selector and active highlight card synchronized.

---

## Modularity Ceiling & Pages Regression Gates

- Every `.py`, `.js`, and `.css` file under `src/`, `web/`, and `scripts/` must stay at or below 400 lines. `web/index.html` must stay at or below 200 lines. Split large files by responsibility while preserving stable facade entrypoints and the browser's ordered classic-script loading model.
- Keep the three simulator layers distinct: `sim_core` and `sim_panel` remain vendor-agnostic, while LOGO!-specific dossier lowering and LCD/backlight mapping stay in `sim_adapter_logo`.
- Run both `scripts/visual_verify.py` and `scripts/visual_verify_playwright.py` in headless Chrome/Chromium at 1280x800. The gate must exercise built-in demos, viewer tabs, simulator transport and forces, a local dossier upload and export, plus live theme/layout/language changes.
- Preserve the Pages shell's offline and CSP contract: no new external scripts, no inline event handlers, no `eval`/`new Function`, and no dossier exfiltration. Check CSP behavior through blob-backed viewer documents and any `srcdoc` frames; embedded dossier chrome must remain hidden and its theme, layout, and language must track the outer shell.
- The complete browser run must finish with zero console errors, page errors, CSP violations, failed requests, or 4xx/5xx responses. Save visual evidence outside the repository worktree.

---

## Sibling Rollout Checklist

`open-loguito v0.10.0` is the frozen gold master for the 3-layer simulator architecture. When rolling out interactive simulation to a sibling offline PLC inspector (`open-smc2`, `open-ab`, `open-zap`, `open-awl`):

1. **Copy shared core & UI:** Copy `web/sim_core.js` and `web/sim_panel.js` byte-for-byte into the sibling repository.
2. **Implement vendor adapter:** Create a thin `web/sim_adapter_<vendor>.js` translating the sibling's parsed dossier JSON into canonical `SimProgramIR` (plus an optional `postScanHook` for custom HMI/3D views).
3. **Load scripts in order:** In `web/index.html`, load `sim_core.js` → `sim_adapter_<vendor>.js` → `sim_panel.js` → `app.js` (with `?v=<version>` cache-busters).
4. **Wire `SimPanel` in `web/app.js`:** Call `SimPanel.createSimPanel({ document, window, lang, i18n, analogUnsupportedOps, createEngine, onHighlightDiagram, onCustomView })`, scoping multi-diagram projects to the active diagram.
5. **Verify purity & gates:** Confirm zero vendor or DOM strings in `web/sim_core.js`, zero vendor strings in `web/sim_panel.js`, and pass `node --test`, `ruff`, `pytest`, `smoke_test.py`, and `visual_verify.py`.
