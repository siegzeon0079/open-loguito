(function (root, factory) {
  "use strict";
  if (typeof module === "object" && module && module.exports) {
    module.exports = factory(require("./core_values.js"),);
  } else {
    root.PlcSimMath = factory(root.PlcSimCoreValues,);
  }
})(typeof globalThis !== "undefined" ? globalThis : this, function (values) {
  "use strict";
  const { asNumber } = values;
  function evaluateMathFormula(formula, vars) {
    const src = String(formula || "").replace(/\s+/g, "");
    if (!src) return 0;
    const tokens = [];
    let i = 0;
    while (i < src.length) {
      const rest = src.slice(i);
      let m = /^\d+(?:\.\d+)?(?:[eE][+-]?\d+)?/.exec(rest);
      if (m) { tokens.push({ type: "num", value: Number(m[0]) }); i += m[0].length; continue; }
      m = /^(?:v[1-4]|x|y)/i.exec(rest);
      if (m) { tokens.push({ type: "var", value: m[0].toLowerCase() }); i += m[0].length; continue; }
      m = /^[()+\-*/]/.exec(rest);
      if (m) { tokens.push({ type: "op", value: m[0] }); i += m[0].length; continue; }
      throw new Error("Unsupported math formula");
    }
    let pos = 0;
    function peek() { return tokens[pos] || null; }
    function parseExpr() {
      let left = parseTerm();
      while (peek() && peek().type === "op" && (peek().value === "+" || peek().value === "-")) {
        const op = tokens[pos++].value;
        const right = parseTerm();
        left = op === "+" ? left + right : left - right;
      }
      return left;
    }
    function parseTerm() {
      let left = parseUnary();
      while (peek() && peek().type === "op" && (peek().value === "*" || peek().value === "/")) {
        const op = tokens[pos++].value;
        const right = parseUnary();
        if (op === "*") left = left * right;
        else {
          if (right === 0) {
            const err = new Error("Division by zero");
            err.code = "DIV_ZERO";
            throw err;
          }
          left = left / right;
        }
      }
      return left;
    }
    function parseUnary() {
      if (peek() && peek().type === "op" && (peek().value === "+" || peek().value === "-")) {
        const op = tokens[pos++].value;
        const value = parseUnary();
        return op === "-" ? -value : value;
      }
      return parsePrimary();
    }
    function parsePrimary() {
      const tok = peek();
      if (!tok) throw new Error("Unexpected end of formula");
      if (tok.type === "num") { pos++; return tok.value; }
      if (tok.type === "var") {
        pos++;
        const key = tok.value.toLowerCase();
        return key === "x" ? asNumber(vars.v1, 0) : key === "y" ? asNumber(vars.v2, 0) : asNumber(vars[key], 0);
      }
      if (tok.type === "op" && tok.value === "(") {
        pos++;
        const value = parseExpr();
        if (!peek() || peek().type !== "op" || peek().value !== ")") throw new Error("Missing closing parenthesis");
        pos++;
        return value;
      }
      throw new Error("Unexpected token in formula");
    }
    const result = parseExpr();
    if (pos !== tokens.length) throw new Error("Unexpected trailing tokens");
    if (!Number.isFinite(result)) {
      const err = new Error("Non-finite math result");
      err.code = "DIV_ZERO";
      throw err;
    }
    return result;
  }
  return { evaluateMathFormula };
});
