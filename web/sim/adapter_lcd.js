(function (root, factory) {
  "use strict";
  if (typeof module === "object" && module && module.exports) {
    module.exports = factory(require("../sim_core.js"), require("./adapter_normalize.js"));
  } else {
    root.PlcSimLogoLcd = factory(root.PlcSimCore, root.PlcSimLogoNormalize);
  }
})(typeof globalThis !== "undefined" ? globalThis : this, function (core, normalize) {
  "use strict";
  const normKey = core.normKey;
  const parseAddress = core.parseAddress;
  const { asBool, cloneValue, getParam, getNumberParam } = core;
  const { BACKLIGHT_IDS, decodeLcdGlyphs, formatValue, rtfToLines } = normalize;
  function messageRawLines(block) {
    const lines = getParam(block, ["lines"], null);
    if (Array.isArray(lines)) {
      const cleaned = lines
        .map((line) => decodeLcdGlyphs(line === null || line === undefined ? "" : String(line)))
        .filter((line) => line !== "");
      if (cleaned.length > 0) return cleaned;
    }
    const plain = getParam(block, ["plain_text", "plainText", "text"], "");
    if (typeof plain === "string" && plain.trim() !== "") return rtfToLines(plain);
    const rtf = getParam(block, ["message_line_rtf", "messageLineRtf"], "");
    if (typeof rtf === "string" && rtf.trim() !== "") return rtfToLines(rtf);
    return [];
  }

  function findBlock(state, token) {
    if (state && typeof state._findBlock === "function") return state._findBlock(token);
    if (!state || !Array.isArray(state.blocks)) return null;
    const key = String(token || "").trim().toLowerCase();
    return state.blocks.find((b) => b.key === key || String(b.id).toLowerCase() === key) || null;
  }

  const COUNTER_OPS = { CTU: true, CTD: true, CTUD: true };
  const BAR_WIDTH = 8;

  function clamp01(value) {
    return value < 0 ? 0 : value > 1 ? 1 : value;
  }

  function formatSeconds(ms) {
    const value = Number(ms);
    if (!Number.isFinite(value)) return "0s";
    return formatValue(value / 1000) + "s";
  }

  function formatHoursMinutes(ms) {
    const value = Number(ms);
    if (!Number.isFinite(value) || value <= 0) return "00:00";
    const totalMinutes = Math.floor(value / 60000);
    return String(Math.floor(totalMinutes / 60)).padStart(2, "0") + ":" +
      String(totalMinutes % 60).padStart(2, "0");
  }

  function barFraction(state, block) {
    const st = (state.blockStates && state.blockStates[block.id]) || {};
    if (st.count !== undefined && st.count !== null) {
      const limit = getNumberParam(block, ["on", "max", "limit"], 0);
      if (Number.isFinite(limit) && limit > 0) return clamp01(Number(st.count) / limit);
      return Number(st.count) > 0 ? 1 : 0;
    }
    const out = state.blockOutputs ? state.blockOutputs[block.id] : undefined;
    if (typeof out === "number" && Number.isFinite(out)) {
      const min = getNumberParam(block, ["min"], NaN);
      const max = getNumberParam(block, ["max"], NaN);
      if (Number.isFinite(min) && Number.isFinite(max) && max > min) return clamp01((out - min) / (max - min));
      return clamp01(out / 1000);
    }
    return out ? 1 : 0;
  }

  function renderBar(fraction) {
    const filled = Math.round(clamp01(fraction) * BAR_WIDTH);
    return "#".repeat(filled) + "-".repeat(BAR_WIDTH - filled);
  }

  function interpolateLine(state, line) {
    let text = String(line);
    // Compact bargraph references render when the block exists, otherwise the
    // literal [BAR:Bxxx] text is preserved.
    text = text.replace(/\[BAR:([A-Za-z][A-Za-z0-9_]*)\]/g, (match, token) => {
      const block = findBlock(state, token);
      if (!block) return match;
      return renderBar(barFraction(state, block));
    });
    return text.replace(/\[([A-Za-z][A-Za-z0-9_]*)(?:\.([A-Za-z0-9_]+))?\]/g, (match, token, field) => {
      const block = findBlock(state, token);
      if (block) {
        const st = (state.blockStates && state.blockStates[block.id]) || {};
        if (field) {
          const fieldUpper = normKey(field);
          if (fieldUpper === "CNT" || fieldUpper === "COUNT") {
            if (st.count !== undefined) return formatValue(st.count);
          }
          if (fieldUpper === "ETMS") {
            if (st.etMs !== undefined) return formatValue(st.etMs);
          }
          if (fieldUpper === "ET" || fieldUpper === "TA" || fieldUpper === "TH") {
            if (st.etMs !== undefined) return formatSeconds(st.etMs);
          }
          if (fieldUpper === "OT" && st.otMs !== undefined) return formatHoursMinutes(st.otMs);
          if (fieldUpper === "MN" && st.mnMs !== undefined) return formatHoursMinutes(st.mnMs);
          if (fieldUpper === "MI" && st.miMs !== undefined) return formatHoursMinutes(st.miMs);
          if ((fieldUpper === "FREQ" || fieldUpper === "FA") && st.freq !== undefined) return formatValue(st.freq);
        } else if (COUNTER_OPS[block.opcode] && st.count !== undefined) {
          return formatValue(st.count);
        }
        return formatValue(state.blockOutputs ? state.blockOutputs[block.id] : undefined);
      }
      const parsed = parseAddress(token);
      if (parsed) {
        if (state.digital && Object.prototype.hasOwnProperty.call(state.digital, parsed.text)) {
          return formatValue(state.digital[parsed.text]);
        }
        if (state.analog && Object.prototype.hasOwnProperty.call(state.analog, parsed.text)) {
          return formatValue(state.analog[parsed.text]);
        }
      }
      return match;
    });
  }

  function buildLcd(state) {
    const configured = [];
    const blocks = Array.isArray(state.blocks) ? state.blocks : [];
    blocks.forEach((block, index) => {
      if (block.opcode !== "MSG") return;
      const rawLines = messageRawLines(block);
      const lines = rawLines.map((line) => interpolateLine(state, line));
      const priority = getNumberParam(block, ["priority", "prio"], 0);
      const ackRaw = getParam(block, ["ack", "receipt"], false);
      const showDest = getParam(block, ["show_dest", "showDest", "destination", "dest"], "");
      const textId = getParam(block, ["text_id", "textId", "msg", "messageId"], null);
      configured.push({
        blockId: block.id,
        index,
        active: asBool(state.blockOutputs ? state.blockOutputs[block.id] : false),
        lines,
        text: lines.join("\n"),
        priority,
        ack: typeof ackRaw === "boolean" ? ackRaw : asBool(ackRaw),
        showDest: showDest === null || showDest === undefined ? "" : String(showDest),
        show_dest: showDest === null || showDest === undefined ? "" : String(showDest),
        textId
      });
    });
    const activeMessages = configured.filter((m) => m.active);
    activeMessages.sort((a, b) => (b.priority - a.priority) || (a.index - b.index));
    const chosen = activeMessages.length > 0 ? activeMessages[0] : null;
    const backlightFlags = {};
    for (const id of BACKLIGHT_IDS) {
      let value = asBool(state.digital ? state.digital[id] : false);
      if (!value) {
        const block = findBlock(state, id);
        if (block) value = asBool(state.blockOutputs ? state.blockOutputs[block.id] : false);
      }
      backlightFlags[id] = value;
    }
    let backlight = "default";
    if (backlightFlags.M29 || backlightFlags.M31) backlight = "red";
    else if (backlightFlags.M28 || backlightFlags.M30) backlight = "amber";
    else if (backlightFlags.M25 || backlightFlags.M26) {
      const v9 = /9\.[01]|0ba3/i.test(state.hardware || "");
      backlight = v9 ? "dark-green" : "white";
    } else if (backlightFlags.M27 || backlightFlags.M8) backlight = "amber";
    const result = {
      active: Boolean(chosen),
      blockId: chosen ? chosen.blockId : null,
      text: chosen ? chosen.text : "",
      activeText: chosen ? chosen.text : "",
      lines: chosen ? chosen.lines.slice() : [],
      priority: chosen ? chosen.priority : null,
      ack: chosen ? chosen.ack : null,
      showDest: chosen ? chosen.showDest : "",
      show_dest: chosen ? chosen.show_dest : "",
      textId: chosen ? chosen.textId : null,
      backlight,
      backlightColor: backlight,
      backlightFlags: cloneValue(backlightFlags),
      flags: cloneValue(backlightFlags),
      messages: configured.map((m) => cloneValue(m))
    };
    for (const id of BACKLIGHT_IDS) result[id] = backlightFlags[id];
    return result;
  }

  function logoPostScanHook(snapshot, state) {
    const lcd = buildLcd(state);
    const flags = cloneValue(lcd.backlightFlags);
    return {
      lcd,
      lcdText: lcd.text,
      backlightFlags: flags,
      backlight: cloneValue(flags),
      M25: flags.M25,
      M28: flags.M28,
      M29: flags.M29
    };
  }

  return { logoPostScanHook, buildLcd };
});
