(function (root, factory) {
  "use strict";
  if (typeof module === "object" && module && module.exports) {
    module.exports = factory(require("./core_values.js"),);
  } else {
    root.PlcSimCoreEngineTimers = factory(root.PlcSimCoreValues,);
  }
})(typeof globalThis !== "undefined" ? globalThis : this, function (values) {
  "use strict";
  const { BASE_DIGITAL_RANGES, BASE_ANALOG_RANGES, normKey, normalizeOpcode, parseDurationMs, asBool, asNumber, cloneValue, normalizeAddress, canonicalDeclaredAddress, parseAddress, getParam, getNumberParam, getTimeParam, ADDRESS_RE, LARGE_SORT_INDEX, PIN_ALIASES, PIN_DEFAULTS, SUPPORTED_OPCODES, DEFAULT_COUNTER_MAX } = values;
  return {
      _evalOffDelayPrewarn(block, state, dtMs) {
        const pins = this._buildPins(block, this._resolveEdges(block));
        const input = asBool(this._pinValue(pins, ["IN", "TRG", "TRIG", "EN"], false));
        const reset = asBool(this._pinValue(pins, ["R", "RESET"], false));
        const total = getTimeParam(block, ["time", "delay", "duration", "pt", "T"], 0);
        const warnLead = getTimeParam(block, ["warn_at", "warnAt", "prewarn", "prewarn_at", "prewarning", "warning_at"], 0);
        const warnLength = getTimeParam(block, ["warn_time", "warnTime", "prewarn_time", "prewarnTime", "prewarning_time", "warning_time", "blink_time"], 0);
        const hasPrewarn = warnLead > 0 && warnLead < total && warnLength > 0;
        let q = Boolean(state.q);
        let active = Boolean(state.active) || q;
        let et = asNumber(state.etMs, 0);
        let warning = false;
        if (reset) {
          active = false;
          q = false;
          et = 0;
        } else if (input) {
          active = true;
          q = true;
          et = 0;
        } else if (active) {
          et += dtMs;
          if (et >= total) {
            active = false;
            q = false;
            et = 0;
          } else if (hasPrewarn && et >= total - warnLead) {
            const warnEt = et - (total - warnLead);
            if (warnEt < warnLength) {
              q = false;
              warning = true;
            } else {
              q = true;
            }
          } else {
            q = true;
          }
        } else {
          active = false;
          q = false;
          et = 0;
        }
        state.prevIn = input;
        state.active = active;
        state.etMs = et;
        state.q = q;
        state.warning = warning;
        return q;
      },
      _evalTimer(block, state, dtMs, kind) {
        const pins = this._buildPins(block, this._resolveEdges(block));
        const isPulseGenerator = kind === "APULSE" || kind === "SPULSE" || kind === "PULSEGEN";
        const input = isPulseGenerator && pins.resolved.length === 0
          ? true
          : asBool(this._pinValue(pins, ["IN", "TRG", "EN"], false));
        const reset = asBool(this._pinValue(pins, ["R", "RESET"], false));
        const prevIn = Boolean(state.prevIn);
        const baseTimeRaw = getParam(block, ["time", "pt", "delay", "duration", "timeMs", "time_ms", "delayMs", "delay_ms", "T"], null);
        const baseTime = baseTimeRaw === null ? -1 : parseDurationMs(baseTimeRaw, 0);
        let time = baseTime;

        if (kind === "TON" || kind === "TOF" || kind === "TP" || kind === "TONR" || kind === "WIPE") {
          if (time < 0) time = getTimeParam(block, kind === "TOF" ? ["off", "on", "offDelay", "off_delay"] : ["on", "off", "onDelay", "on_delay"], 0);
          let q = Boolean(state.q);
          let et = asNumber(state.etMs, 0);
          if (kind === "TON") {
            if (reset || !input) { et = 0; q = false; }
            else { et = Math.min(time, et + dtMs); q = et >= time; }
            state.etMs = et; state.q = q;
          } else if (kind === "TOF") {
            if (reset) { et = 0; q = false; }
            else if (input) { et = 0; q = true; }
            else if (q) {
              et += dtMs;
              if (et >= time) { et = 0; q = false; }
            } else { et = 0; q = false; }
            state.etMs = et; state.q = q;
          } else if (kind === "TONR") {
            if (reset) { et = 0; q = false; }
            else if (!q && input) {
              et = Math.min(time, et + dtMs);
              if (et >= time) q = true;
            }
            state.etMs = et; state.q = q;
          } else if (kind === "TP" || kind === "WIPE") {
            let active = Boolean(state.active);
            if (reset) {
              active = false;
              et = 0;
              q = false;
              state.prevIn = input;
            } else {
              // Advance/expire an active pulse first so a rising edge on the
              // expiry scan can cleanly retrigger the next pulse.
              if (active) {
                et += dtMs;
                if (et >= time) {
                  active = false;
                  et = 0;
                  q = false;
                } else {
                  q = true;
                }
              }
              const rising = input && !prevIn;
              if (!active && rising) {
                if (time > 0) {
                  active = true;
                  et = 0;
                  q = true;
                } else {
                  q = false;
                }
              }
              state.prevIn = input;
            }
            state.active = active;
            state.etMs = et;
            state.q = q;
          }
          return state.q;
        }

        if (kind === "TON/TOF") {
          const onTime = getTimeParam(block, ["on", "on_time", "onTime", "onDelay", "on_delay", "ton"], baseTime >= 0 ? baseTime : 0);
          const offTime = getTimeParam(block, ["off", "off_time", "offTime", "offDelay", "off_delay", "tof"], baseTime >= 0 ? baseTime : 0);
          let q = Boolean(state.q);
          let et = asNumber(state.etMs, 0);
          let phase = state.phase || "idle";
          if (reset) {
            et = 0; q = false; phase = "idle";
          } else if (input) {
            if (phase !== "on") { phase = "on"; et = 0; }
            if (!q) {
              et = Math.min(onTime, et + dtMs);
              if (et >= onTime) q = true;
            }
          } else {
            if (q) {
              if (phase !== "off") { phase = "off"; et = 0; }
              et = Math.min(offTime, et + dtMs);
              if (et >= offTime) { q = false; et = 0; phase = "idle"; }
            } else {
              et = 0;
              phase = "on";
            }
          }
          state.etMs = et; state.q = q; state.phase = phase;
          return q;
        }

        // Pulse generators: APULSE (asynchronous), SPULSE (symmetrical), PULSEGEN (generic).
        const highRaw = getParam(block, ["h_time", "hTime", "high_time", "highTime", "high", "on", "on_time", "onTime", "ton"], null);
        const lowRaw = getParam(block, ["l_time", "lTime", "low_time", "lowTime", "low", "off", "off_time", "offTime", "toff"], null);
        let highTime = highRaw === null ? -1 : parseDurationMs(highRaw, 0);
        let lowTime = lowRaw === null ? -1 : parseDurationMs(lowRaw, 0);
        if (highTime < 0 && baseTime >= 0) highTime = baseTime;
        if (lowTime < 0) lowTime = highTime >= 0 ? highTime : (baseTime >= 0 ? baseTime : 0);
        if (highTime < 0) highTime = 0;
        let active = Boolean(state.active);
        let q = Boolean(state.q);
        let et = asNumber(state.etMs, 0);
        let phase = state.phase || "high";
        let startedNow = false;
        const period = Math.max(0, highTime + lowTime);
        if (reset) {
          active = false; q = false; et = 0; phase = "high";
        } else if (!input) {
          active = false; q = false; et = 0; phase = "high";
        } else {
          // Restart whenever enabled but inactive (including after a reset release).
          if (!active && input) {
            active = true;
            phase = "high";
            et = 0;
            q = highTime > 0;
            startedNow = true;
          }
          if (active && !startedNow) {
            et += dtMs;
            if (period > 0) {
              if (phase === "high" && et >= highTime) {
                et -= highTime;
                phase = lowTime > 0 ? "low" : "high";
              }
              if (phase === "low" && et >= lowTime) {
                et -= lowTime;
                phase = "high";
              }
              if (et >= period) et %= period;
            } else {
              et = 0;
            }
            q = phase === "high" ? (highTime > 0 && et < highTime) : false;
          }
        }
        state.active = active;
        state.etMs = et;
        state.q = q;
        state.phase = phase;
        state.prevIn = input;
        return q;
      },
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
  };
});
