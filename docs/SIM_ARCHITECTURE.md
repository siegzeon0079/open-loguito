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
    unsupported:    [...]
  },
  postScanHook(snapshot, state) // optional vendor callback
}
```

- `nodes`: Canonical execution nodes with explicit `id`, `kind`, `op`, normalized `params`, `inputs`, and optional `initialState`.
- `edges`: Directed signal/power-flow connections (`from` -> `to` on `pin`, with `inverted` negation flag and optional `visualCut` marker for sheet-break rendering stubs).
- `io`: Discovered I/O and diagnostic sets (`digitalInputs`, `digitalOutputs`, `analogInputs`, `analogOutputs`, `markers`, `unsupported`).
- `postScanHook(snapshot, state)`: Optional hook invoked at the end of each scan cycle to compute vendor-specific derived state (for example, HMI message interpolation or 3D motion frame emission).

#### Canonical IEC 61131-3 Primitives (`PlcSimEngine`)

- **Logic & Ladder:** `POWER_RAIL`, `CONTACT`, `NC_CONTACT`, `COIL`, `AND`, `NAND`, `OR`, `NOR`, `XOR`, `NOT`, `R_TRIG`, `F_TRIG`
- **Latches & Relays:** `RS`, `SR`, `TOGGLE`, `WIPING`
- **Deterministic `dtMs` Timers:** `TON`, `TOF`, `TON_TOF`, `TONR`, `TP`, `ASYNC_PULSE`, `OFF_DELAY_PREWARN` (retriggerable off-delay with optional pre-warning blink window)
- **Counters:** `CTU`, `CTD`, `CTUD`
- **Analog & Math:** `ACMP`, `ATHR`, `AAMP`, `AMUX`, `AMATH`
- **Fallback:** `UNSUPPORTED` nodes with manual-override support so downstream logic remains testable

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
  - Translates `.lsc` / `.lld` / `.lma` diagrams into `SimProgramIR`, handling native KOP `POWER_RAIL` / `CONTACT` / `COIL` bindings, `is_cut` visual stubs, `C*` / `F*` cursor and TDE keys, `.lma` numeric `CTUD` pins (`"0"`, `"1"`, `"2"`), dynamic block-reference analog parameters, and `STAIR` mapping onto the generic `OFF_DELAY_PREWARN` timer (`time`, `warn_at`, `warn_time`).
  - Provides `postScanHook` for LOGO! Message Text (`[B002.Ta]` / block-reference) interpolation and `M25` / `M28` / `M29` LCD backlight state.
- **Future Sibling Adapters:**
  - `web/sim_adapter_smc2.js` (`open-smc2`, with optional `postMessage` `sim_frame` hook to `smc2-3d-viewer`)
  - `web/sim_adapter_ab.js` (`open-ab`)
  - `web/sim_adapter_zap.js` (`open-zap`)
  - `web/sim_adapter_awl.js` (`open-awl`)

---

### Layer 3 — `web/sim_panel.js` (Reusable ISA-101 Simulate UI Controller)

`web/sim_panel.js` encapsulates the reusable ISA-101.01 Simulate UI and timer lifecycle so `web/app.js` stays minimal:

- Owns the collapsible Simulate bar (`Run` / `Pause`, `Step`, `Reset`, `scanCount`, `simTimeMs`).
- Auto-generates digital input toggles, analog input sliders with numeric readouts, output LEDs, and Manual Override controls from `snapshot`.
- Manages the `setInterval` scan loop and deterministic teardown on demo switch, archive load, or toggle-off.
- Delegates diagram and custom-panel updates through two clean callbacks:
  - `onHighlightDiagram(snapshot)` — Energize/de-energize blocks, contacts, coils, and wires in the active FBD/LAD SVG.
  - `onCustomView(snapshot)` — Update inspector-specific views (such as the LOGO! LCD preview or 3D viewer bridge).

---

## Migration Plan

1. **Current `L10.1` Baseline (`open-loguito`):**
   - `web/sim_core.js` currently includes both the scan engine and the LOGO! program loader (`loadLogoProgram`), while `web/app.js` houses the Simulate UI controller alongside shell/diagram bindings.
2. **Pure Refactor `L10.1c` (`open-loguito`):**
   - Split `web/sim_core.js` and the Simulate UI cleanly into:
     - `web/sim_core.js` (pure vendor-agnostic `PlcSimEngine` + `SimProgramIR`)
     - `web/sim_adapter_logo.js` (thin LOGO! translator + LCD `postScanHook`)
     - `web/sim_panel.js` (reusable ISA-101 Simulate UI controller)
   - Keep **zero behavior change**, preserving all Node unit tests, Pytest suites, smoke tests, and headless Chromium visual checks.
3. **Sibling Rollout:**
   - Copy `web/sim_core.js` and `web/sim_panel.js` byte-for-byte into `open-smc2`, `open-ab`, `open-zap`, and `open-awl`, pairing each with its own `web/sim_adapter_<vendor>.js`.
