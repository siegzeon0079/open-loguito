(function (root, factory) {
  "use strict";
  if (typeof module === "object" && module && module.exports) {
    module.exports = factory(require("./core_values.js"));
  } else {
    root.PlcSimCoreEngineCounters = factory(root.PlcSimCoreValues);
  }
})(typeof globalThis !== "undefined" ? globalThis : this, function (values) {
  "use strict";
  const { parseDurationMs, parseHoursMinutesMs, asBool, asNumber, getParam, getNumberParam, DEFAULT_COUNTER_MAX } = values;
  return {
    _evalCounter(block, state, kind) {
      const pins = this._buildPins(block, this._resolveEdges(block));
      const reset = asBool(this._pinValue(pins, ["R", "RESET"], false));
      const onValRaw = getParam(block, ["on", "on_threshold", "onThreshold", "PV", "preset", "threshold", "count"], 1);
      const on = Math.round(this._resolveNumericOrRef(onValRaw, 1));
      const offRaw = getParam(block, ["off", "off_threshold", "offThreshold"], null);
      const hasOff = offRaw !== null;
      const off = hasOff ? Math.round(this._resolveNumericOrRef(offRaw, on)) : on - 1;
      const start = Math.round(getNumberParam(block, ["start", "start_value", "startValue", "initial"], 0));
      const min = Math.round(getNumberParam(block, ["min", "min_value", "minValue"], Math.min(0, start)));
      const max = Math.round(getNumberParam(block, ["max", "max_value", "maxValue"], DEFAULT_COUNTER_MAX));
      let count = Math.round(asNumber(state.count, start));
      let q = Boolean(state.q);
      let directionDown = kind === "CTD";

      if (kind === "CTUD") {
        const dirParam = getParam(block, ["dir", "direction"], null);
        const hasDirPin = this._hasPin(pins, ["DIR"]);
        const singleClock = hasDirPin || dirParam !== null;
        if (singleClock) {
          const cnt = asBool(this._pinValue(pins, ["CU", "CNT", "TRG", "IN"], false));
          let down = false;
          if (hasDirPin) down = asBool(this._pinValue(pins, ["DIR"], false));
          else if (typeof dirParam === "string") down = /down|cd|dec/i.test(dirParam);
          else down = asBool(dirParam);
          directionDown = down;
          if (reset) {
            count = start;
            q = false;
          } else if (cnt && !state.prevCnt) {
            count = down ? Math.max(min, count - 1) : Math.min(max, count + 1);
          }
          state.prevCnt = cnt;
          state.prevCu = cnt;
          state.prevCd = asBool(this._pinValue(pins, ["CD"], false));
        } else {
          const cu = asBool(this._pinValue(pins, ["CU"], false));
          const cd = asBool(this._pinValue(pins, ["CD"], false));
          if (reset) {
            count = start;
            q = false;
          } else {
            if (cu && !state.prevCu) count = Math.min(max, count + 1);
            if (cd && !state.prevCd) count = Math.max(min, count - 1);
          }
          state.prevCu = cu;
          state.prevCd = cd;
          state.prevCnt = cu || cd;
        }
      } else {
        const cnt = asBool(this._pinValue(pins, kind === "CTD" ? ["CD", "CNT", "TRG", "IN"] : ["CU", "CNT", "TRG", "IN"], false));
        const down = kind === "CTD";
        if (reset) {
          count = start;
          q = false;
        } else if (cnt && !state.prevCnt) {
          count = down ? Math.max(min, count - 1) : Math.min(max, count + 1);
        }
        state.prevCnt = cnt;
        state.prevCu = asBool(this._pinValue(pins, ["CU"], false));
        state.prevCd = asBool(this._pinValue(pins, ["CD"], false));
      }

      if (!reset) {
        if (hasOff && on < off) {
          q = count >= on && count < off;
        } else if (!q && count >= on) {
          q = true;
        } else if (q) {
          if (hasOff && off < on ? count <= off : count < on) q = false;
        }
      }
      state.count = count;
      state.q = q;
      state.on = on;
      state.off = off;
      state.dir = directionDown ? "down" : "up";
      return q;
    },
    _evalHoursCounter(block, state, dtMs) {
      const pins = this._buildPins(block, this._resolveEdges(block));
      const ral = asBool(this._pinValue(pins, ["RAL", "RESET_ALL"], false));
      const reset = asBool(this._pinValue(pins, ["R", "RESET"], false));
      const enable = asBool(this._pinValue(pins, ["EN", "ENABLE", "IN"], false));
      const maintenance = getParam(block, ["maint", "maintenance", "mi", "MI"], undefined);
      const miMs = maintenance === undefined ? asNumber(state.miMs, 0) : parseHoursMinutesMs(maintenance, 0);
      let otMs = asNumber(state.otMs, 0);
      let mnMs = asNumber(state.mnMs, miMs);
      let q = Boolean(state.q);

      if (ral) {
        otMs = 0;
        mnMs = miMs;
        q = false;
      } else if (reset) {
        mnMs = miMs;
        q = false;
      } else if (enable) {
        otMs += dtMs;
        mnMs = Math.max(0, mnMs - dtMs);
      }
      q = !ral && !reset && miMs > 0 && mnMs <= 0;
      state.otMs = otMs;
      state.mnMs = mnMs;
      state.miMs = miMs;
      state.q = q;
      return q;
    },
    _evalThresholdTrigger(block, state, dtMs) {
      const pins = this._buildPins(block, this._resolveEdges(block));
      const fre = asBool(this._pinValue(pins, ["FRE", "FREQ", "CNT", "TRG", "IN"], false));
      const gateRaw = getParam(block, ["time", "gate", "gate_time", "G_T"], 1000);
      const parsedGateMs = parseDurationMs(gateRaw, 1000);
      const gateMs = parsedGateMs > 0 ? parsedGateMs : 1000;
      const onRaw = getParam(block, ["on", "on_threshold"], 1);
      const offRaw = getParam(block, ["off", "off_threshold"], 0);
      const on = Math.round(this._resolveNumericOrRef(onRaw, 1));
      const off = Math.round(this._resolveNumericOrRef(offRaw, 0));
      let windowElapsedMs = asNumber(state.windowElapsedMs, 0);
      let windowPulses = asNumber(state.windowPulses, 0);
      let freq = asNumber(state.freq, 0);
      let q = Boolean(state.q);

      if (fre && !state.prevFre) windowPulses++;
      windowElapsedMs += dtMs;
      if (windowElapsedMs >= gateMs) {
        freq = windowPulses;
        windowElapsedMs %= gateMs;
        windowPulses = 0;
        if (on >= off) {
          if (freq >= on) q = true;
          else if (freq <= off) q = false;
        } else {
          q = freq >= on && freq < off;
        }
      }
      state.windowElapsedMs = windowElapsedMs;
      state.windowPulses = windowPulses;
      state.freq = freq;
      state.gateMs = gateMs;
      state.on = on;
      state.off = off;
      state.prevFre = fre;
      state.q = q;
      return q;
    }
  };
});
