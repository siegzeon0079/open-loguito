import test from "node:test";
import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";
import vm from "node:vm";
import { fileURLToPath } from "node:url";

import {
  PlcSimEngine,
  loadIR,
  parseDurationMs,
  evaluateMathFormula,
} from "../web/sim_core.js";
import {
  adaptLogoProgram,
  loadLogoProgram,
  rtfToLines,
  OPCODE_ALIASES,
} from "../web/sim_adapter_logo.js";
import {
  SimPanel,
  createSimPanel,
  DEFAULT_I18N,
} from "../web/sim_panel.js";

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const demoDir = path.resolve(__dirname, "../web/demos");

function makeEngine(blocks, connections = [], extra = {}) {
  const engine = new PlcSimEngine();
  engine.loadIR(adaptLogoProgram({ blocks, connections, ...extra }));
  return engine;
}

function wire(source_block, target_block, target_pin = "", extra = {}) {
  return { source_block, target_block, target_pin, source_pin: "", negate: false, ...extra };
}

function stepN(engine, count, dt = 50) {
  let snap = engine.getSnapshot();
  for (let i = 0; i < count; i++) snap = engine.step(dt);
  return snap;
}

test("exports are available and duration parsing is deterministic", () => {
  assert.equal(typeof PlcSimEngine, "function");
  assert.equal(typeof loadLogoProgram, "function");
  assert.equal(OPCODE_ALIASES.PULSE_RELAY, "PULSE");
  assert.equal(parseDurationMs("5s"), 5000);
  assert.equal(parseDurationMs("500ms"), 500);
  assert.equal(parseDurationMs("T#1.5s"), 1500);
  assert.equal(parseDurationMs("01:30"), 90000);
  assert.equal(parseDurationMs("250"), 250);
});

test("step guards invalid dt and reset restores deterministic runtime state", () => {
  const engine = makeEngine(
    [{ id: "T1", opcode: "TON", params: { time: "100ms" } }],
    [wire("I1", "T1", "Trg")],
  );
  engine.setInput("I1", true);
  const snap = engine.step();
  assert.equal(snap.scanCount, 1);
  assert.equal(snap.simTimeMs, 50);
  assert.equal(snap.blockStates.T1.etMs, 50);
  for (const bad of [0, -1, NaN, Infinity, "50"]) {
    assert.throws(() => engine.step(bad));
  }
  assert.equal(engine.getSnapshot().scanCount, 1);
  engine.step(50);
  assert.equal(engine.getSnapshot().blockOutputs.T1, true);
  engine.reset();
  const reset = engine.getSnapshot();
  assert.equal(reset.scanCount, 0);
  assert.equal(reset.simTimeMs, 0);
  assert.equal(reset.blockOutputs.T1, false);
  assert.equal(reset.blockStates.T1.etMs, 0);
  assert.equal(reset.digital.I1, false);
});

test("logic gates support inverted pins and unconnected input defaults", () => {
  const engine = makeEngine([
    { id: "AND1", opcode: "AND" },
    { id: "NAND1", opcode: "NAND" },
    { id: "OR1", opcode: "OR" },
    { id: "NOR1", opcode: "NOR" },
    { id: "XOR1", opcode: "XOR" },
    { id: "NOT1", opcode: "NOT" },
  ], [
    wire("I1", "AND1", "0"),
    wire("I2", "AND1", "1"),
    wire("I1", "NAND1", "0"),
    wire("I2", "NAND1", "1"),
    wire("I1", "OR1", "0"),
    wire("I1", "NOR1", "0"),
    wire("I1", "XOR1", "0"),
    wire("I2", "XOR1", "1"),
    wire("I1", "NOT1", "0"),
  ]);
  engine.setInput("I1", true);
  engine.setInput("I2", false);
  let snap = engine.step();
  assert.equal(snap.blockOutputs.AND1, false);
  assert.equal(snap.blockOutputs.NAND1, true);
  assert.equal(snap.blockOutputs.OR1, true);
  assert.equal(snap.blockOutputs.NOR1, false);
  assert.equal(snap.blockOutputs.XOR1, true);
  assert.equal(snap.blockOutputs.NOT1, false);

  engine.setInput("I2", true);
  snap = engine.step();
  assert.equal(snap.blockOutputs.AND1, true);
  assert.equal(snap.blockOutputs.NAND1, false);
  assert.equal(snap.blockOutputs.XOR1, false);
  assert.equal(snap.blockOutputs.NOT1, false);

  // AND/NAND missing pins behave as neutral true when at least one pin is wired.
  const defaults = makeEngine([
    { id: "A", opcode: "AND" },
    { id: "N", opcode: "NAND" },
    { id: "O", opcode: "OR" },
    { id: "NOR_DEF", opcode: "NOR" },
    { id: "X", opcode: "XOR" },
    { id: "NAND_NEG", opcode: "NAND" },
  ], [
    wire("I1", "A", "0"),
    wire("I1", "N", "0"),
    wire("I1", "O", "0"),
    wire("I2", "NOR_DEF", "0"),
    wire("I1", "X", "0"),
    wire("I1", "NAND_NEG", "0", { negate: true }),
  ]);
  defaults.setInput("I1", true);
  snap = defaults.step();
  assert.equal(snap.blockOutputs.A, true);
  assert.equal(snap.blockOutputs.N, false);
  assert.equal(snap.blockOutputs.O, true);
  assert.equal(snap.blockOutputs.NOR_DEF, true);
  assert.equal(snap.blockOutputs.X, true);
  assert.equal(snap.blockOutputs.NAND_NEG, true);
});

test("edge gates, triggers, latches, pulse relay and cyclic feedback", () => {
  const engine = makeEngine([
    { id: "AE", opcode: "AND_EDGE" },
    { id: "NE", opcode: "NAND_EDGE" },
    { id: "RT", opcode: "R_TRIG" },
    { id: "FT", opcode: "F_TRIG" },
    { id: "RS", opcode: "RS" },
    { id: "SR", opcode: "SR" },
    { id: "PR", opcode: "PulseRelay" },
  ], [
    wire("I1", "AE", "0"),
    wire("I1", "NE", "0"),
    wire("I1", "RT", "0"),
    wire("I1", "FT", "0"),
    wire("I1", "RS", "S"),
    wire("I2", "RS", "R"),
    wire("I1", "SR", "S"),
    wire("I2", "SR", "R"),
    wire("I1", "PR", "Trg"),
    wire("I2", "PR", "R"),
  ]);
  engine.setInput("I1", true);
  let snap = engine.step();
  assert.equal(snap.blockOutputs.AE, true);
  assert.equal(snap.blockOutputs.NE, false);
  assert.equal(snap.blockOutputs.RT, true);
  assert.equal(snap.blockOutputs.FT, false);
  assert.equal(snap.blockOutputs.RS, true);
  assert.equal(snap.blockOutputs.SR, true);
  assert.equal(snap.blockOutputs.PR, true);

  snap = engine.step();
  assert.equal(snap.blockOutputs.AE, false);
  assert.equal(snap.blockOutputs.RT, false);

  engine.setInput("I2", true);
  snap = engine.step();
  assert.equal(snap.blockOutputs.RS, false);
  assert.equal(snap.blockOutputs.SR, true); // set-dominant
  assert.equal(snap.blockOutputs.PR, false);

  // Falling input produces a one-scan F_TRIG pulse.
  engine.setInput("I1", false);
  snap = engine.step();
  assert.equal(snap.blockOutputs.FT, true);

  // RS reset-dominant and SR set-dominant when both inputs are active.
  engine.setInput("I1", true);
  snap = engine.step();
  assert.equal(snap.blockOutputs.RS, false);
  assert.equal(snap.blockOutputs.SR, true);

  // Self-holding feedback through an OR block: I1 starts, I2 holds Q1.
  const feedback = makeEngine([
    { id: "OR1", opcode: "OR" },
    { id: "Q1", opcode: "Q" },
  ], [
    wire("I1", "OR1", "0"),
    wire("Q1", "OR1", "1"),
    wire("OR1", "Q1", ""),
  ]);
  feedback.setInput("I1", true);
  snap = feedback.step();
  assert.equal(snap.blockOutputs.Q1, true);
  assert.equal(snap.digital.Q1, true);
  feedback.setInput("I1", false);
  snap = feedback.step();
  assert.equal(snap.blockOutputs.Q1, true);
  assert.equal(snap.digital.Q1, true);
});

test("timers TON, TOF, TON/TOF, TONR, TP and WIPE step deterministically", () => {
  const engine = makeEngine([
    { id: "TON1", opcode: "TON", params: { time: "100ms" } },
    { id: "TOF1", opcode: "TOF", params: { time: "100ms" } },
    { id: "COMB", opcode: "TON_TOF", params: { on: "100ms", off: "100ms" } },
    { id: "TONR1", opcode: "TONR", params: { time: "100ms" } },
    { id: "TP1", opcode: "TP", params: { time: "100ms" } },
    { id: "WIPE1", opcode: "WipingRelay", params: { time: "100ms" } },
  ], [
    wire("I1", "TON1", "Trg"),
    wire("I1", "TOF1", "Trg"),
    wire("I1", "COMB", "Trg"),
    wire("I1", "TONR1", "Trg"),
    wire("I1", "TP1", "Trg"),
    wire("I1", "WIPE1", "Trg"),
    wire("I2", "TONR1", "R"),
  ]);
  engine.setInput("I1", true);
  let snap = engine.step();
  assert.equal(snap.blockOutputs.TON1, false);
  assert.equal(snap.blockOutputs.TOF1, true);
  assert.equal(snap.blockOutputs.COMB, false);
  assert.equal(snap.blockOutputs.TONR1, false);
  assert.equal(snap.blockOutputs.TP1, true);
  assert.equal(snap.blockOutputs.WIPE1, true);
  assert.equal(snap.blockStates.TON1.etMs, 50);
  assert.equal(snap.blockStates.TP1.etMs, 0);

  snap = engine.step();
  assert.equal(snap.blockOutputs.TON1, true);
  assert.equal(snap.blockOutputs.COMB, true);
  assert.equal(snap.blockOutputs.TONR1, true);
  assert.equal(snap.blockOutputs.TP1, true);
  assert.equal(snap.blockOutputs.WIPE1, true);
  assert.equal(snap.blockStates.TP1.etMs, 50);

  snap = engine.step();
  assert.equal(snap.blockOutputs.TP1, false);
  assert.equal(snap.blockOutputs.WIPE1, false);

  // Retentive timer holds elapsed time when input falls.
  engine.setInput("I1", false);
  snap = engine.step();
  assert.equal(snap.blockOutputs.TON1, false);
  assert.equal(snap.blockStates.TON1.etMs, 0);
  assert.equal(snap.blockOutputs.TOF1, true);
  assert.equal(snap.blockOutputs.COMB, true);
  assert.equal(snap.blockOutputs.TONR1, true);
  assert.equal(snap.blockStates.TONR1.etMs, 100);

  snap = engine.step();
  assert.equal(snap.blockOutputs.TOF1, false);
  // Off delay on combined timer also expires.
  snap = engine.step();
  assert.equal(snap.blockOutputs.COMB, false);

  engine.setInput("I2", true);
  snap = engine.step();
  assert.equal(snap.blockOutputs.TONR1, false);
  assert.equal(snap.blockStates.TONR1.etMs, 0);
});

test("generic retriggerable off-delay timer supports optional pre-warning blink", () => {
  const ir = {
    nodes: [
      { id: "I1", kind: "input", op: "I", params: {} },
      { id: "I2", kind: "input", op: "I", params: {} },
      { id: "OD1", kind: "timer", op: "OFF_DELAY_PREWARN", params: { time: "200ms", warn_at: "100ms", warn_time: "50ms" } },
      { id: "OD2", kind: "timer", op: "OFF_DELAY_PREWARN", params: { time: "200ms" } },
    ],
    edges: [
      { id: "e1", from: "I1", to: "OD1", pin: "Trg", inverted: false },
      { id: "e2", from: "I1", to: "OD2", pin: "Trg", inverted: false },
      { id: "e3", from: "I2", to: "OD1", pin: "R", inverted: false },
    ],
    io: { digitalInputs: ["I1", "I2"], digitalOutputs: [], analogInputs: [], analogOutputs: [], markers: [], unsupported: [] },
  };
  const engine = loadIR(ir);
  assert.deepEqual(engine.unsupportedBlocks, []);
  assert.equal(engine.blocks.find((b) => b.id === "OD1").kind, "timer");

  // Held-high input keeps output on and resets elapsed time.
  engine.setInput("I1", true);
  assert.equal(engine.step(50).blockOutputs.OD1, true);
  assert.equal(engine.step(50).blockOutputs.OD1, true);
  assert.equal(engine.step(50).blockStates.OD1.etMs, 0);
  assert.equal(engine.step(50).blockOutputs.OD2, true);

  // Falling edge starts off-delay; pre-warning blinks low for warn_time at T - warn_at.
  engine.setInput("I1", false);
  let snap = engine.step(50);
  assert.equal(snap.blockOutputs.OD1, true);
  assert.equal(snap.blockStates.OD1.etMs, 50);
  assert.equal(snap.blockOutputs.OD2, true);
  snap = engine.step(50);
  assert.equal(snap.blockStates.OD1.etMs, 100);
  assert.equal(snap.blockOutputs.OD1, false);
  assert.equal(snap.blockStates.OD1.warning, true);
  assert.equal(snap.blockOutputs.OD2, true);
  snap = engine.step(50);
  assert.equal(snap.blockStates.OD1.etMs, 150);
  assert.equal(snap.blockOutputs.OD1, true);
  assert.equal(snap.blockStates.OD1.warning, false);
  assert.equal(snap.blockOutputs.OD2, true);
  snap = engine.step(50);
  assert.equal(snap.blockStates.OD1.etMs, 0);
  assert.equal(snap.blockOutputs.OD1, false);
  assert.equal(snap.blockOutputs.OD2, false);

  // Retrigger during countdown/delay resets elapsed time and suppresses warning.
  engine.setInput("I1", true);
  assert.equal(engine.step(50).blockOutputs.OD1, true);
  engine.setInput("I1", false);
  assert.equal(engine.step(50).blockOutputs.OD1, true);
  assert.equal(engine.step(50).blockOutputs.OD1, false); // pre-warning
  engine.setInput("I1", true);
  snap = engine.step(50);
  assert.equal(snap.blockOutputs.OD1, true);
  assert.equal(snap.blockStates.OD1.etMs, 0);
  assert.equal(snap.blockStates.OD1.warning, false);
  engine.setInput("I1", false);
  snap = engine.step(50);
  assert.equal(snap.blockOutputs.OD1, true);
  assert.equal(snap.blockStates.OD1.etMs, 50);

  // Reset pin clears an active off-delay immediately.
  engine.setInput("I2", true);
  snap = engine.step(50);
  assert.equal(snap.blockOutputs.OD1, false);
  assert.equal(snap.blockStates.OD1.etMs, 0);
  engine.setInput("I2", false);
  assert.equal(engine.step(50).blockOutputs.OD1, false);
});

test("asynchronous and symmetrical pulse generators toggle on deterministic scans", () => {
  const engine = makeEngine([
    { id: "AP", opcode: "APULSE", params: { h_time: "100ms", l_time: "100ms" } },
    { id: "SP", opcode: "SPULSE", params: { time: "100ms" } },
    { id: "PG", opcode: "PulseGenerator", params: { on: "100ms", off: "100ms" } },
  ], [
    wire("I1", "AP", "Trg"),
    wire("I1", "SP", "Trg"),
    wire("I1", "PG", "Trg"),
  ]);
  engine.setInput("I1", true);
  assert.equal(engine.step().blockOutputs.AP, true);
  assert.equal(engine.step().blockOutputs.AP, true);
  const low = engine.step();
  assert.equal(low.blockOutputs.AP, false);
  assert.equal(low.blockOutputs.SP, false);
  assert.equal(low.blockOutputs.PG, false);
  assert.equal(engine.step().blockOutputs.AP, false);
  const high = engine.step();
  assert.equal(high.blockOutputs.AP, true);
  assert.equal(high.blockOutputs.SP, true);
  assert.equal(high.blockOutputs.PG, true);

  engine.setInput("I1", false);
  const stopped = engine.step();
  assert.equal(stopped.blockOutputs.AP, false);
  assert.equal(stopped.blockOutputs.SP, false);
});

test("up/down counters support thresholds, direction and reset", () => {
  const engine = makeEngine([
    { id: "CTU1", opcode: "CTU", params: { on: 3, off: 1, start: 0, min: 0, max: 10 } },
    { id: "CTUD1", opcode: "UpDownCounter", params: { on: 2, off: 1, start: 0, min: 0, max: 10 } },
  ], [
    wire("I1", "CTU1", "Cnt"),
    wire("I2", "CTU1", "R"),
    wire("I1", "CTUD1", "Cnt"),
    wire("I3", "CTUD1", "Dir"),
    wire("I2", "CTUD1", "R"),
  ]);
  const pulse = (engineRef, cycles = 1) => {
    let snap;
    for (let i = 0; i < cycles; i++) {
      engineRef.setInput("I1", true);
      snap = engineRef.step();
      engineRef.setInput("I1", false);
      snap = engineRef.step();
    }
    return snap;
  };
  let snap = pulse(engine, 2);
  assert.equal(snap.blockStates.CTU1.count, 2);
  assert.equal(snap.blockOutputs.CTU1, false);
  snap = pulse(engine, 1);
  assert.equal(snap.blockStates.CTU1.count, 3);
  assert.equal(snap.blockOutputs.CTU1, true);
  assert.equal(snap.blockStates.CTUD1.count, 3);
  assert.equal(snap.blockOutputs.CTUD1, true);

  snap = pulse(engine, 2);
  assert.equal(snap.blockStates.CTU1.count, 5);
  assert.equal(snap.blockStates.CTUD1.count, 5);

  // Direction true counts down and off threshold clears output at count 1.
  engine.setInput("I3", true);
  for (let i = 0; i < 4; i++) snap = pulse(engine, 1);
  assert.equal(snap.blockStates.CTUD1.count, 1);
  assert.equal(snap.blockOutputs.CTUD1, false);

  engine.setInput("I2", true);
  engine.step();
  snap = engine.getSnapshot();
  assert.equal(snap.blockStates.CTU1.count, 0);
  assert.equal(snap.blockStates.CTUD1.count, 0);
  assert.equal(snap.blockOutputs.CTU1, false);
  assert.equal(snap.blockOutputs.CTUD1, false);
  engine.setInput("I2", false);
  engine.step();
});

test("CTUD default max counts beyond 9999", () => {
  const engine = makeEngine(
    [{ id: "CT", opcode: "CTUD", params: { start: 9998, on: 20000 } }],
    [wire("I1", "CT", "CU")],
  );
  for (let i = 0; i < 2; i++) {
    engine.setInput("I1", true);
    engine.step(50);
    engine.setInput("I1", false);
    engine.step(50);
  }
  assert.equal(engine.getSnapshot().blockStates.CT.count, 10000);
});

test("HOURS counts operating time, resets remaining time, and clears both on RAL", () => {
  const numeric = makeEngine([
    { id: "HN", opcode: "HOURS", params: { maint: { hours: 1, minutes: 30 }, start: 0.5 } },
  ]);
  assert.equal(numeric.blockStates.HN.miMs, 5400000);
  assert.equal(numeric.blockStates.HN.otMs, 1800000);
  assert.equal(numeric.blockStates.HN.mnMs, 3600000);
  const minuteOnly = makeEngine([{ id: "HM", opcode: "HOURS", params: { maint: { minutes: 30 } } }]);
  assert.equal(minuteOnly.blockStates.HM.miMs, 1800000);

  const engine = makeEngine(
    [
      { id: "H", opcode: "HoursCounter", params: { maint: "02:00h" } },
      { id: "LCD", opcode: "MSG", params: { lines: ["[H.OT] [H.MN] [H.MI]"] } },
    ],
    [
      wire("I1", "H", "ENABLE"),
      wire("I2", "H", "RESET"),
      wire("I3", "H", "RESET_ALL"),
      wire("I4", "LCD", "EN"),
    ],
  );
  assert.deepEqual(engine.unsupportedBlocks, []);
  engine.setInput("I1", true);
  engine.setInput("I4", true);
  let snap = engine.step(3600000);
  assert.equal(snap.blockStates.H.otMs, 3600000);
  assert.equal(snap.blockStates.H.mnMs, 3600000);
  assert.equal(snap.blockStates.H.miMs, 7200000);
  assert.equal(engine._resolveSource("H", "OT"), 3600000);
  assert.equal(engine._resolveSource("H", "MN"), 3600000);
  assert.equal(engine._resolveSource("H", "MI"), 7200000);
  assert.equal(snap.lcd.text, "01:00 01:00 02:00");
  snap = engine.step(3600000);
  assert.equal(snap.blockStates.H.otMs, 7200000);
  assert.equal(snap.blockStates.H.mnMs, 0);
  assert.equal(snap.blockOutputs.H, true);

  engine.setInput("I2", true);
  snap = engine.step(50);
  assert.equal(snap.blockStates.H.otMs, 7200000);
  assert.equal(snap.blockStates.H.mnMs, 7200000);
  assert.equal(snap.blockOutputs.H, false);

  engine.setInput("I2", false);
  engine.setInput("I3", true);
  snap = engine.step(50);
  assert.equal(snap.blockStates.H.otMs, 0);
  assert.equal(snap.blockStates.H.mnMs, 7200000);
  assert.equal(snap.blockOutputs.H, false);
});

test("FREQ counts rising edges per gate with hysteresis and window thresholds", () => {
  const withPulses = (engine, count, gateMs = 100) => {
    let elapsed = 0;
    for (let i = 0; i < count; i++) {
      engine.setInput("I1", true);
      engine.step(10);
      elapsed += 10;
      engine.setInput("I1", false);
      engine.step(10);
      elapsed += 10;
    }
    return engine.step(gateMs - elapsed);
  };
  const hysteresis = makeEngine(
    [
      { id: "F", opcode: "ThresholdTriggerBlock", params: { G_T: "100ms", on: 3, off: 1 } },
      { id: "LCD", opcode: "MSG", params: { lines: ["frequency=[F.Fa]"] } },
    ],
    [wire("I1", "F", "TRG"), wire("I2", "LCD", "EN")],
  );
  assert.deepEqual(hysteresis.unsupportedBlocks, []);
  hysteresis.setInput("I2", true);
  let snap = withPulses(hysteresis, 3);
  assert.equal(snap.blockStates.F.freq, 3);
  assert.equal(snap.blockStates.F.windowPulses, 0);
  assert.equal(snap.blockStates.F.gateMs, 100);
  assert.equal(snap.blockOutputs.F, true);
  assert.equal(snap.lcd.text, "frequency=3");
  snap = withPulses(hysteresis, 2);
  assert.equal(snap.blockStates.F.freq, 2);
  assert.equal(snap.blockOutputs.F, true);
  snap = withPulses(hysteresis, 1);
  assert.equal(snap.blockStates.F.freq, 1);
  assert.equal(snap.blockOutputs.F, false);
  assert.equal(hysteresis._resolveSource("F", "Fa"), 1);

  const window = makeEngine(
    [{ id: "W", opcode: "THRESHOLD_TRIGGER", params: { gate_time: "100ms", on: 1, off: 3 } }],
    [wire("I1", "W", "FRE")],
  );
  assert.equal(withPulses(window, 2).blockOutputs.W, true);
  snap = withPulses(window, 3);
  assert.equal(snap.blockStates.W.freq, 3);
  assert.equal(snap.blockOutputs.W, false);
});

test("analog blocks: comparator, threshold, amplifier, mux and math", () => {
  const engine = makeEngine([
    { id: "CMP", opcode: "AnalogComparator" },
    { id: "THR", opcode: "AnalogThresholdTrigger", params: { on: 500, off: 400 } },
    { id: "AMP", opcode: "AnalogAmplifier", params: { gain: 2, offset: 10 } },
    { id: "MUX", opcode: "AnalogMux", params: { v1: 100, v2: 200 } },
    { id: "ADD", opcode: "MathInstruction", params: { formula: "v1+v2" } },
    { id: "SUB", opcode: "MathInstruction", params: { formula: "-" } },
    { id: "MUL", opcode: "MathInstruction", params: { formula: "*" } },
    { id: "DIV", opcode: "MathInstruction", params: { formula: "/" } },
  ], [
    wire("AI1", "CMP", "Ax"),
    wire("AI2", "CMP", "Ay"),
    wire("AI1", "THR", "Ax"),
    wire("AI1", "AMP", "Ax"),
    wire("AI1", "MUX", ""),
    wire("AI2", "MUX", ""),
    wire("I1", "MUX", "S1"),
    wire("AI1", "ADD", ""),
    wire("AI2", "ADD", ""),
    wire("AI1", "SUB", ""),
    wire("AI2", "SUB", ""),
    wire("AI1", "MUL", ""),
    wire("AI2", "MUL", ""),
    wire("AI1", "DIV", ""),
    wire("AI2", "DIV", ""),
  ]);
  engine.setInput("AI1", 600);
  engine.setInput("AI2", 500);
  engine.setInput("I1", false);
  let snap = engine.step();
  assert.equal(snap.blockOutputs.CMP, true);
  assert.equal(snap.blockOutputs.THR, true);
  assert.equal(snap.blockOutputs.AMP, 1210);
  assert.equal(snap.blockOutputs.MUX, 600);
  assert.equal(snap.blockOutputs.ADD, 1100);
  assert.equal(snap.blockOutputs.SUB, 100);
  assert.equal(snap.blockOutputs.MUL, 300000);
  assert.equal(snap.blockOutputs.DIV, 1.2);

  engine.setInput("AI1", 450);
  engine.setInput("I1", true);
  snap = engine.step();
  assert.equal(snap.blockOutputs.CMP, false);
  assert.equal(snap.blockOutputs.THR, true); // hysteresis: off at <= 400
  assert.equal(snap.blockOutputs.MUX, 500);

  engine.setInput("AI1", 350);
  snap = engine.step();
  assert.equal(snap.blockOutputs.THR, false);
  assert.equal(snap.blockOutputs.MUX, 500);

  engine.setInput("AI1", 10);
  engine.setInput("AI2", 0);
  snap = engine.step();
  const div = snap.blockOutputs.DIV;
  assert.ok(Number.isFinite(div));
  assert.equal(div, 9999);
});

test("unsupported hardware blocks expose flag, warning and manual-override chaining", () => {
  const engine = makeEngine([
    { id: "B001", opcode: "NI" },
    { id: "B002", opcode: "AND" },
    { id: "B003", opcode: "NQ" },
  ], [
    wire("B001", "B002", ""),
    wire("B002", "B003", ""),
  ]);
  let snap = engine.step();
  assert.equal(snap.blocks.B001.unsupported, true);
  assert.equal(snap.blocks.B003.unsupported, true);
  assert.deepEqual(snap.unsupportedBlocks, ["B001", "B003"]);
  assert.ok(snap.warnings.length >= 2);
  assert.equal(snap.blockStates.B001.unsupported, true);
  assert.equal(snap.blockOutputs.B003, false);

  engine.setManualOverride("B001", true);
  snap = engine.step();
  assert.equal(snap.blockOutputs.B001, true);
  assert.equal(snap.blockOutputs.B002, true);
  assert.equal(snap.blockOutputs.B003, false);
  assert.equal(snap.manualOverrides.B001, true);
  engine.setManualOverride("B003", true);
  snap = engine.step();
  assert.equal(snap.blockOutputs.B003, true);

  engine.clearManualOverride("B001");
  engine.clearManualOverride("B003");
  snap = engine.step();
  assert.equal(snap.blockOutputs.B001, false);
  assert.equal(snap.blockOutputs.B002, false);
  assert.equal(snap.blockOutputs.B003, false);

  // Hardware-only timers/shift registers/controllers never crash.
  for (const opcode of ["Weekly Timer", "Annual Timer", "Shift Register", "PI Controller", "PulseRelay"]) {
    const e = makeEngine([{ id: "X1", opcode }]);
    const s = e.step();
    assert.ok(typeof s.blockOutputs.X1 === "boolean");
  }
});

test("message text LCD interpolation and M25/M28/M29 backlight flags", () => {
  const engine = makeEngine([
    { id: "T1", opcode: "TON", params: { time: "100ms" } },
    { id: "CT1", opcode: "CTU", params: { on: 1, off: 0 } },
    { id: "MSG1", opcode: "MSG", params: { lines: ["LINE ONE", "COUNT: [T1]", "VALUE: [CT1]", "RAW: [I1]"], priority: 5 } },
    { id: "M25", opcode: "M" },
    { id: "M28", opcode: "M" },
    { id: "M29", opcode: "M" },
  ], [
    wire("I1", "T1", "Trg"),
    wire("I1", "CT1", "Cnt"),
  ]);
  let snap = engine.step();
  assert.equal(snap.lcd.active, true);
  assert.equal(snap.lcd.blockId, "MSG1");
  assert.deepEqual(snap.lcd.lines, ["LINE ONE", "COUNT: 0", "VALUE: 0", "RAW: 0"]);
  assert.equal(snap.lcd.text, "LINE ONE\nCOUNT: 0\nVALUE: 0\nRAW: 0");
  assert.equal(snap.lcd.backlightFlags.M25, false);
  assert.equal(snap.lcd.backlightFlags.M28, false);
  assert.equal(snap.lcd.backlightFlags.M29, false);
  assert.equal(snap.lcd.backlight, "default");

  engine.setInput("I1", true);
  snap = engine.step();
  snap = engine.step();
  assert.deepEqual(snap.lcd.lines, ["LINE ONE", "COUNT: 1", "VALUE: 1", "RAW: 1"]);

  engine.setInput("M25", true);
  snap = engine.step();
  assert.equal(snap.backlightFlags.M25, true);
  assert.equal(snap.lcd.backlight, "white");
  assert.equal(snap.lcd.M25, true);

  engine.setInput("M28", true);
  snap = engine.step();
  assert.equal(snap.lcd.backlight, "amber");

  engine.setInput("M29", true);
  snap = engine.step();
  assert.equal(snap.lcd.backlight, "red");
  assert.equal(snap.lcd.backlightFlags.M29, true);
  assert.equal(snap.lcd.M29, true);
});

test("STAIR maps to generic off-delay/pre-warning timer and switches LCD previews", () => {
  const engine = makeEngine([
    { id: "I1", opcode: "I" },
    { id: "B001", opcode: "STAIR", name: "SC Timer", params: { time: "200ms", warn_at: "100ms", warn_time: "50ms" } },
    { id: "Q1", opcode: "Q", name: "Light" },
    { id: "B002", opcode: "MSG", name: "LightON" },
    { id: "B003", opcode: "MSG", name: "LightOFF" },
  ], [
    wire("I1", "B001", "Trg"),
    wire("B001", "Q1", ""),
    wire("B001", "B002", "En"),
    wire("B001", "B003", "En", { negate: true }),
  ], {
    messages: [
      { block_id: "B002", plain_text: "LightON\n[BAR:B004]" },
      { block_id: "B003", plain_text: "LightOFF\n[BAR:B004]" },
    ],
  });
  assert.equal(OPCODE_ALIASES.STAIR, "OFF_DELAY_PREWARN");
  const stair = engine.blocks.find((b) => b.id === "B001");
  assert.equal(stair.opcode, "OFF_DELAY_PREWARN");
  assert.equal(stair.kind, "timer");
  assert.deepEqual(engine.unsupportedBlocks, []);
  let snap = engine.step(50);
  assert.equal(snap.blocks.B001.unsupported, false);

  engine.setInput("I1", true);
  snap = engine.step(50);
  assert.equal(snap.digital.Q1, true);
  assert.equal(snap.lcd.active, true);
  assert.equal(snap.lcd.blockId, "B002");
  assert.equal(snap.lcd.lines[0], "LightON");
  assert.equal(snap.lcd.lines[1], "[BAR:B004]");

  engine.setInput("I1", false);
  snap = engine.step(50);
  assert.equal(snap.digital.Q1, true);
  assert.equal(snap.lcd.blockId, "B002");
  snap = engine.step(50);
  assert.equal(snap.digital.Q1, false); // pre-warning blink window
  assert.equal(snap.lcd.blockId, "B003");
  assert.equal(snap.lcd.lines[0], "LightOFF");
  assert.equal(snap.lcd.lines[1], "[BAR:B004]");
  snap = engine.step(50);
  assert.equal(snap.digital.Q1, true);
  assert.equal(snap.lcd.blockId, "B002");
  snap = engine.step(50);
  assert.equal(snap.digital.Q1, false); // timeout expiry
  assert.equal(snap.lcd.blockId, "B003");

  // Retrigger restarts the full delay and clears any warning phase.
  engine.setInput("I1", true);
  snap = engine.step(50);
  assert.equal(snap.digital.Q1, true);
  engine.setInput("I1", false);
  snap = engine.step(50);
  assert.equal(snap.digital.Q1, true);
  snap = engine.step(50);
  assert.equal(snap.digital.Q1, false);
  engine.setInput("I1", true);
  snap = engine.step(50);
  assert.equal(snap.digital.Q1, true);
  assert.equal(snap.lcd.blockId, "B002");
  assert.equal(snap.blockStates.B001.etMs, 0);
  engine.setInput("I1", false);
  snap = engine.step(50);
  assert.equal(snap.digital.Q1, true);
  snap = engine.step(50);
  assert.equal(snap.digital.Q1, false);

  // Generic alias parameters (T / T! / T!L) normalize onto canonical keys.
  const aliasEngine = makeEngine([
    { id: "B001", opcode: "STAIR", params: { T: "100ms", "T!": "40ms", "T!L": "20ms" } },
  ]);
  const aliasBlock = aliasEngine.blocks.find((b) => b.id === "B001");
  assert.equal(aliasBlock.params.time, "100ms");
  assert.equal(aliasBlock.params.warn_at, "40ms");
  assert.equal(aliasBlock.params.warn_time, "20ms");
});

test("loadLogoProgram loads built-in demos cleanly and deterministically", () => {
  const pump = loadLogoProgram(JSON.parse(fs.readFileSync(path.join(demoDir, "pump_control_fbd.json"), "utf8")));
  assert.ok(pump instanceof PlcSimEngine);
  assert.deepEqual(pump.unsupportedBlocks, ["B004"]);
  assert.ok(pump.scanOrder.indexOf("B001") < pump.scanOrder.indexOf("B006"));
  assert.equal(pump.getSnapshot().blocks.B004.unsupported, true);
  pump.setManualOverride("B004", 42);
  let pumpSnap = pump.step(50);
  assert.equal(pumpSnap.blockOutputs.B004, 42);

  // The message block becomes active when driven true; dynamic references interpolate.
  pump.setManualOverride("B003", true);
  pump.setInput("M25", true);
  pump.setInput("M28", true);
  pumpSnap = pump.step(50);
  assert.equal(pumpSnap.lcd.active, true);
  assert.equal(pumpSnap.lcd.blockId, "B005");
  assert.ok(pumpSnap.lcd.text.includes("PUMP STATION 01"));
  assert.ok(pumpSnap.lcd.text.includes("FLOW: 42 L/m"));
  assert.equal(pumpSnap.lcd.backlight, "amber");
  assert.equal(pumpSnap.lcd.backlightFlags.M28, true);

  const beforeReset = pump.getSnapshot();
  pump.reset();
  const afterReset = pump.getSnapshot();
  assert.equal(afterReset.scanCount, 0);
  assert.deepEqual(afterReset.manualOverrides, {});
  pump.setManualOverride("B004", 42);
  pump.setManualOverride("B003", true);
  pump.setInput("M25", true);
  pump.setInput("M28", true);
  pump.step(50);
  assert.deepEqual(pump.getSnapshot().blockOutputs, beforeReset.blockOutputs);
  assert.deepEqual(pump.getSnapshot().lcd.lines, beforeReset.lcd.lines);

  const kopJson = JSON.parse(fs.readFileSync(path.join(demoDir, "motor_starter_kop.json"), "utf8"));
  assert.ok(kopJson.diagrams[0].connections.length > 0, "motor_starter_kop must have real wired connections");
  assert.equal(kopJson.diagrams[0].connections.length, 10);
  const kopOpcodes = new Set(kopJson.diagrams[0].blocks.map((b) => b.opcode));
  for (const opcode of ["POWER_RAIL", "CONTACT", "NC_CONTACT", "COIL"]) {
    assert.ok(kopOpcodes.has(opcode), `motor_starter_kop must use real KOP opcode ${opcode}`);
  }
  for (const badOpcode of ["Q1", "Q2", "Q3"]) {
    assert.ok(!kopOpcodes.has(badOpcode), `motor_starter_kop must not place target coil ${badOpcode} in block.opcode`);
  }
  const kopSt = fs.readFileSync(path.join(demoDir, "motor_starter_kop.st"), "utf8");
  assert.ok(!kopSt.includes("I1 : Q1"), "motor_starter_kop ST must not contain invalid 'I1 : Q1' declarations");
  assert.ok(!/\bI1\s*\(\s*\)\s*;/.test(kopSt), "motor_starter_kop ST must not contain invalid bare calls");
  assert.ok(kopSt.includes("Q1 := ((I1 OR Q1) AND NOT (I2)) AND NOT (I3);"));
  assert.ok(kopSt.includes("Q2 := Q1;"));
  assert.ok(kopSt.includes("Q3 := I3;"));
  const kop = loadLogoProgram(kopJson);
  assert.deepEqual(kop.inputs, ["I1", "I2", "I3"]);
  assert.deepEqual(kop.outputs, ["Q1", "Q2", "Q3"]);
  const kop1 = kop.step(50);
  assert.equal(kop1.digital.Q1, false);
  assert.equal(kop1.digital.Q2, false);
  assert.equal(kop1.digital.Q3, false);
  // Press Start (I1): latches Q1 MotorCoil and Q2 RunLamp ON
  kop.setInput("I1", true);
  const kop2 = kop.step(50);
  assert.equal(kop2.scanCount, 2);
  assert.equal(kop2.digital.Q1, true);
  assert.equal(kop2.digital.Q2, true);
  assert.equal(kop2.digital.Q3, false);
  // Release Start (I1): Q1 and Q2 stay latched ON via seal-in contact Q1_1
  kop.setInput("I1", false);
  const kop3 = kop.step(50);
  assert.equal(kop3.digital.Q1, true);
  assert.equal(kop3.digital.Q2, true);
  assert.equal(kop3.digital.Q3, false);
  // Press Stop (I2 NC opens): Q1 and Q2 drop OFF
  kop.setInput("I2", true);
  const kop4 = kop.step(50);
  assert.equal(kop4.digital.Q1, false);
  assert.equal(kop4.digital.Q2, false);
  assert.equal(kop4.digital.Q3, false);
  // Release Stop, restart, then trip Overload (I3): Q1/Q2 drop OFF and Q3 FaultLamp turns ON
  kop.setInput("I2", false);
  kop.setInput("I1", true);
  const kop5 = kop.step(50);
  assert.equal(kop5.digital.Q1, true);
  assert.equal(kop5.digital.Q2, true);
  kop.setInput("I1", false);
  kop.setInput("I3", true);
  const kop6 = kop.step(50);
  assert.equal(kop6.digital.Q1, false);
  assert.equal(kop6.digital.Q2, false);
  assert.equal(kop6.digital.Q3, true);

  const network = loadLogoProgram(JSON.parse(fs.readFileSync(path.join(demoDir, "plant_network_project.json"), "utf8")));
  assert.deepEqual(network.unsupportedBlocks.sort(), ["B001", "B003"]);
  network.setManualOverride("B001", true);
  const netSnap = network.step(50);
  assert.equal(netSnap.blockOutputs.B002, true);
  assert.equal(netSnap.blockOutputs.B003, false);
  assert.equal(netSnap.blocks.B003.unsupported, true);

  const udf = loadLogoProgram(JSON.parse(fs.readFileSync(path.join(demoDir, "valve_interlock_udf.json"), "utf8")));
  assert.equal(udf.blocks.length, 0);
  assert.equal(udf.step(50).scanCount, 1);

  const protectedMeta = loadLogoProgram(JSON.parse(fs.readFileSync(path.join(demoDir, "protected_v84_oa004.json"), "utf8")));
  assert.equal(protectedMeta.blocks.length, 0);
  assert.equal(protectedMeta.step(50).warnings.length, 0);
});

test("analog and digital I/O discovery works from explicit blocks", () => {
  const engine = makeEngine([
    { id: "I1", opcode: "I" },
    { id: "I2", opcode: "I" },
    { id: "AI1", opcode: "AI" },
    { id: "Q1", opcode: "Q" },
    { id: "AQ1", opcode: "AQ" },
    { id: "AND1", opcode: "AND" },
  ], [
    wire("I1", "AND1", ""),
    wire("AND1", "Q1", ""),
    wire("AI1", "AQ1", ""),
  ]);
  assert.deepEqual(engine.inputs, ["I1", "I2"]);
  assert.deepEqual(engine.outputs, ["Q1"]);
  assert.deepEqual(engine.analogs, ["AI1", "AQ1"]);
  engine.setInput("I1", true);
  engine.setInput("AI1", 321);
  const snap = engine.step();
  assert.equal(snap.digital.Q1, true);
  assert.equal(snap.analog.AQ1, 321);
});

test("visual cut connectors (is_cut: true) preserve logical signal flow and wireStates", () => {
  const engine = makeEngine([
    { id: "I1", opcode: "I" },
    { id: "B001", opcode: "AND" },
    { id: "Q1", opcode: "Q" },
  ], [
    wire("I1", "B001", "1", { is_cut: true }),
    wire("B001", "Q1", "1", { is_cut: false }),
  ]);
  engine.setInput("I1", true);
  const snap = engine.step(50);
  assert.equal(snap.blockOutputs.B001, true);
  assert.equal(snap.digital.Q1, true);
  assert.equal(snap.wireStates.length, 2);
  assert.equal(snap.wireStates[0].is_cut, true);
  assert.equal(snap.wireStates[0].sourceEnergized, true);
  assert.equal(snap.wireStates[0].energized, true);
});

test("native KOP (.lld) POWER_RAIL, CONTACT, NC_CONTACT, COIL and self-holding latch", () => {
  const engine = makeEngine([
    { id: "B000", opcode: "POWER_RAIL", name: "L+" },
    { id: "B001", opcode: "CONTACT", name: "I1" },
    { id: "B002", opcode: "CONTACT", name: "Q1" },
    { id: "B003", opcode: "NC_CONTACT", name: "I2" },
    { id: "Q1", opcode: "COIL", name: "Q1" },
  ], [
    wire("B000", "B001"),
    wire("B000", "B002"),
    wire("B001", "B003"),
    wire("B002", "B003"),
    wire("B003", "Q1"),
  ]);
  assert.deepEqual(engine.digitalInputs, ["I1", "I2"]);
  assert.deepEqual(engine.digitalOutputs, ["Q1"]);

  // Idle: I1=0, I2=0 -> Q1=0
  let snap = engine.step(50);
  assert.equal(snap.blockOutputs.B000, true);
  assert.equal(snap.digital.Q1, false);

  // Momentary start I1=1 -> latches Q1=1
  engine.setInput("I1", true);
  snap = engine.step(50);
  assert.equal(snap.digital.Q1, true);

  // Release I1=0 -> Q1 holds via B002 contact
  engine.setInput("I1", false);
  snap = engine.step(50);
  assert.equal(snap.blockOutputs.B002, true);
  assert.equal(snap.digital.Q1, true);

  // Stop I2=1 -> NC contact B003 opens and drops Q1=0
  engine.setInput("I2", true);
  snap = engine.step(50);
  assert.equal(snap.blockOutputs.B003, false);
  assert.equal(snap.digital.Q1, false);
});

test("cursor keys (C*) and TDE function keys (F*) discover as digital inputs and drive logic", () => {
  const engine = makeEngine([
    { id: "B001", opcode: "CKEY", name: "C1" },
    { id: "B002", opcode: "TD_KEY", name: "F2" },
    { id: "B003", opcode: "OR" },
    { id: "Q1", opcode: "Q" },
  ], [
    wire("B001", "B003", "1"),
    wire("B002", "B003", "2"),
    wire("B003", "Q1", "1"),
  ]);
  assert.deepEqual(engine.digitalInputs, ["C1", "F2"]);
  assert.equal(engine.step(50).digital.Q1, false);

  engine.setInput("C1", true);
  assert.equal(engine.step(50).digital.Q1, true);
  engine.setInput("C1", false);
  assert.equal(engine.step(50).digital.Q1, false);

  engine.setInput("F2", true);
  assert.equal(engine.step(50).digital.Q1, true);
});

test("CTUD equal on===off threshold, on<off window mode, LMA numeric pins, and bare block-ref AMATH", () => {
  // Equal on===off (e.g. on: 2, off: 2) must stay true across scans while count >= 2
  // LMA numeric pins on CTUD: 0 -> R, 1 -> CU, 2 -> DIR
  const engine = makeEngine([
    { id: "CT_EQ", opcode: "CTUD", params: { on: 2, off: 2, start: 0 } },
    { id: "CT_WIN", opcode: "CTUD", params: { on: 0, off: 2, start: 0 } },
    { id: "AMP1", opcode: "AMPLIFIER", params: { gain: 2, offset: 5 } },
    { id: "M_REF", opcode: "AMATH", params: { v1: "AMP1", v2: 10, v3: 0, v4: 0, formula: "AMP1+10+0+0" } },
    { id: "M_WIRE", opcode: "AMATH", params: { v1: 0, v2: 0, v3: 0, v4: 0, formula: "0-0+0+0" } },
  ], [
    wire("I2", "CT_EQ", "0"), // R
    wire("I1", "CT_EQ", "1"), // CU
    wire("I1", "CT_WIN", "Cnt"),
    wire("AI1", "AMP1", "Ax"),
    wire("AMP1", "M_REF", ""),
    wire("AI1", "M_WIRE", ""),
    wire("AI2", "M_WIRE", ""),
  ]);

  engine.setInput("AI1", 20);
  engine.setInput("AI2", 7);
  let snap = engine.step(50);
  assert.equal(snap.blockOutputs.AMP1, 45);
  assert.equal(snap.blockOutputs.M_REF, 55);
  assert.equal(snap.blockOutputs.M_WIRE, 13);
  assert.equal(snap.blockOutputs.CT_WIN, true); // count=0 in [0, 2)

  // Pulse I1 twice -> count=2
  for (let i = 0; i < 2; i++) {
    engine.setInput("I1", true);
    engine.step(50);
    engine.setInput("I1", false);
    snap = engine.step(50);
  }
  assert.equal(snap.blockStates.CT_EQ.count, 2);
  assert.equal(snap.blockOutputs.CT_EQ, true);
  // Step again without changing inputs: CT_EQ must remain true (not self-clear!)
  snap = engine.step(50);
  assert.equal(snap.blockOutputs.CT_EQ, true);
  assert.equal(snap.blockOutputs.CT_WIN, false); // count=2 >= off(2)

  // LMA pin 0 resets CT_EQ
  engine.setInput("I2", true);
  snap = engine.step(50);
  assert.equal(snap.blockStates.CT_EQ.count, 0);
  assert.equal(snap.blockOutputs.CT_EQ, false);
});

test("raw loadIR executes canonical SimProgramIR without a vendor adapter", () => {
  const ir = {
    nodes: [
      { id: "I1", kind: "input", op: "I", params: {} },
      { id: "AND1", kind: "logic", op: "AND", params: {} },
      { id: "T1", kind: "timer", op: "TON", params: { time: "100ms" } },
      { id: "TG", kind: "relay", op: "TOGGLE", params: {} },
      { id: "Q1", kind: "output", op: "Q", params: {} },
      { id: "UN1", kind: "unsupported", op: "UNSUPPORTED", params: {} },
    ],
    edges: [
      { id: "e1", from: "I1", to: "AND1", pin: "0", inverted: false },
      { id: "e2", from: "AND1", to: "Q1", pin: "", inverted: false },
      { id: "e3", from: "I1", to: "T1", pin: "Trg", inverted: false },
      { id: "e4", from: "I1", to: "TG", pin: "IN", inverted: false },
    ],
    io: {
      digitalInputs: ["I1"],
      digitalOutputs: ["Q1"],
      analogInputs: [],
      analogOutputs: [],
      markers: [],
      unsupported: ["UN1"],
    },
    postScanHook(snapshot) {
      return { vendorView: { scan: snapshot.scanCount, q1: snapshot.digital.Q1 } };
    },
  };
  const engine = loadIR(ir);
  assert.ok(engine instanceof PlcSimEngine);
  engine.setInput("I1", true);
  let snap = engine.step(50);
  assert.equal(snap.digital.Q1, true);
  assert.equal(snap.blockStates.T1.etMs, 50);
  assert.equal(snap.blockOutputs.TG, true);
  assert.ok(snap.unsupportedBlocks.includes("UN1"));
  assert.deepEqual(snap.vendorView, { scan: 1, q1: true });
  assert.equal(snap.lcd, undefined);
  engine.setInput("I1", false);
  engine.step(50);
  engine.setInput("I1", true);
  snap = engine.step(50);
  assert.equal(snap.blockOutputs.TG, false);
  assert.equal(snap.vendorView.scan, 3);
});

test("raw loadIR covers canonical IEC primitives, KOP bindings and visualCut edges", () => {
  const ir = {
    nodes: [
      { id: "PWR", kind: "power", op: "POWER_RAIL", params: {} },
      { id: "I1", kind: "input", op: "I", params: {} },
      { id: "NC1", kind: "ladder", op: "NC_CONTACT", params: { address: "I2" } },
      { id: "C1", kind: "ladder", op: "CONTACT", params: { address: "I1" } },
      { id: "Q1", kind: "ladder", op: "COIL", params: { address: "Q1" } },
      { id: "T1", kind: "timer", op: "TON_TOF", params: { on: "100ms", off: "100ms" } },
      { id: "W1", kind: "timer", op: "WIPING", params: { time: "100ms" } },
      { id: "AP", kind: "timer", op: "ASYNC_PULSE", params: { h_time: "50ms", l_time: "50ms" } },
      { id: "AI1", kind: "input", op: "AI", params: {} },
      { id: "AMP", kind: "analog", op: "AAMP", params: { gain: 2, offset: 1 } },
      { id: "AQ1", kind: "analog", op: "AQ", params: {} },
    ],
    edges: [
      { id: "e1", from: "PWR", to: "C1", pin: "", inverted: false, visualCut: true },
      { id: "e2", from: "PWR", to: "NC1", pin: "", inverted: false },
      { id: "e3", from: "C1", to: "Q1", pin: "", inverted: false },
      { id: "e4", from: "NC1", to: "Q1", pin: "", inverted: false },
      { id: "e5", from: "I1", to: "T1", pin: "IN", inverted: false },
      { id: "e6", from: "I1", to: "W1", pin: "IN", inverted: false },
      { id: "e7", from: "I1", to: "AP", pin: "IN", inverted: false },
      { id: "e8", from: "AI1", to: "AMP", pin: "AX", inverted: false },
      { id: "e9", from: "AMP", to: "AQ1", pin: "", inverted: false },
    ],
    io: {
      digitalInputs: ["I1", "I2"],
      digitalOutputs: ["Q1"],
      analogInputs: ["AI1"],
      analogOutputs: ["AQ1"],
      markers: [],
      unsupported: [],
    },
  };
  const engine = loadIR(ir);
  assert.equal(typeof engine.loadProgram, "undefined");
  assert.deepEqual(engine.unsupportedBlocks, []);
  assert.equal(engine.step(50).wireStates[0].is_cut, true);

  engine.setInput("I1", true);
  engine.setInput("AI1", 5);
  let snap = engine.step(50);
  assert.equal(snap.digital.Q1, true);
  assert.equal(snap.blockOutputs.T1, false);
  assert.equal(snap.blockOutputs.W1, true);
  assert.equal(snap.blockOutputs.AP, true);
  assert.equal(snap.analog.AQ1, 11);
  snap = engine.step(50);
  assert.equal(snap.blockOutputs.T1, true);
  assert.equal(snap.blockOutputs.AP, false);
});

test("sim_core.js source stays vendor-agnostic and DOM-free", () => {
  const coreSource = fs.readFileSync(path.resolve(__dirname, "../web/sim_core.js"), "utf8");
  for (const forbidden of [
    "loadLogoProgram", "M25", "M28", "M29", "CKEY", "TD_KEY", "MessageText",
    "loadProgram", ".lsc", ".lld", ".lma", "LOGO", "STAIR", "Stair", "StairsSwitch", "Siemens",
  ]) {
    assert.ok(!coreSource.includes(forbidden), `sim_core.js must not contain ${forbidden}`);
  }
  assert.ok(coreSource.includes("loadIR"));
  assert.ok(coreSource.includes("postScanHook"));
  assert.ok(coreSource.includes("MOVE"));
  assert.ok(coreSource.includes("SET_COIL"));
  assert.ok(coreSource.includes("RESET_COIL"));
  assert.ok(!coreSource.includes("9999"));
  assert.ok(!/\bdocument\./.test(coreSource));
});

test("sim_adapter_logo.js and sim_panel.js expose reusable layered APIs", () => {
  const adapterSource = fs.readFileSync(path.resolve(__dirname, "../web/sim_adapter_logo.js"), "utf8");
  assert.ok(adapterSource.includes("adaptLogoProgram"));
  assert.ok(adapterSource.includes("loadLogoProgram"));
  assert.ok(adapterSource.includes("postScanHook"));
  const ir = adaptLogoProgram({
    diagrams: [{
      blocks: [
        { id: "B001", opcode: "CKEY", name: "C1" },
        { id: "B002", opcode: "MSG", params: { lines: ["COUNT: [B003]"] } },
        { id: "B003", opcode: "CTU", params: { on: 2, off: 2 } },
      ],
      connections: [{ source_block: "B001", target_block: "B003", target_pin: "1", is_cut: true }],
    }],
  });
  assert.ok(Array.isArray(ir.nodes));
  assert.ok(Array.isArray(ir.edges));
  assert.equal(typeof ir.postScanHook, "function");
  assert.equal(ir.nodes[0].op, "I");
  assert.equal(ir.nodes[0].params.address, "C1");
  assert.equal(ir.edges[0].visualCut, true);

  assert.equal(typeof SimPanel, "function");
  assert.equal(typeof createSimPanel, "function");
  assert.equal(DEFAULT_I18N.en.simToggle, "Simulate");
  assert.equal(DEFAULT_I18N.es.simToggle, "Simular");
  assert.equal(DEFAULT_I18N.en.simPaused, "PAUSED");
  assert.match(DEFAULT_I18N.es.simRunning, /EN MARCHA/);

  const panelSource = fs.readFileSync(path.resolve(__dirname, "../web/sim_panel.js"), "utf8");
  for (const forbidden of [
    "LOGO!", "Siemens", ".lsc", ".lld", ".lma", "M25", "M28", "M29", "ARAMP", "AFILT", "STAIR", "StairsSwitch",
  ]) {
    assert.ok(!panelSource.includes(forbidden), `sim_panel.js must not contain ${forbidden}`);
  }
});

function rawEngine(nodes, edges, io, extra = {}) {
  return loadIR({
    nodes,
    edges,
    io: Object.assign({
      digitalInputs: [],
      digitalOutputs: [],
      analogInputs: [],
      analogOutputs: [],
      markers: [],
      unsupported: [],
    }, io),
    ...extra,
  });
}

test("coils use last-write-wins and SET/RESET coils are retentive", () => {
  const engine = rawEngine(
    [
      { id: "FIRST_COIL", kind: "ladder", op: "COIL", params: { address: "Q1" } },
      { id: "LAST_COIL", kind: "ladder", op: "COIL", params: { address: "Q1" } },
      { id: "SET_LATCH", kind: "ladder", op: "SET_COIL", params: { address: "M1" } },
      { id: "RESET_LATCH", kind: "ladder", op: "RESET_COIL", params: { address: "M1" } },
      { id: "ESTOP_RESET", kind: "ladder", op: "RESET_COIL", params: { address: "Q1" } },
    ],
    [
      { id: "e1", from: "I1", to: "FIRST_COIL", pin: "", inverted: false },
      { id: "e2", from: "I2", to: "LAST_COIL", pin: "", inverted: false },
      { id: "e3", from: "I1", to: "SET_LATCH", pin: "", inverted: false },
      { id: "e4", from: "I2", to: "RESET_LATCH", pin: "", inverted: false },
      { id: "e5", from: "I3", to: "ESTOP_RESET", pin: "", inverted: false },
    ],
    { digitalInputs: ["I1", "I2", "I3"], digitalOutputs: ["Q1"], markers: ["M1"] },
  );
  assert.deepEqual(engine.unsupportedBlocks, []);

  engine.setInput("I1", true);
  let snap = engine.step(50);
  assert.equal(snap.digital.Q1, false); // later writer is false: no OR accumulation
  assert.equal(snap.digital.M1, true);

  engine.setInput("I1", false);
  engine.setInput("I2", true);
  snap = engine.step(50);
  assert.equal(snap.digital.Q1, true); // later writer is true: last write wins
  assert.equal(snap.digital.M1, false);

  // Both standard writers active: the later writer still wins.
  engine.setInput("I1", true);
  snap = engine.step(50);
  assert.equal(snap.digital.Q1, true);
  assert.equal(snap.digital.M1, false);

  // A later active RESET coil overrides both standard writers (E-stop).
  engine.setInput("I3", true);
  snap = engine.step(50);
  assert.equal(snap.digital.Q1, false);

  // SET/RESET coils hold their state when the rung is de-energized.
  engine.setInput("I1", false);
  engine.setInput("I2", false);
  engine.setInput("I3", false);
  snap = engine.step(50);
  assert.equal(snap.digital.M1, false);
  engine.setInput("I1", true);
  snap = engine.step(50);
  assert.equal(snap.digital.M1, true);
  engine.setInput("I1", false);
  snap = engine.step(50);
  assert.equal(snap.digital.M1, true);
  engine.setInput("I2", true);
  snap = engine.step(50);
  assert.equal(snap.digital.M1, false);
});

test("scan order preserves one-scan marker edge pulses and feedback latches", () => {
  const engine = rawEngine(
    [
      { id: "PWR", kind: "power", op: "POWER_RAIL", params: {} },
      { id: "START", kind: "ladder", op: "CONTACT", params: { address: "I1" } },
      { id: "EDGE_M", kind: "ladder", op: "CONTACT", params: { address: "M1" } },
      { id: "AND1", kind: "logic", op: "AND", params: {} },
      { id: "Q_COIL", kind: "ladder", op: "COIL", params: { address: "Q1" } },
      { id: "M_COIL", kind: "ladder", op: "COIL", params: { address: "M1" } },
    ],
    [
      { id: "e1", from: "PWR", to: "START", pin: "", inverted: false },
      { id: "e2", from: "PWR", to: "EDGE_M", pin: "", inverted: false },
      { id: "e3", from: "START", to: "AND1", pin: "0", inverted: false },
      { id: "e4", from: "EDGE_M", to: "AND1", pin: "1", inverted: true },
      { id: "e5", from: "AND1", to: "Q_COIL", pin: "", inverted: false },
      { id: "e6", from: "START", to: "M_COIL", pin: "", inverted: false },
    ],
    { digitalInputs: ["I1"], digitalOutputs: ["Q1"], markers: ["M1"] },
  );
  assert.ok(engine.scanOrder.indexOf("Q_COIL") < engine.scanOrder.indexOf("M_COIL"));

  engine.setInput("I1", true);
  let snap = engine.step(50);
  assert.equal(snap.digital.Q1, true); // first scan: M1 was still false
  assert.equal(snap.digital.M1, true);
  snap = engine.step(50);
  assert.equal(snap.digital.Q1, false); // marker edge pulse lasts exactly one scan
  assert.equal(snap.digital.M1, true);

  const feedback = rawEngine(
    [
      { id: "OR1", kind: "logic", op: "OR", params: {} },
      { id: "Q1", kind: "output", op: "Q", params: {} },
    ],
    [
      { id: "e1", from: "I1", to: "OR1", pin: "0", inverted: false },
      { id: "e2", from: "Q1", to: "OR1", pin: "1", inverted: false },
      { id: "e3", from: "OR1", to: "Q1", pin: "", inverted: false },
    ],
    { digitalInputs: ["I1"], digitalOutputs: ["Q1"] },
  );
  assert.ok(feedback.scanOrder.indexOf("OR1") < feedback.scanOrder.indexOf("Q1"));
  feedback.setInput("I1", true);
  snap = feedback.step(50);
  assert.equal(snap.digital.Q1, true);
  feedback.setInput("I1", false);
  snap = feedback.step(50);
  assert.equal(snap.digital.Q1, true);
});

test("multi-output FB sourcePin resolves ET, TT, CV and QD", () => {
  const engine = rawEngine(
    [
      { id: "T1", kind: "timer", op: "TON", params: { time: "100ms" } },
      { id: "C1", kind: "counter", op: "CTU", params: { on: 1, off: 0 } },
      { id: "SUM", kind: "analog", op: "AMATH", params: { formula: "v1+v2+v3" } },
    ],
    [
      { id: "e1", from: "I1", to: "T1", pin: "IN", inverted: false },
      { id: "e2", from: "I1", to: "C1", pin: "CU", inverted: false },
      { id: "e3", from: "T1", to: "SUM", pin: "IN1", sourcePin: "ET", inverted: false },
      { id: "e4", from: "C1", to: "SUM", pin: "IN2", sourcePin: "CV", inverted: false },
      { id: "e5", from: "C1", to: "SUM", pin: "IN3", sourcePin: "QD", inverted: false },
    ],
    { digitalInputs: ["I1"] },
  );
  engine.setInput("I1", true);
  const snap = engine.step(50);
  assert.equal(snap.blockStates.T1.etMs, 50);
  assert.equal(snap.blockStates.C1.count, 1);
  assert.equal(snap.blockOutputs.SUM, 51); // 50 + 1 + false(0)
  assert.equal(engine._resolveSource("T1", "TT"), true);
  assert.equal(engine._resolveSource("T1", "Q"), false);
  assert.equal(engine._resolveSource("C1", "QD"), false);
});

test("symbolic, 0-based and dot/colon tags work through the IR registry", () => {
  const engine = rawEngine(
    [
      { id: "Start_PB", kind: "input", op: "I", params: {} },
      { id: "I0", kind: "input", op: "I", params: {} },
      { id: "I0.0", kind: "input", op: "I", params: {} },
      { id: "Local:1:I.Data.0", kind: "input", op: "I", params: {} },
      { id: "AND1", kind: "logic", op: "AND", params: {} },
      { id: "Run_Lamp", kind: "output", op: "Q", params: {} },
      { id: "DB1.DBX0.0", kind: "output", op: "Q", params: {} },
      { id: "Analog_Sensor", kind: "input", op: "AI", params: {} },
      { id: "AQ1", kind: "output", op: "AQ", params: {} },
    ],
    [
      { id: "e1", from: "Start_PB", to: "AND1", pin: "0", inverted: false },
      { id: "e2", from: "I0.0", to: "AND1", pin: "1", inverted: false },
      { id: "e3", from: "AND1", to: "Run_Lamp", pin: "", inverted: false },
      { id: "e4", from: "Analog_Sensor", to: "AQ1", pin: "", inverted: false },
    ],
    {
      digitalInputs: ["Start_PB", "I0", "I0.0", "Local:1:I.Data.0"],
      digitalOutputs: ["Run_Lamp", "DB1.DBX0.0"],
      analogInputs: ["Analog_Sensor"],
      analogOutputs: ["AQ1"],
      analogMeta: { Analog_Sensor: { min: -100, max: 200, step: 0.5 } },
    },
  );
  for (const addr of ["Start_PB", "I0", "I0.0", "Local:1:I.Data.0"]) {
    assert.ok(engine.digitalInputs.includes(addr), `missing declared input ${addr}`);
  }
  assert.ok(engine.digitalOutputs.includes("DB1.DBX0.0"));
  assert.deepEqual(engine.getSnapshot().io.analogMeta.Analog_Sensor, { min: -100, max: 200, step: 0.5 });

  engine.setInput("start_pb", true);
  engine.setInput("I0.0", true);
  engine.setInput("I0", true);
  engine.setInput("Local:1:I.Data.0", true);
  let snap = engine.step(50);
  assert.equal(snap.digital.Run_Lamp, true);
  assert.equal(snap.digital["Local:1:I.Data.0"], true);
  assert.equal(snap.blocks.Start_PB.output, true);

  engine.setInput("Analog_Sensor", 25);
  snap = engine.step(50);
  assert.equal(snap.analog.Analog_Sensor, 25);
  assert.equal(snap.analog.AQ1, 25);
});

test("CTUD supports IEC dual clocks and keeps LOGO single-clock DIR mode", () => {
  const dual = rawEngine(
    [{ id: "C1", kind: "counter", op: "CTUD", params: { on: 2, off: 1, start: 0, min: 0, max: 10 } }],
    [
      { id: "e1", from: "I1", to: "C1", pin: "CU", inverted: false },
      { id: "e2", from: "I2", to: "C1", pin: "CD", inverted: false },
      { id: "e3", from: "I3", to: "C1", pin: "R", inverted: false },
    ],
    { digitalInputs: ["I1", "I2", "I3"] },
  );
  const pulseDual = (up, down) => {
    dual.setInput("I1", Boolean(up));
    dual.setInput("I2", Boolean(down));
    const snap = dual.step(50);
    dual.setInput("I1", false);
    dual.setInput("I2", false);
    return dual.step(50);
  };
  pulseDual(true, false);
  let snap = pulseDual(true, false);
  assert.equal(snap.blockStates.C1.count, 2);
  assert.equal(snap.blockOutputs.C1, true);
  snap = pulseDual(false, true);
  assert.equal(snap.blockStates.C1.count, 1);
  assert.equal(snap.blockOutputs.C1, false);
  snap = pulseDual(true, true); // simultaneous edges cancel
  assert.equal(snap.blockStates.C1.count, 1);
  dual.setInput("I3", true);
  snap = dual.step(50);
  assert.equal(snap.blockStates.C1.count, 0);

  // LOGO numeric pin "2" maps to DIR, not CD, and stays single-clock.
  const logo = makeEngine(
    [{ id: "C1", opcode: "CTUD", params: { on: 2, off: 1, start: 2, min: 0, max: 10 } }],
    [
      wire("I1", "C1", "1"),
      wire("I2", "C1", "2"),
    ],
  );
  logo.setInput("I2", true);
  logo.setInput("I1", true);
  snap = logo.step(50);
  assert.equal(snap.blockStates.C1.count, 1);
  assert.equal(snap.blockStates.C1.dir, "down");
});

test("pulse generators restart after reset release and reduce large dt analytically", () => {
  const engine = makeEngine(
    [{ id: "AP", opcode: "APULSE", params: { h_time: "100ms", l_time: "100ms" } }],
    [wire("I1", "AP", "Trg"), wire("I2", "AP", "R")],
  );
  engine.setInput("I1", true);
  assert.equal(engine.step(50).blockOutputs.AP, true);
  engine.setInput("I2", true);
  assert.equal(engine.step(50).blockOutputs.AP, false);
  engine.setInput("I2", false);
  let snap = engine.step(50); // EN remains high: restart after reset release
  assert.equal(snap.blockOutputs.AP, true);
  assert.equal(snap.blockStates.AP.etMs, 0);
  snap = engine.step(1000);
  assert.equal(snap.blockStates.AP.etMs, 0); // 1000 ms modulo 200 ms period
  assert.equal(snap.blockOutputs.AP, true);
  snap = engine.step(350);
  assert.ok(snap.blockStates.AP.etMs >= 0 && snap.blockStates.AP.etMs < 200);
});

test("TP/WIPE expire before retrigger and handle large dt cleanly", () => {
  const engine = makeEngine(
    [{ id: "TP1", opcode: "TP", params: { time: "100ms" } }],
    [wire("I1", "TP1", "Trg")],
  );
  engine.setInput("I1", true);
  let snap = engine.step(50);
  assert.equal(snap.blockOutputs.TP1, true);
  assert.equal(snap.blockStates.TP1.etMs, 0);
  engine.setInput("I1", false);
  snap = engine.step(50);
  assert.equal(snap.blockStates.TP1.etMs, 50);
  engine.setInput("I1", true); // rising edge on the expiry scan
  snap = engine.step(50);
  assert.equal(snap.blockOutputs.TP1, true);
  assert.equal(snap.blockStates.TP1.etMs, 0);
  snap = engine.step(1000);
  assert.equal(snap.blockOutputs.TP1, false);
  assert.equal(snap.blockStates.TP1.etMs, 0);
});

test("AMATH substitutes wired slots, scientific notation and configurable div-zero", () => {
  assert.equal(evaluateMathFormula("1e-7", {}), 1e-7);
  assert.equal(evaluateMathFormula("2*1E-3", {}), 0.002);
  const engine = makeEngine(
    [
      { id: "AI1", opcode: "AI" },
      { id: "ADD", opcode: "AMATH", params: { v1: 0, v2: 100, formula: "0+100" } },
      { id: "SCI", opcode: "AMATH", params: { formula: "v1*1e-7" } },
    ],
    [wire("AI1", "ADD", ""), wire("AI1", "SCI", "")],
  );
  engine.setInput("AI1", 23);
  let snap = engine.step(50);
  assert.equal(snap.blockOutputs.ADD, 123); // wired v1 replaces constant 0
  assert.equal(snap.blockOutputs.SCI, 23e-7);

  const rawDiv = rawEngine(
    [
      { id: "AI1", kind: "input", op: "AI", params: {} },
      { id: "DIV", kind: "analog", op: "AMATH", params: { formula: "/" } },
    ],
    [
      { id: "e1", from: "AI1", to: "DIV", pin: "IN1", inverted: false },
      { id: "e2", from: "AI2", to: "DIV", pin: "IN2", inverted: false },
    ],
    { analogInputs: ["AI1", "AI2"] },
  );
  rawDiv.setInput("AI1", 10);
  rawDiv.setInput("AI2", 0);
  snap = rawDiv.step(50);
  assert.equal(snap.blockOutputs.DIV, 0); // vendor-agnostic default
});

test("AMUX always exposes four slots without wraparound", () => {
  const engine = rawEngine(
    [
      { id: "MUX3", kind: "analog", op: "AMUX", params: { select: 3, v1: 10, v2: 20 } },
      { id: "MUX4", kind: "analog", op: "AMUX", params: { select: 3 } },
    ],
    [
      { id: "e1", from: "AI1", to: "MUX4", pin: "AX", inverted: false },
      { id: "e2", from: "AI2", to: "MUX4", pin: "AY", inverted: false },
      { id: "e3", from: "AI3", to: "MUX4", pin: "AZ", inverted: false },
      { id: "e4", from: "AI4", to: "MUX4", pin: "AW", inverted: false },
    ],
    { analogInputs: ["AI1", "AI2", "AI3", "AI4"] },
  );
  engine.setInput("AI1", 1);
  engine.setInput("AI2", 2);
  engine.setInput("AI3", 3);
  engine.setInput("AI4", 4);
  const snap = engine.step(50);
  assert.equal(snap.blockOutputs.MUX3, 0); // no wraparound to v1
  assert.equal(snap.blockOutputs.MUX4, 4);
});

test("MOVE is retentive when EN is false", () => {
  const engine = rawEngine(
    [
      { id: "MV", kind: "move", op: "MOVE", params: {} },
      { id: "AQ1", kind: "output", op: "AQ", params: {} },
    ],
    [
      { id: "e1", from: "I1", to: "MV", pin: "EN", inverted: false },
      { id: "e2", from: "AI1", to: "MV", pin: "IN", inverted: false },
      { id: "e3", from: "MV", to: "AQ1", pin: "", inverted: false },
    ],
    { digitalInputs: ["I1"], analogInputs: ["AI1"], analogOutputs: ["AQ1"] },
  );
  engine.setInput("I1", true);
  engine.setInput("AI1", 42);
  let snap = engine.step(50);
  assert.equal(snap.blockOutputs.MV, 42);
  assert.equal(snap.analog.AQ1, 42);

  engine.setInput("I1", false);
  engine.setInput("AI1", 99);
  snap = engine.step(50);
  assert.equal(snap.blockOutputs.MV, 42);
  assert.equal(snap.analog.AQ1, 42);

  engine.setInput("I1", true);
  snap = engine.step(50);
  assert.equal(snap.blockOutputs.MV, 99);
  assert.equal(snap.analog.AQ1, 99);
});

test("postScanHook is cached per load, reset, step and setInput", () => {
  let calls = 0;
  const engine = rawEngine(
    [
      { id: "I1", kind: "input", op: "I", params: {} },
      { id: "Q1", kind: "output", op: "Q", params: {} },
    ],
    [{ id: "e1", from: "I1", to: "Q1", pin: "", inverted: false }],
    { digitalInputs: ["I1"], digitalOutputs: ["Q1"] },
    {
      postScanHook(snapshot) {
        calls++;
        return { hookCount: calls, hookScan: snapshot.scanCount };
      },
    },
  );
  assert.equal(calls, 1); // loadIR
  engine.getSnapshot();
  engine.getSnapshot();
  assert.equal(calls, 1);
  assert.equal(engine.getSnapshot().hookCount, 1);

  engine.step(50);
  assert.equal(calls, 2);
  assert.equal(engine.getSnapshot().hookCount, 2);
  assert.equal(engine.getSnapshot().hookScan, 1);

  engine.setInput("I1", true);
  assert.equal(calls, 3);
  engine.reset();
  assert.equal(calls, 4);
  assert.equal(engine.getSnapshot().hookScan, 0);
});


class FakeClassList {
  constructor() { this._set = new Set(); }
  add(...names) { for (const name of names) this._set.add(name); }
  remove(...names) { for (const name of names) this._set.delete(name); }
  toggle(name, force) {
    const next = force === undefined ? !this._set.has(name) : Boolean(force);
    if (next) this._set.add(name); else this._set.delete(name);
    return next;
  }
  contains(name) { return this._set.has(name); }
}

class FakeElement {
  constructor(tag) {
    this.tagName = String(tag).toUpperCase();
    this.children = [];
    this.attributes = {};
    this.classList = new FakeClassList();
    this.listeners = {};
    this.style = { setProperty() {} };
    this.textContent = "";
    this.value = "";
    this.hidden = false;
    this.disabled = false;
    this._innerHTML = "";
  }
  get innerHTML() { return this._innerHTML; }
  set innerHTML(value) {
    this._innerHTML = String(value);
    if (this._innerHTML === "") this.children = [];
  }
  setAttribute(name, value) { this.attributes[name] = String(value); }
  getAttribute(name) {
    return Object.prototype.hasOwnProperty.call(this.attributes, name) ? this.attributes[name] : null;
  }
  hasAttribute(name) { return Object.prototype.hasOwnProperty.call(this.attributes, name); }
  appendChild(child) { this.children.push(child); return child; }
  addEventListener(type, handler) {
    if (!this.listeners[type]) this.listeners[type] = [];
    this.listeners[type].push(handler);
  }
  click() { for (const handler of this.listeners.click || []) handler(); }
  _matches(selector) {
    const tagMatch = /^([a-z]+)(\[.*)$/i.exec(selector);
    if (tagMatch && this.tagName !== tagMatch[1].toUpperCase()) return false;
    const attrPart = tagMatch ? tagMatch[2] : selector;
    const attrWithVal = /^\[([A-Za-z0-9_-]+)="([^"]*)"\]$/.exec(attrPart);
    if (attrWithVal) return this.getAttribute(attrWithVal[1]) === attrWithVal[2];
    const attrOnly = /^\[([A-Za-z0-9_-]+)\]$/.exec(attrPart);
    if (attrOnly) return this.hasAttribute(attrOnly[1]);
    return false;
  }
  querySelectorAll(selector) {
    const out = [];
    const walk = (el) => {
      for (const child of el.children) {
        if (child._matches(selector)) out.push(child);
        out.push(...child.querySelectorAll(selector));
      }
    };
    walk(this);
    return out;
  }
  querySelector(selector) { return this.querySelectorAll(selector)[0] || null; }
  closest(selector) {
    let cur = this;
    while (cur) {
      if (cur._matches(selector)) return cur;
      cur = cur.parent || null;
    }
    return null;
  }
}

class FakeDocument {
  constructor() {
    this.body = new FakeElement("body");
    this.documentElement = new FakeElement("html");
    this.activeElement = null;
  }
  createElement(tag) { return new FakeElement(tag); }
  getElementById(id) {
    const walk = (el) => {
      for (const child of el.children) {
        if (child.getAttribute("id") === id) return child;
        const found = walk(child);
        if (found) return found;
      }
      return null;
    };
    return walk(this.body);
  }
}

function buildSimShellDocument() {
  const doc = new FakeDocument();
  const ids = [
    "btn-sim-toggle", "sim-panel", "sim-state-badge", "btn-sim-run",
    "btn-sim-step", "btn-sim-reset", "lbl-sim-scans", "lbl-sim-time",
    "sim-scan-count", "sim-time-ms", "sim-body",
  ];
  const elements = {};
  for (const id of ids) {
    const el = doc.createElement("div");
    el.setAttribute("id", id);
    elements[id] = el;
    doc.body.appendChild(el);
  }
  for (const child of doc.body.children) child.parent = doc.body;
  return { doc, elements };
}

test("SimPanel honors scanIntervalMs, analogMeta and marker i18n defaults", () => {
  assert.equal(DEFAULT_I18N.en.simMarkers, "Markers / Flags");
  assert.equal(DEFAULT_I18N.es.simMarkers, "Marcas / Banderas");
  const shell = buildSimShellDocument();
  const engine = loadIR({
    nodes: [
      { id: "I1", kind: "input", op: "I", params: {} },
      { id: "M1", kind: "io", op: "M", params: {} },
      { id: "AI_TAG", kind: "input", op: "AI", params: {} },
    ],
    edges: [],
    io: {
      digitalInputs: ["I1"],
      digitalOutputs: [],
      analogInputs: ["AI_TAG"],
      analogOutputs: [],
      markers: ["M1"],
      analogMeta: { AI_TAG: { min: -10, max: 20, step: 0.5 } },
    },
  });
  const panel = new SimPanel({
    document: shell.doc,
    scanIntervalMs: 25,
    createEngine: () => engine,
  });
  assert.equal(panel.scanIntervalMs, 25);
  panel.activate();
  const simBody = shell.elements["sim-body"];
  const slider = simBody.querySelector('[data-sim-ai="AI_TAG"]');
  assert.ok(slider);
  assert.equal(slider.min, "-10");
  assert.equal(slider.max, "20");
  assert.equal(slider.step, "0.5");
  const markerHeader = simBody.querySelector('[data-sim-i18n="simMarkers"]');
  assert.ok(markerHeader);
  assert.equal(markerHeader.textContent, "Markers / Flags");

  engine.setInput("AI_TAG", 7.5);
  panel.refresh();
  assert.equal(panel._analogReadouts.get("AI_TAG").textContent, "7.5");
  shell.elements["btn-sim-step"].click();
  assert.equal(engine.getSnapshot().simTimeMs, 25);
  panel.deactivate();

  const defaultPanel = new SimPanel({ document: shell.doc });
  assert.equal(defaultPanel.scanIntervalMs, 50);
  const appSimPanelSource = fs.readFileSync(path.resolve(__dirname, "../web/app/sim_panel.js"), "utf8");
  assert.ok(appSimPanelSource.includes('"Markers / Backlight"'));
  assert.ok(appSimPanelSource.includes('"Marcas / Luz LCD"'));
});

test("scan order adds implicit parameter and prior coil dependencies", () => {
  const engine = rawEngine(
    [
      { id: "MATH", kind: "analog", op: "AMATH", params: { v1: "AMP", formula: "v1+1" } },
      { id: "AMP", kind: "analog", op: "AMPLIFIER", params: { gain: 2, offset: 0 } },
    ],
    [{ id: "e1", from: "AI1", to: "AMP", pin: "AX", inverted: false }],
    { analogInputs: ["AI1"] },
  );
  assert.ok(engine.scanOrder.indexOf("AMP") < engine.scanOrder.indexOf("MATH"));
  engine.setInput("AI1", 600);
  const snap = engine.step(50);
  assert.equal(snap.blockOutputs.AMP, 1200);
  assert.equal(snap.blockOutputs.MATH, 1201);

  const ladder = rawEngine(
    [
      { id: "PWR", kind: "power", op: "POWER_RAIL", params: {} },
      { id: "WRITE_Q", kind: "ladder", op: "COIL", params: { address: "Q1" } },
      { id: "READ_Q", kind: "ladder", op: "CONTACT", params: { address: "Q1" } },
      { id: "Q_OUT", kind: "output", op: "Q", params: { address: "Q2" } },
    ],
    [
      { id: "e1", from: "I1", to: "WRITE_Q", pin: "", inverted: false },
      { id: "e2", from: "PWR", to: "READ_Q", pin: "", inverted: false },
      { id: "e3", from: "READ_Q", to: "Q_OUT", pin: "", inverted: false },
    ],
    { digitalInputs: ["I1"], digitalOutputs: ["Q1", "Q2"] },
  );
  assert.ok(ladder.scanOrder.indexOf("WRITE_Q") < ladder.scanOrder.indexOf("READ_Q"));
  ladder.setInput("I1", true);
  const ladderSnap = ladder.step(50);
  assert.equal(ladderSnap.digital.Q1, true);
  assert.equal(ladderSnap.digital.Q2, true); // prior-rung writer visible to later contact
});

test("clearManualOverride clears stale outputs immediately while paused", () => {
  const engine = makeEngine(
    [
      { id: "B001", opcode: "NI" },
      { id: "B002", opcode: "AND" },
    ],
    [wire("B001", "B002", "")],
  );
  engine.setManualOverride("B001", true);
  engine.step(50);
  assert.equal(engine.getSnapshot().blockOutputs.B001, true);
  engine.clearManualOverride("B001");
  const paused = engine.getSnapshot();
  assert.equal(paused.blockOutputs.B001, false);
  assert.equal(paused.manualOverrides.B001, undefined);
});

test("param refs canonicalize per diagram and message lines stay literal", () => {
  const ir = adaptLogoProgram({
    diagrams: [
      {
        kind: "fbd",
        blocks: [
          { id: "B001", opcode: "CTU", params: { on: 5, off: 5 } },
          { id: "B002", opcode: "CTU", params: { on: "B001", off: 3 } },
          { id: "B003", opcode: "MSG", params: { lines: ["B001", "TEXT B001 DONE"] } },
        ],
        connections: [],
      },
      {
        kind: "fbd",
        blocks: [
          { id: "B001", opcode: "CTU", params: { on: 7, off: 7 } },
          { id: "B004", opcode: "CTU", params: { on: "B001" } },
          { id: "B005", opcode: "AMATH", params: { v1: "[B001]" } },
        ],
        connections: [],
      },
    ],
  });
  const byId = new Map(ir.nodes.map((n) => [n.id, n]));
  assert.ok(byId.has("B001"));
  assert.ok(byId.has("B001_2"));
  assert.equal(byId.get("B002").params.on, "B001");
  assert.equal(byId.get("B004").params.on, "B001_2");
  assert.equal(byId.get("B005").params.v1, "[B001_2]");
  assert.equal(byId.get("B003").kind, "message");
  assert.deepEqual(byId.get("B003").params.lines, ["B001", "TEXT B001 DONE"]);
});

test("lma numeric pins map to reset, latch and mux selector inputs", () => {
  const ir = adaptLogoProgram({
    diagrams: [{
      blocks: [
        { id: "I1", opcode: "I" },
        { id: "I2", opcode: "I" },
        { id: "T1", opcode: "TOF", params: { time: "100ms" } },
        { id: "R1", opcode: "RS", params: {} },
        { id: "A1", opcode: "AMUX", params: {} },
      ],
      connections: [
        { source_block: "I1", target_block: "T1", target_pin: "0" },
        { source_block: "I2", target_block: "T1", target_pin: "1" },
        { source_block: "I1", target_block: "R1", target_pin: "0" },
        { source_block: "I2", target_block: "R1", target_pin: "1" },
        { source_block: "I1", target_block: "A1", target_pin: "0" },
        { source_block: "I2", target_block: "A1", target_pin: "1" },
        { source_block: "I2", target_block: "A1", target_pin: "2" },
      ],
    }],
  });
  const pinOf = (to, from) => ir.edges.find((e) => e.to === to && e.from === from).pin;
  assert.equal(pinOf("T1", "I1"), "IN");
  assert.equal(pinOf("T1", "I2"), "R");
  assert.equal(pinOf("R1", "I1"), "S");
  assert.equal(pinOf("R1", "I2"), "R");
  assert.equal(pinOf("A1", "I1"), "EN");
  assert.equal(ir.edges.find((e) => e.id === "E5").pin, "S1");
  assert.equal(ir.edges.find((e) => e.id === "E6").pin, "S2");

  const engine = makeEngine(
    [
      { id: "I1", opcode: "I" },
      { id: "I2", opcode: "I" },
      { id: "T1", opcode: "TOF", params: { time: "100ms" } },
    ],
    [
      wire("I1", "T1", "0"),
      wire("I2", "T1", "1"),
    ],
  );
  engine.setInput("I1", true);
  engine.setInput("I2", true);
  let snap = stepN(engine, 5);
  assert.equal(snap.blockOutputs.T1, false);
  engine.setInput("I2", false);
  snap = stepN(engine, 5);
  assert.equal(snap.blockOutputs.T1, true);
});

test("standalone UDF pin blocks simulate as IN/OUT digital io", () => {
  const standalone = (kind) => loadLogoProgram({
    diagrams: [{
      kind,
      blocks: [
        { id: "IN1", opcode: "UDF_IN" },
        { id: "IN2", opcode: "UDF_IN" },
        { id: "G1", opcode: "AND" },
        { id: "OUT1", opcode: "UDF_OUT" },
      ],
      connections: [
        { source_block: "IN1", target_block: "G1" },
        { source_block: "IN2", target_block: "G1" },
        { source_block: "G1", target_block: "OUT1" },
      ],
    }],
  });
  for (const engine of [standalone("fbd"), standalone("udf")]) {
    assert.deepEqual(engine.inputs, ["IN1", "IN2"]);
    assert.deepEqual(engine.outputs, ["OUT1"]);
    engine.setInput("IN1", true);
    engine.setInput("IN2", true);
    assert.equal(engine.step(50).digital.OUT1, true);
    engine.setInput("IN2", false);
    assert.equal(engine.step(50).digital.OUT1, false);
  }
});

test("open connectors and unnamed keys never fake physical outputs", () => {
  const ir = adaptLogoProgram({
    diagrams: [{
      blocks: [
        { id: "I1", opcode: "I" },
        { id: "Q1", opcode: "Q" },
        { id: "X1", opcode: "X", name: "Q1" },
        { id: "B007", opcode: "CKEY" },
      ],
      connections: [
        { source_block: "I1", target_block: "Q1" },
        { source_block: "I1", target_block: "X1" },
        { source_block: "I1", target_block: "B007" },
      ],
    }],
  });
  const xNode = ir.nodes.find((n) => n.id === "X1");
  assert.equal(xNode.op, "SINK");
  assert.equal(xNode.kind, "sink");
  assert.deepEqual(ir.io.digitalOutputs, ["Q1"]);
  assert.ok(!ir.io.unsupported.includes("X1"));
  assert.ok(ir.io.unsupported.includes("B007"));

  const engine = loadLogoProgram({ diagrams: [{ blocks: ir.nodes.map((n) => ({ id: n.id, opcode: n.op, params: n.params, name: n.name })), connections: ir.edges.map((e) => ({ source_block: e.from, target_block: e.to, target_pin: e.pin })) }] });
  assert.deepEqual(engine.outputs, ["Q1"]);
  assert.ok(!engine.unsupportedBlocks.includes("X1"));
  assert.ok(!engine.entryBlocks.includes("X1"));
  assert.ok(engine.unsupportedBlocks.includes("B007"));
  engine.setInput("I1", true);
  assert.equal(engine.step(50).digital.Q1, true);
  engine.setManualOverride("B007", true);
  assert.equal(engine.step(50).blockOutputs.B007, true);

  // A sink named Q1 terminates the wire without ever writing physical Q1.
  const sinkEngine = makeEngine(
    [
      { id: "I1", opcode: "I" },
      { id: "X1", opcode: "X", name: "Q1" },
    ],
    [wire("I1", "X1")],
  );
  assert.deepEqual(sinkEngine.outputs, []);
  assert.ok(!sinkEngine.unsupportedBlocks.includes("X1"));
  assert.ok(!sinkEngine.entryBlocks.includes("X1"));
  sinkEngine.setInput("I1", true);
  const sinkSnap = sinkEngine.step(50);
  assert.equal(sinkSnap.blockOutputs.X1, true);
  assert.equal(sinkSnap.digital.Q1, false);
});

test("embedded udf definition sub-diagrams are skipped in multi-diagram projects", () => {
  const ir = adaptLogoProgram({
    diagrams: [
      {
        kind: "fbd",
        blocks: [
          { id: "I1", opcode: "I" },
          { id: "Q1", opcode: "Q" },
        ],
        connections: [{ source_block: "I1", target_block: "Q1" }],
      },
      {
        kind: "udf",
        blocks: [
          { id: "IN1", opcode: "UDF_IN" },
          { id: "B001", opcode: "AND" },
          { id: "OUT1", opcode: "UDF_OUT" },
        ],
        connections: [],
      },
    ],
  });
  assert.deepEqual(ir.nodes.map((n) => n.id), ["I1", "Q1"]);
  assert.deepEqual(ir.io.digitalInputs, ["I1"]);
  assert.ok(!ir.nodes.some((n) => n.id === "B001_2"));
  assert.ok(!ir.io.digitalInputs.includes("IN1"));
});

test("rtfToLines preserves escapes, blank lines and alignment spaces", () => {
  assert.deepEqual(
    rtfToLines("{\\rtf1\\ansi\\pard KEEP\\par\\par\\pard  SPACES\\par LIT: \\\\ \\{ \\}"),
    ["KEEP", "", " SPACES", "LIT: \\ { }"],
  );
  assert.deepEqual(rtfToLines("{\\rtf1 A\\par\\tab B\\par}"), ["A", "\tB"]);
  assert.deepEqual(rtfToLines("PLAIN\n\n  indented\n"), ["PLAIN", "", "  indented"]);
  assert.deepEqual(rtfToLines(""), []);
});

test("rtfToLines and message fallback decode LCD arrow glyph bytes", () => {
  assert.deepEqual(rtfToLines("F1:Shutters\u0080"), ["F1:Shutters\u2191"]);
  assert.deepEqual(
    rtfToLines("{\\rtf1 A\\'80 B\\'81 C\\'82 D\\'83}"),
    ["A\u2191 B\u2193 C\u2190 D\u2192"],
  );
  const engine = makeEngine(
    [{ id: "B1", opcode: "MSG", params: { plain_text: "F1:Shutters\u0080 F2:\u0081 F3:\u0082 F4:\u0083" } }],
    [],
  );
  const snap = engine.step(50);
  assert.deepEqual(snap.lcd.messages[0].lines, ["F1:Shutters\u2191 F2:\u2193 F3:\u2190 F4:\u2192"]);
});

test("message interpolation formats seconds, counters and bargraphs", () => {
  const engine = makeEngine(
    [
      { id: "I1", opcode: "I" },
      { id: "T1", opcode: "TON", params: { time: "1500ms" } },
      { id: "C1", opcode: "CTU", params: { on: 4, off: 4 } },
      { id: "B1", opcode: "MSG", params: { lines: ["T=[T1.Ta] C=[C1] BAR=[BAR:C1] MISS=[BAR:C9]"] } },
    ],
    [
      wire("I1", "T1", "Trg"),
      wire("I1", "C1", "1"),
      wire("I1", "B1", "Trg"),
    ],
  );
  engine.setInput("I1", true);
  let snap = engine.step(50);
  assert.equal(snap.lcd.active, true);
  assert.equal(snap.lcd.lines[0], "T=0.05s C=1 BAR=##------ MISS=[BAR:C9]");
  snap = stepN(engine, 29);
  assert.equal(snap.lcd.lines[0], "T=1.5s C=1 BAR=##------ MISS=[BAR:C9]");
});

test("duplicate sourceIds never hijack multi-diagram edges", () => {
  const makeDiagram = () => ({
    kind: "fbd",
    blocks: [
      { id: "B001", opcode: "XOR" },
      { id: "B002", opcode: "OR" },
      { id: "B003", opcode: "CLOCK" },
      { id: "B004", opcode: "TON", params: { time: "2.0s" } },
      { id: "Q1", opcode: "Q" },
    ],
    connections: [
      { source_block: "B003", target_block: "B002" },
      { source_block: "B002", target_block: "B001" },
      { source_block: "B001", target_block: "Q1" },
      { source_block: "B002", target_block: "B004" },
      { source_block: "B004", target_block: "B001" },
    ],
  });
  const engine = loadLogoProgram({ diagrams: [makeDiagram(), makeDiagram()] });
  for (const id of ["B001", "B002", "B004"]) {
    assert.ok(!engine.entryBlocks.includes(id), `${id} must not be an unwired entry block`);
    assert.ok(!engine.unsupportedBlocks.includes(id), `${id} must not be unsupported`);
  }
  // Diagram 2's edges stay wired to its own suffixed nodes too.
  for (const id of ["B001_2", "B002_2", "B004_2"]) {
    assert.ok(!engine.entryBlocks.includes(id), `${id} must not be an unwired entry block`);
    assert.ok(!engine.unsupportedBlocks.includes(id), `${id} must not be unsupported`);
  }
  const wireTargets = new Set(engine.connections.map((c) => c.target_block));
  for (const id of ["B001", "B002", "B004", "Q1", "B001_2", "B002_2", "B004_2", "Q1_2"]) {
    assert.ok(wireTargets.has(id), `${id} must have an incoming edge`);
  }

  engine.setManualOverride("B003", true);
  let snap = engine.step(50);
  assert.equal(snap.blockOutputs.B002, true);
  assert.equal(snap.blockOutputs.B001, true);
  assert.equal(snap.digital.Q1, true);
  assert.equal(snap.blockOutputs.B004, false);
  assert.equal(snap.blockOutputs.B002_2, false);
  assert.equal(snap.blockOutputs.B001_2, false);
  assert.equal(snap.blockOutputs.Q1_2, false);

  snap = engine.step(2100);
  assert.equal(snap.blockOutputs.B004, true);
  assert.equal(snap.blockOutputs.B001, false);
  assert.equal(snap.digital.Q1, false);
  assert.equal(snap.blockOutputs.B002_2, false);
  assert.equal(snap.blockOutputs.B001_2, false);
  assert.equal(snap.blockOutputs.Q1_2, false);
});

test("STAIR OFF_DELAY_PREWARN completes delay, pre-warning blink and off lifecycle", () => {
  const engine = makeEngine(
    [
      { id: "I1", opcode: "I" },
      { id: "B001", opcode: "STAIR", name: "StairTimer", params: { time: "200ms", warn_at: "100ms", warn_time: "50ms" } },
      { id: "Q1", opcode: "Q", name: "StairLight" },
    ],
    [
      wire("I1", "B001", "Trg"),
      wire("B001", "Q1", ""),
    ],
  );
  assert.deepEqual(engine.unsupportedBlocks, []);
  assert.deepEqual(engine.entryBlocks, []);

  // Pulse I1 high to start the off-delay.
  engine.setInput("I1", true);
  let snap = engine.step(50);
  assert.equal(snap.digital.Q1, true);
  assert.equal(snap.blockStates.B001.etMs, 0);
  engine.setInput("I1", false);

  // Main delay: still on for the first 50 ms.
  snap = engine.step(50);
  assert.equal(snap.digital.Q1, true);
  assert.equal(snap.blockStates.B001.etMs, 50);
  assert.equal(snap.blockStates.B001.warning, false);

  // Pre-warning blink: output drops for warn_time at T - warn_at.
  snap = engine.step(50);
  assert.equal(snap.digital.Q1, false);
  assert.equal(snap.blockStates.B001.warning, true);
  assert.equal(snap.blockStates.B001.etMs, 100);
  snap = engine.step(50);
  assert.equal(snap.digital.Q1, true);
  assert.equal(snap.blockStates.B001.warning, false);
  assert.equal(snap.blockStates.B001.etMs, 150);

  // Expiry: off and timer cleared.
  snap = engine.step(50);
  assert.equal(snap.digital.Q1, false);
  assert.equal(snap.blockStates.B001.active, false);
  assert.equal(snap.blockStates.B001.etMs, 0);
  assert.deepEqual(engine.unsupportedBlocks, []);
  assert.deepEqual(engine.entryBlocks, []);
});

test("scoped EN/DE multi-diagram runs keep SINK and local LCD arrows separate", () => {
  const enDiagram = {
    kind: "fbd",
    name: "English",
    blocks: [
      { id: "I1", opcode: "I" },
      { id: "B001", opcode: "MSG", params: { lines: ["EN:Shutters\u0080\u0081\u0082\u0083"] } },
      { id: "X1", opcode: "X", name: "Q1" },
    ],
    connections: [
      { source_block: "I1", target_block: "B001", target_pin: "En" },
      { source_block: "I1", target_block: "X1" },
    ],
  };
  const deDiagram = {
    kind: "fbd",
    name: "Deutsch",
    blocks: [
      { id: "I1", opcode: "I" },
      { id: "B001", opcode: "MSG", params: { lines: ["DE:Rolladen\u0083\u0082\u0081\u0080"] } },
      { id: "X1", opcode: "X", name: "Q1" },
    ],
    connections: [
      { source_block: "I1", target_block: "B001", target_pin: "En" },
      { source_block: "I1", target_block: "X1" },
    ],
  };
  const project = { name: "Bilingual", hardware: "LOGO!8.3", diagrams: [enDiagram, deDiagram] };

  for (const [diagram, expected] of [
    [enDiagram, "EN:Shutters\u2191\u2193\u2190\u2192"],
    [deDiagram, "DE:Rolladen\u2192\u2190\u2193\u2191"],
  ]) {
    const engine = loadLogoProgram(Object.assign({}, project, { diagrams: [diagram] }));
    assert.deepEqual(engine.unsupportedBlocks, []);
    assert.ok(!engine.entryBlocks.includes("X1"));
    assert.ok(!engine.unsupportedBlocks.includes("X1"));
    assert.equal(engine.blocks.length, 3);
    engine.setInput("I1", true);
    const snap = engine.step(50);
    assert.equal(snap.blockOutputs.X1, true);
    assert.equal(snap.digital.Q1, false);
    assert.equal(snap.lcd.active, true);
    assert.equal(snap.lcd.messages.length, 1);
    assert.equal(snap.lcd.lines[0], expected);
  }
});

test("analog AMATH to MSG interpolation and backlight selection stay live across sweeps", () => {
  const engine = makeEngine(
    [
      { id: "I1", opcode: "I" },
      { id: "AI1", opcode: "AI" },
      { id: "B001", opcode: "AMATH", params: { formula: "v1*2", min: 0, max: 1000 } },
      { id: "B002", opcode: "TON", name: "SweepTimer", params: { time: "2s" } },
      { id: "B003", opcode: "MSG", params: { lines: ["V=[B001]", "T=[B002.Ta]", "B=[BAR:B001]"] } },
      { id: "M25", opcode: "M" },
      { id: "M28", opcode: "M" },
      { id: "M29", opcode: "M" },
    ],
    [
      wire("AI1", "B001", "V1"),
      wire("I1", "B002", "Trg"),
    ],
  );
  assert.deepEqual(engine.unsupportedBlocks, []);
  assert.deepEqual(engine.entryBlocks, []);

  engine.setInput("I1", true);
  const sweep = [
    [0, "V=0", "T=0.05s", "B=--------"],
    [125, "V=250", "T=0.1s", "B=##------"],
    [250, "V=500", "T=0.15s", "B=####----"],
    [500, "V=1000", "T=0.2s", "B=########"],
  ];
  for (const [raw, expectV, expectT, expectBar] of sweep) {
    engine.setInput("AI1", raw);
    const snap = engine.step(50);
    assert.equal(snap.blockOutputs.B001, raw * 2);
    assert.equal(snap.lcd.active, true);
    assert.deepEqual(snap.lcd.lines, [expectV, expectT, expectBar]);
    assert.ok(Object.values(snap.analog).every((value) => Number.isFinite(value)));
  }

  // Backlight tint precedence: M25 white, M28 amber, M29 red.
  engine.setInput("M25", true);
  let snap = engine.step(50);
  assert.equal(snap.lcd.backlight, "white");
  assert.equal(snap.lcd.M25, true);
  engine.setInput("M25", false);
  engine.setInput("M28", true);
  snap = engine.step(50);
  assert.equal(snap.lcd.backlight, "amber");
  assert.equal(snap.lcd.M28, true);
  engine.setInput("M28", false);
  engine.setInput("M29", true);
  snap = engine.step(50);
  assert.equal(snap.lcd.backlight, "red");
  assert.equal(snap.lcd.M29, true);
});

function startStopSealInBlocks() {
  // Native .lld shape: the left power rail is only an implicit "B000" edge source (no block).
  const blocks = [
    { id: "B001", opcode: "CONTACT", name: "I1" },
    { id: "B002", opcode: "NC_CONTACT", name: "I2" },
    { id: "B003", opcode: "NC_CONTACT", name: "I3" },
    { id: "Q1", opcode: "COIL", name: "Q1" },
    { id: "B001_2", opcode: "CONTACT", name: "Q1" },
    { id: "T1", opcode: "TON", params: { time: "5.0s" } },
  ];
  const connections = [
    wire("B000", "B001", "1"),
    wire("B001", "B002", "1"),
    wire("B001_2", "B002", "1"),
    wire("B002", "B003", "1"),
    wire("B003", "Q1", "1"),
    wire("B000", "B001_2", "1"),
    wire("B003", "T1", "Trg"),
  ];
  return { blocks, connections };
}

test("native LAD start/stop seal-in: CONTACT + NC_CONTACT + COIL with implicit B000 rail", () => {
  const { blocks, connections } = startStopSealInBlocks();
  const engine = makeEngine(blocks, connections);
  assert.deepEqual(engine.digitalInputs, ["I1", "I2", "I3"]);
  let snap = engine.step(50);
  assert.equal(snap.blockOutputs.B000, true);
  assert.deepEqual(
    [snap.blockOutputs.B001, snap.blockOutputs.B002, snap.blockOutputs.B003, snap.digital.Q1],
    [false, false, false, false],
  );

  engine.setInput("I1", true);
  snap = engine.step(50);
  assert.deepEqual(
    [snap.blockOutputs.B001, snap.blockOutputs.B002, snap.blockOutputs.B003, snap.digital.Q1],
    [true, true, true, true],
  );

  engine.setInput("I1", false);
  snap = stepN(engine, 2);
  assert.equal(snap.blockOutputs.B001, false);
  assert.equal(snap.blockOutputs.B001_2, true); // Q1 seal-in contact
  assert.equal(snap.digital.Q1, true); // latched while I2=0, I3=0

  engine.setInput("I2", true); // Stop opens NC B002
  snap = engine.step(50);
  assert.equal(snap.blockOutputs.B002, false);
  assert.equal(snap.digital.Q1, false);
  engine.setInput("I2", false);
  snap = stepN(engine, 2);
  assert.equal(snap.digital.Q1, false); // seal-in broken, stays off

  engine.setInput("I1", true);
  engine.step(50);
  engine.setInput("I1", false);
  snap = stepN(engine, 2);
  assert.equal(snap.digital.Q1, true);
  engine.setInput("I3", true); // Overload opens NC B003
  snap = engine.step(50);
  assert.equal(snap.blockOutputs.B003, false);
  assert.equal(snap.digital.Q1, false);
});

test("native LAD rung 2 drives TON T1 from the same NC chain", () => {
  const { blocks, connections } = startStopSealInBlocks();
  const engine = makeEngine(blocks, connections);
  assert.equal(engine.step(50).blockOutputs.T1, false);
  engine.setInput("I1", true);
  engine.step(50);
  engine.setInput("I1", false);
  let snap = stepN(engine, 50);
  assert.equal(snap.digital.Q1, true);
  assert.equal(snap.blockOutputs.T1, false);
  snap = stepN(engine, 60);
  assert.equal(snap.blockOutputs.T1, true);
  engine.setInput("I2", true);
  snap = engine.step(50);
  assert.equal(snap.blockOutputs.T1, false);
});

test("paused input toggles stay queued until Step, then update outputs", () => {
  const { blocks, connections } = startStopSealInBlocks();
  const engine = makeEngine(blocks, connections);
  const shell = buildSimShellDocument();
  const panel = new SimPanel({ document: shell.doc, createEngine: () => engine });
  panel.activate();
  const btn = shell.elements["sim-body"].querySelector('[data-sim-input="I1"]');
  assert.ok(btn);
  btn.click(); // paused: standard PLC scan semantics -> input latched, logic untouched
  assert.equal(engine.getSnapshot().digital.I1, true);
  assert.equal(engine.getSnapshot().digital.Q1, false);
  shell.elements["btn-sim-step"].click();
  assert.equal(engine.getSnapshot().digital.Q1, true);
  assert.equal(engine.getSnapshot().blockOutputs.B002, true);
  panel.deactivate();
});

class SvgNode {
  constructor(tag, attrs = {}, text = "") {
    this.tagName = tag;
    this.attrs = { ...attrs };
    this.children = [];
    this.parentElement = null;
    this.ownText = text;
    this.classList = new FakeClassList();
    for (const c of String(attrs.class || "").split(/\s+/).filter(Boolean)) this.classList.add(c);
  }
  add(child) { child.parentElement = this; this.children.push(child); return this; }
  get previousElementSibling() {
    const sibs = this.parentElement ? this.parentElement.children : [];
    const i = sibs.indexOf(this);
    return i > 0 ? sibs[i - 1] : null;
  }
  get textContent() { return this.ownText + this.children.map((c) => c.textContent).join(""); }
  getAttribute(n) { return Object.prototype.hasOwnProperty.call(this.attrs, n) ? this.attrs[n] : null; }
  setAttribute(n, v) { this.attrs[n] = String(v); }
  hasAttribute(n) { return Object.prototype.hasOwnProperty.call(this.attrs, n); }
  matches(sel) {
    if (sel === "text > title") return this.tagName === "title" && this.parentElement && this.parentElement.tagName === "text";
    const g = /^g\.([\w-]+)$/.exec(sel);
    if (g) return this.tagName === "g" && this.classList.contains(g[1]);
    const a = /^\[([\w-]+)\]$/.exec(sel);
    if (a) return this.hasAttribute(a[1]);
    const c = /^\.([\w-]+)$/.exec(sel);
    if (c) return this.classList.contains(c[1]);
    return false;
  }
  querySelectorAll(sel) {
    const out = [];
    for (const child of this.children) {
      if (child.matches(sel)) out.push(child);
      out.push(...child.querySelectorAll(sel));
    }
    return out;
  }
}

function ladContactSvg(contacts) {
  // Mirrors render_svg_lad/_lad_contact: twin vertical bars, optional NC slash, then <text><title>.
  const svg = new SvgNode("svg", { class: "lad-svg" });
  contacts.forEach(({ title, label, nc }, i) => {
    const x = 100 + i * 80;
    svg.add(new SvgNode("line", { x1: x - 10, y1: 10, x2: x - 10, y2: 36, "stroke-width": 2 }));
    svg.add(new SvgNode("line", { x1: x + 10, y1: 10, x2: x + 10, y2: 36, "stroke-width": 2 }));
    if (nc) svg.add(new SvgNode("line", { x1: x - 8, y1: 34, x2: x + 8, y2: 12, "stroke-width": 1.6 }));
    svg.add(new SvgNode("text", { x }).add(new SvgNode("title", {}, title)).add(new SvgNode("tspan", {}, label)));
  });
  return svg;
}

function loadLadHighlightHarness(doc, program) {
  const ctx = vm.createContext({
    currentProgramData: program,
    selectedSimDiagramIndex: -1,
    ensureIframeSimBindings: () => doc,
    getSimulatableDiagramEntries: () => [{ diagram: program.diagrams[0], index: 0, label: "d" }],
  });
  const src = ["fbd_bindings.js", "lad_bindings.js", "visuals.js", "iframe_sim.js"]
    .map((f) => fs.readFileSync(path.resolve(__dirname, "../web/app", f), "utf8"))
    .join("\n");
  vm.runInContext(`${src}\n;globalThis.__lad = { bindLadSvg, applySimSnapshotToIframe };`, ctx);
  return ctx.__lad;
}

test("LAD highlight does not double-invert NC_CONTACT outputs but still inverts raw negated signals", () => {
  const diagram = {
    kind: "kop",
    name: "d",
    blocks: [
      { id: "B001", opcode: "CONTACT", name: "I1" },
      { id: "B002", opcode: "NC_CONTACT", name: "I2" },
      { id: "Q1", opcode: "COIL", name: "Q1" },
      { id: "B010", opcode: "I", name: "I9" }, // FBD-derived LAD: negated contact points at a raw input block
    ],
    connections: [wire("B000", "B001", "1"), wire("B001", "B002", "1"), wire("B002", "Q1", "1")],
  };
  const program = { diagrams: [diagram] };
  const svg = ladContactSvg([
    { title: "B001 (CONTACT) I1", label: "I1", nc: false },
    { title: "B002 (NC_CONTACT) I2", label: "I2", nc: true },
    { title: "B010 I9", label: "I9", nc: true },
  ]);
  const doc = { body: {}, querySelectorAll: (s) => svg.querySelectorAll(s) };
  const lad = loadLadHighlightHarness(doc, program);
  const idMap = new Map(diagram.blocks.map((b) => [b.id.toLowerCase(), b.id]));
  lad.bindLadSvg(svg, diagram, idMap);

  const contactEls = (id) => svg.querySelectorAll("[data-sim-lad-contact]").filter((e) => e.getAttribute("data-sim-lad-contact") === id);
  assert.ok(contactEls("B002").length >= 3);
  assert.ok(contactEls("B002").every((e) => e.getAttribute("data-sim-lad-neg") === "0")); // native NC: never re-inverted
  assert.ok(contactEls("B010").every((e) => e.getAttribute("data-sim-lad-neg") === "1")); // raw signal: inverted
  assert.ok(contactEls("B001").every((e) => e.getAttribute("data-sim-lad-neg") === "0"));

  const engine = makeEngine(
    [...diagram.blocks.filter((b) => b.id !== "B010"), { id: "B010", opcode: "I", name: "I9" }],
    diagram.connections,
  );
  const lit = (id) => contactEls(id).every((e) => e.classList.contains("sim-lad-on"));
  const dark = (id) => contactEls(id).every((e) => !e.classList.contains("sim-lad-on"));

  // Unpowered NC_CONTACT (I1=0) -> OFF even though its operand I2=0 would close it.
  let snap = engine.step(50);
  lad.applySimSnapshotToIframe(snap);
  assert.equal(snap.blockOutputs.B002, false);
  assert.ok(dark("B002"), "unpowered NC_CONTACT must stay OFF");
  assert.ok(lit("B010"), "FBD-derived negated contact still inverts raw I9=0 -> ON");

  // Powered closed NC_CONTACT (I1=1, I2=0) -> ON.
  engine.setInput("I1", true);
  snap = engine.step(50);
  lad.applySimSnapshotToIframe(snap);
  assert.equal(snap.blockOutputs.B002, true);
  assert.ok(lit("B002"), "powered closed NC_CONTACT must be ON");
  assert.ok(lit("B001"));

  // Powered open NC_CONTACT (I1=1, I2=1) -> OFF; raw I9=1 -> OFF through inversion.
  engine.setInput("I2", true);
  engine.setInput("I9", true);
  snap = engine.step(50);
  lad.applySimSnapshotToIframe(snap);
  assert.equal(snap.blockOutputs.B002, false);
  assert.ok(dark("B002"), "powered open NC_CONTACT must be OFF");
  assert.ok(dark("B010"));
});
