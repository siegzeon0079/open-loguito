(function (root, factory) {
  "use strict";
  if (typeof module === "object" && module && module.exports) {
    module.exports = factory(require("./core_values.js"), require("./core_math.js"));
  } else {
    root.PlcSimCoreEngineAnalog = factory(root.PlcSimCoreValues, root.PlcSimMath);
  }
})(typeof globalThis !== "undefined" ? globalThis : this, function (values, math) {
  "use strict";
  const evaluateMathFormula = math.evaluateMathFormula;
  const { BASE_DIGITAL_RANGES, BASE_ANALOG_RANGES, normKey, normalizeOpcode, parseDurationMs, asBool, asNumber, cloneValue, normalizeAddress, canonicalDeclaredAddress, parseAddress, getParam, getNumberParam, getTimeParam, ADDRESS_RE, LARGE_SORT_INDEX, PIN_ALIASES, PIN_DEFAULTS, SUPPORTED_OPCODES, DEFAULT_COUNTER_MAX } = values;
  return {
      _evalAmplifier(block) {
        const pins = this._buildPins(block, this._resolveEdges(block));
        const hasAx = this._hasPin(pins, ["AX"]);
        let x = hasAx ? asNumber(this._pinValue(pins, ["AX"], 0), 0) : 0;
        if (!hasAx) x = getNumberParam(block, ["x", "in", "input", "value", "v1"], x);
        const gain = getNumberParam(block, ["gain", "factor", "k"], 1);
        const offset = getNumberParam(block, ["offset", "bias"], 0);
        const result = x * gain + offset;
        return Number.isFinite(result) ? result : 0;
      },
      _evalComparator(block, state) {
        const pins = this._buildPins(block, this._resolveEdges(block));
        const hasAx = this._hasPin(pins, ["AX"]);
        const hasAy = this._hasPin(pins, ["AY"]);
        let x = hasAx ? asNumber(this._pinValue(pins, ["AX"], 0), 0) : this._resolveNumericOrRef(getParam(block, ["x", "ax", "v1"], 0), 0);
        let y = hasAy ? asNumber(this._pinValue(pins, ["AY"], 0), 0) : this._resolveNumericOrRef(getParam(block, ["y", "ay", "v2"], 0), 0);
        const onRaw = getParam(block, ["on", "on_threshold", "onThreshold", "threshold"], null);
        if (!hasAy && onRaw !== null) y = this._resolveNumericOrRef(onRaw, 0);
        const offRaw = getParam(block, ["off", "off_threshold", "offThreshold"], null);
        const opRaw = String(getParam(block, ["operator", "op", "comparison"], ">=") || ">=");
        if (!hasAy && (onRaw !== null || offRaw !== null)) {
          const on = onRaw !== null ? this._resolveNumericOrRef(onRaw, 0) : this._resolveNumericOrRef(offRaw, 0);
          const off = offRaw !== null ? this._resolveNumericOrRef(offRaw, on) : on;
          let q = Boolean(state.q);
          if (q) {
            if (off < on ? x <= off : x < on) q = false;
          } else if (x >= on) q = true;
          state.q = q;
          return q;
        }
        if (hasAy && (onRaw !== null || offRaw !== null)) {
          const diff = x - y;
          const on = onRaw !== null ? this._resolveNumericOrRef(onRaw, 0) : this._resolveNumericOrRef(offRaw, 0);
          const off = offRaw !== null ? this._resolveNumericOrRef(offRaw, on) : on;
          let q = Boolean(state.q);
          if (q) {
            if (off < on ? diff <= off : diff < on) q = false;
          } else if (diff >= on) q = true;
          state.q = q;
          return q;
        }
        let result;
        if (opRaw === ">" || opRaw === "GT") result = x > y;
        else if (opRaw === "<" || opRaw === "LT") result = x < y;
        else if (opRaw === "<=" || opRaw === "LE") result = x <= y;
        else if (opRaw === "==" || opRaw === "=" || opRaw === "EQ") result = x === y;
        else if (opRaw === "!=" || opRaw === "<>" || opRaw === "NE") result = x !== y;
        else result = x >= y;
        state.q = result;
        return result;
      },
      _evalThreshold(block, state) {
        const pins = this._buildPins(block, this._resolveEdges(block));
        const hasAx = this._hasPin(pins, ["AX"]);
        const x = hasAx ? asNumber(this._pinValue(pins, ["AX"], 0), 0) : this._resolveNumericOrRef(getParam(block, ["x", "in", "input", "v1"], 0), 0);
        const onRaw = getParam(block, ["on", "on_threshold", "onThreshold", "threshold", "sp", "setpoint", "trigger"], 0);
        const offRaw = getParam(block, ["off", "off_threshold", "offThreshold"], null);
        const on = this._resolveNumericOrRef(onRaw, 0);
        const hasOff = offRaw !== null;
        const off = hasOff ? this._resolveNumericOrRef(offRaw, on) : on;
        let q = Boolean(state.q);
        if (q) {
          if (hasOff && off < on ? x <= off : x < on) q = false;
        } else if (x >= on) q = true;
        state.q = q;
        return q;
      },
      _evalMux(block) {
        const resolved = this._resolveEdges(block);
        const selectNames = new Set(["S1", "SEL1", "SELECT1"]);
        const select2Names = new Set(["S2", "SEL2", "SELECT2"]);
        const enableNames = new Set(["EN", "ENABLE"]);
        const analogInputs = [];
        let s1 = false;
        let s2 = false;
        let hasEn = false;
        let en = true;
        for (const item of resolved) {
          const raw = normKey(item.edge.target_pin);
          if (selectNames.has(raw)) s1 = asBool(item.value);
          else if (select2Names.has(raw)) s2 = asBool(item.value);
          else if (enableNames.has(raw)) { hasEn = true; en = asBool(item.value); }
          else analogInputs.push(asNumber(item.value, 0));
        }
        const pEn = getParam(block, ["enable", "en", "enabled"], null);
        if (hasEn ? !en : (pEn !== null && !asBool(pEn))) return 0;
        const pSel = getParam(block, ["select", "sel", "index"], null);
        const pS1 = getParam(block, ["s1"], null);
        const pS2 = getParam(block, ["s2"], null);
        if (pS1 !== null) s1 = asBool(pS1);
        if (pS2 !== null) s2 = asBool(pS2);
        let idx = pSel !== null ? Math.max(0, Math.round(asNumber(pSel, 0))) : (s2 ? 2 : 0) + (s1 ? 1 : 0);
        const candidates = [0, 0, 0, 0];
        for (let i = 0; i < 4; i++) {
          const fallbackRaw = getParam(block, ["v" + (i + 1)], null);
          const refBlock = typeof fallbackRaw === "string" ? this._findBlock(fallbackRaw.trim()) : null;
          if (refBlock) {
            candidates[i] = this._resolveNumericOrRef(fallbackRaw, 0);
          } else if (i < analogInputs.length) {
            candidates[i] = analogInputs[i];
          } else if (fallbackRaw !== null) {
            candidates[i] = this._resolveNumericOrRef(fallbackRaw, 0);
          }
        }
        if (idx < 0 || idx > 3) return 0;
        const result = candidates[idx];
        return Number.isFinite(result) ? result : 0;
      },
      _evalMath(block) {
        const resolved = this._resolveEdges(block);
        const pins = this._buildPins(block, resolved);
        const hasEn = this._hasPin(pins, ["EN"]);
        if (hasEn && !asBool(this._pinValue(pins, ["EN"], true))) return 0;
        const paramRefs = new Set();
        for (let i = 1; i <= 4; i++) {
          const rawV = getParam(block, ["v" + i], null);
          if (typeof rawV === "string") {
            const rb = this._findBlock(rawV.trim());
            if (rb) paramRefs.add(rb.key);
          }
        }
        const analogInputs = [];
        const explicitVars = {};
        for (const item of resolved) {
          const raw = normKey(item.edge.target_pin);
          if (raw === "EN" || raw === "ENABLE") continue;
          let explicitIndex = 0;
          if (raw === "X") explicitIndex = 1;
          else if (raw === "Y") explicitIndex = 2;
          else {
            const m = /^(?:V|IN)([1-4])$/.exec(raw);
            if (m) explicitIndex = Number(m[1]);
          }
          if (explicitIndex >= 1 && explicitIndex <= 4) {
            explicitVars[explicitIndex] = asNumber(item.value, 0);
          } else if (!paramRefs.has(String(item.edge.source_block || "").toLowerCase())) {
            analogInputs.push(asNumber(item.value, 0));
          }
        }
        const originalSlotValues = {
          v1: this._resolveNumericOrRef(getParam(block, ["v1"], 0), 0),
          v2: this._resolveNumericOrRef(getParam(block, ["v2"], 0), 0),
          v3: this._resolveNumericOrRef(getParam(block, ["v3"], 0), 0),
          v4: this._resolveNumericOrRef(getParam(block, ["v4"], 0), 0)
        };
        const vars = {
          v1: originalSlotValues.v1,
          v2: originalSlotValues.v2,
          v3: originalSlotValues.v3,
          v4: originalSlotValues.v4
        };
        const wiredSlots = new Set();
        for (let i = 1; i <= 4; i++) {
          if (Object.prototype.hasOwnProperty.call(explicitVars, i)) {
            vars["v" + i] = explicitVars[i];
            wiredSlots.add(i);
          }
        }
        let nextInputIndex = 1;
        for (let i = 0; i < analogInputs.length; i++) {
          while (nextInputIndex <= 4 && Object.prototype.hasOwnProperty.call(explicitVars, nextInputIndex)) nextInputIndex++;
          if (nextInputIndex <= 4) {
            vars["v" + nextInputIndex] = analogInputs[i];
            wiredSlots.add(nextInputIndex);
            nextInputIndex++;
          }
        }
        const formulaRaw = getParam(block, ["formula", "expression", "expr", "op", "operator", "operation"], null);
        let formula = formulaRaw === null ? "" : String(formulaRaw).trim();
        if (!formula) {
          const opRaw = getParam(block, ["op", "operator", "operation"], "+");
          formula = String(opRaw || "+");
        }
        if (/^0(?:[+\-*/]0){1,3}$/.test(formula) && (analogInputs.length > 0 || Object.keys(explicitVars).length > 0)) {
          const ops = formula.match(/[+\-*/]/g) || [];
          const parts = ["v1"];
          for (let i = 0; i < ops.length; i++) parts.push(ops[i] + "v" + (i + 2));
          formula = parts.join("");
        }
        if (wiredSlots.size > 0) {
          formula = formula.replace(
            /(^|[+\-*/(]\s*)([+-]?\d+(?:\.\d+)?(?:[eE][+-]?\d+)?)(?=\s*(?:$|[+\-*/)]))/g,
            (match, prefix, numText) => {
              const num = Number(numText);
              for (const slot of wiredSlots) {
                if (Number.isFinite(num) && originalSlotValues["v" + slot] === num) {
                  return prefix + "v" + slot;
                }
              }
              return match;
            }
          );
        }
        if (formula.includes("[")) {
          formula = formula.replace(/\[([A-Za-z][A-Za-z0-9_]*)(?:\.[A-Za-z0-9_]+)?\]/g, (match, token) => {
            return String(this._resolveNumericOrRef(token, 0));
          });
        }
        formula = formula.replace(/\b([A-Za-z][A-Za-z0-9_]*)\b/g, (match, token) => {
          if (/^(?:v[1-4]|x|y)$/i.test(token)) return token;
          const refBlock = this._findBlock(token);
          if (refBlock) return "(" + String(this._resolveNumericOrRef(token, 0)) + ")";
          const parsed = parseAddress(token);
          if (this._isValidIoAddress(parsed)) return "(" + String(this._resolveNumericOrRef(token, 0)) + ")";
          return match;
        });
        if (formula === "+" || formula === "-" || formula === "*" || formula === "/") {
          const a = analogInputs.length > 0 ? analogInputs[0] : vars.v1;
          const b = analogInputs.length > 1 ? analogInputs[1] : vars.v2;
          if (formula === "+") return a + b;
          if (formula === "-") return a - b;
          if (formula === "*") return a * b;
          if (b === 0) return this.divZeroValue;
          return a / b;
        }
        if (/^[+-]?\d+(?:\.\d+)?(?:[eE][+-]?\d+)?$/.test(formula)) return Number(formula);
        try {
          const value = evaluateMathFormula(formula, vars);
          return Number.isFinite(value) ? value : this.divZeroValue;
        } catch (err) {
          if (err && err.code === "DIV_ZERO") return this.divZeroValue;
          return 0;
        }
      },
  };
});
