"""Clean-room parser for Siemens LOGO!Soft Comfort ``.lsc`` / ``.lld`` binary files."""

from __future__ import annotations

import struct
from pathlib import Path
from typing import Any

from open_zba.detector import OA004_PROTECTED_MESSAGE, extract_extended_header
from open_zba.diagnostics import make_oa004
from open_zba.javaser import JavaSerReader, JSerObject, parse_lsc_header_block
from open_zba.model import (
    BlockNode,
    CommentNote,
    ConnectionEdge,
    CounterParam,
    Diagram,
    DrawingHistoryEntry,
    EthernetConnection,
    HardwareProfile,
    MessageText,
    PidParam,
    Position,
    ProjectDossier,
    TimerParam,
    VersionInfo,
    VmMapping,
    rtf_to_plain_text,
)
from open_zba.redact import is_sensitive_field, redact_mapping, redact_secret

MAGIC_CLEARTEXT_LSC = b"\x77\x10"
MAGIC_ENCRYPTED_LSC = b"\x77\x71"
ENCRYPTED_HEADER_OFFSET = 119

_OPCODE_MAP: dict[str, str] = {
    "AndBlock": "AND",
    "AndEdgeBlock": "AND_EDGE",
    "PecAndBlock": "AND_EDGE",
    "OrBlock": "OR",
    "XorBlock": "XOR",
    "NotBlock": "NOT",
    "NandBlock": "NAND",
    "NandEdgeBlock": "NAND_EDGE",
    "PecNandBlock": "NAND_EDGE",
    "NorBlock": "NOR",
    "LatchingRelayBlock": "RS",
    "RsBlock": "RS",
    "PulseRelayBlock": "PULSE",
    "OnDelayBlock": "TON",
    "OffDelayBlock": "TOF",
    "OnOffDelayBlock": "TON/TOF",
    "RetentiveOnDelayBlock": "TONR",
    "WipingRelayBlock": "TP",
    "EdgeTriggeredWipingRelayBlock": "TP",
    "WipingRelayPECBlock": "WIPE",
    "CounterBlock": "CTUD",
    "UpDownCounterBlock": "CTUD",
    "HoursCounterBlock": "HOURS",
    "ThresholdTriggerBlock": "FREQ",
    "AnalogMuxBlock": "AMUX",
    "AnalogComparatorBlock": "ACMP",
    "AmplifierBlock": "AMPLIFIER",
    "AnalogAmplifierBlock": "AMPLIFIER",
    "AnalogRampBlock": "ARAMP",
    "AnalogTriggerBlock": "ATHR",
    "AnalogThresholdTriggerBlock": "ATHR",
    "AnalogWatchdogBlock": "AWDG",
    "AnalogFilterBlock": "AFILT",
    "AnalogMathBlock": "AMATH",
    "AnalogMathsBlock": "AMATH",
    "ArithmetikBlock": "AMATH",
    "MaxMinBlock": "MAX/MIN",
    "AverageValueBlock": "AVG",
    "PiControllerBlock": "PI",
    "PIControllerBlock": "PI",
    "PIDBlock": "PI",
    "PwmBlock": "PWM",
    "MessageBlock": "MSG",
    "MessageTextBlock": "MSG",
    "InputBlock": "I",
    "OutputBlock": "Q",
    "MarkerBlock": "M",
    "AnalogInputBlock": "AI",
    "AnalogOutputBlock": "AQ",
    "AnalogMarkerBlock": "AM",
    "NetworkInputBlock": "NI",
    "NetworkOutputBlock": "NQ",
    "NetworkAnalogInputBlock": "NAI",
    "NetworkAnalogOutputBlock": "NAQ",
    "HighBlock": "HI",
    "LowBlock": "LO",
    "VirtualOutputBlock": "X",
    "AsyncPulseGeneratorBlock": "APULSE",
    "SymmetricalPulseGeneratorBlock": "SPULSE",
    "WeeklyTimerBlock": "WTIM",
    "YearlyTimerBlock": "YTIM",
    "AstronomicalClockBlock": "ASTRO",
    "ShiftRegisterBlock": "SHREG",
    "ShiftRegister8Block": "SHREG",
    "SoftkeyBlock": "KEY",
    "KeyInputBlock": "KEY",
    "TDFunctionKeyBlock": "TD_KEY",
    "CursorKeyBlock": "CKEY",
    "StopWatchBlock": "STOPW",
    "DataLogBlock": "DLOG",
    "FloatToIntegerBlock": "F2I",
    "IntegerToFloatBlock": "I2F",
    "UdfBlock": "UDF",
    "UDFBlock": "UDF",
    "LeftPowerRailBlock": "POWER_RAIL",
    "ContactBlock": "CONTACT",
    "NegativContactBlock": "NC_CONTACT",
    "CoilBlock": "COIL",
    "AnalogCoilBlock": "ANALOG_COIL",
    "AnalogContactBlock": "ANALOG_CONTACT",
    "TriggerBlock": "FREQ",
    "RandomBlock": "RAND",
    "AnalogNetworkNodeBlock": "NAI",
    "NetworkNodeBlock": "NI",
    "RampControlBlock": "ARAMP",
    "SOutputBlock": "NQ",
    "StairsSwitchBlock": "STAIR",
    "ClockBlock": "CLOCK",
    "ShiftRegisterInputBlock": "SHREG",
    "DeputyBlock": "DEPUTY",
}

_TRUNC_ALIAS: dict[str, str] = {
    "ANALOGTRIGGE": "ATHR",
    "WIPINGRELAYP": "WIPE",
    "TDFUNCTIONKE": "TD_KEY",
    "KEYINPUT": "KEY",
    "SHIFTREGISTE": "SHREG",
    "ANALOGMATHS": "AMATH",
    "ASYMPULSEGEN": "APULSE",
    "PECAND": "AND_EDGE",
    "PECNAND": "NAND_EDGE",
    "ANALOGCOIL": "ANALOG_COIL",
    "ANALOGCONTAC": "ANALOG_CONTACT",
}


def _short_class(cname: str) -> str:
    return cname.rsplit(".", 1)[-1]


def _xml_safe_char(code: int) -> str:
    """Decode a code point while filtering surrogates and XML 1.0 non-characters."""
    if not isinstance(code, int) or code < 0 or code > 0x10FFFF:
        return ""
    if 0xD800 <= code <= 0xDFFF or code in (0xFFFE, 0xFFFF):
        return ""
    return chr(code)


def _opcode_for_block_class(class_name: str) -> str:
    short = _short_class(class_name)
    if short in _OPCODE_MAP:
        return _OPCODE_MAP[short]
    stem = short.removesuffix("Block").upper()[:12]
    if stem in _TRUNC_ALIAS:
        return _TRUNC_ALIAS[stem]
    return stem or "BLK"


def _unwrap_int_or_ref(val: Any, *, _depth: int = 0) -> int | float | str | None:
    """Unwrap LOGO! ``IntegerOrBlockReference`` / ``AnalogOrBlockReference`` / ``*ValueProperties``."""
    if val is None or _depth > 4:
        return None
    if isinstance(val, bool):
        return None
    if isinstance(val, (int, float)):
        return val
    if isinstance(val, str):
        cleaned = val.strip()
        return None if not cleaned or "JSerObject(" in cleaned else cleaned
    if isinstance(val, JSerObject):
        ref = val.fields.get("fReferenceItem")
        if isinstance(ref, JSerObject):
            ref_blk = ref.fields.get("fBlock")
            if isinstance(ref_blk, JSerObject):
                bid = _format_block_id(ref_blk)
                if bid:
                    return bid
            ref_num = ref.fields.get("fBlockNumber")
            if isinstance(ref_num, int):
                return f"B{ref_num:03d}" if ref_num < 1000 else f"B{ref_num}"
        for prop_key in ("fIntValueProperties", "fProperties"):
            prop = val.fields.get(prop_key)
            if isinstance(prop, JSerObject):
                cur = prop.fields.get("currentValue")
                if isinstance(cur, (int, float)) and not isinstance(cur, bool):
                    return cur
        cur = val.fields.get("currentValue")
        if isinstance(cur, (int, float)) and not isinstance(cur, bool):
            return cur
    return None


def _extract_measurement_params(meas: Any) -> dict[str, Any]:
    out: dict[str, Any] = {}
    if not isinstance(meas, JSerObject):
        return out
    fg = meas.fields.get("fGain")
    if isinstance(fg, (int, float)) and not isinstance(fg, bool):
        out["gain"] = round(float(fg) / 100.0, 2)
    fo = meas.fields.get("fOffset")
    if isinstance(fo, (int, float)) and not isinstance(fo, bool):
        out["offset"] = int(fo) if float(fo).is_integer() else round(float(fo), 2)
    sensor = meas.fields.get("fSensor")
    if isinstance(sensor, JSerObject):
        sname = _short_class(sensor.class_name)
        if "$" in sname:
            sname = sname.rsplit("$", 1)[-1]
        sname = sname.removeprefix("Sensor")
        if sname and sname != "0to10V":
            out["sensor"] = sname
    return out


_MATH_OP_MAP: dict[int, str] = {0: "+", 1: "-", 2: "*", 3: "/"}


def _find_block_param(fblock: JSerObject) -> JSerObject | None:
    """Locate the primary ``*Parameter`` object on ``fblock`` or its ``fInConnectors``."""
    for key in ("fParameter", "fClockParameter"):
        param = fblock.fields.get(key)
        if isinstance(param, JSerObject):
            return param
    in_conns = fblock.fields.get("fInConnectors")
    if isinstance(in_conns, list):
        for conn in in_conns:
            if isinstance(conn, JSerObject):
                cp = conn.fields.get("fParameter")
                if isinstance(cp, JSerObject):
                    return cp
    return None


_CAM_DEFAULT_MODES: tuple[str, ...] = (
    "Mo",
    "Tu",
    "We",
    "Th",
    "Fr",
    "Sa",
    "Su",
    "Mo-Fr",
    "Mo-Sa",
    "Mo-Su",
    "Sa-Su",
    "",
)


def _format_clock_hours(ch: Any) -> str:
    if not isinstance(ch, JSerObject):
        return ""
    if ch.fields.get("fInactive", False):
        return ""
    raw_ms = ch.fields.get("fTime")
    if not isinstance(raw_ms, (int, float)) or isinstance(raw_ms, bool):
        return ""
    total_min = round(max(0.0, float(raw_ms)) / 60000.0) % (24 * 60)
    hh, mm = divmod(total_min, 60)
    return f"{hh:02d}:{mm:02d}"


def _decode_clock_cams(param: JSerObject) -> dict[str, Any]:
    out: dict[str, Any] = {}
    cams = param.fields.get("fCam")
    if not isinstance(cams, list):
        return out
    cam_idx = 0
    for cam in cams:
        if not isinstance(cam, JSerObject):
            continue
        on_s = "" if cam.fields.get("fOnTimeInactive", False) else _format_clock_hours(cam.fields.get("fOnTime"))
        off_s = "" if cam.fields.get("fOffTimeInactive", False) else _format_clock_hours(cam.fields.get("fOffTime"))
        if not on_s and not off_s:
            continue
        days = ""
        cur_mode = cam.fields.get("fCurrentMode")
        avail = cam.fields.get("fAvailableModes")
        if isinstance(cur_mode, int) and isinstance(avail, list) and 0 <= cur_mode < len(avail):
            mobj = avail[cur_mode]
            if isinstance(mobj, JSerObject):
                abbr = mobj.fields.get("fAbbreviation")
                if isinstance(abbr, str):
                    days = abbr.replace("..", "-").replace("So", "Su").strip()
        elif isinstance(cur_mode, int) and 0 <= cur_mode < len(_CAM_DEFAULT_MODES):
            days = _CAM_DEFAULT_MODES[cur_mode]
        if on_s and off_s:
            sched = f"{days} {on_s}-{off_s}".strip()
        else:
            sched = f"{days} {on_s or off_s}".strip()
        cam_idx += 1
        out[f"cam{cam_idx}"] = sched
    return out


def _decode_block_params(fblock: JSerObject) -> tuple[dict[str, Any], JSerObject | None]:
    """Decode scalar-only parameter summary from ``fblock`` or its ``fInConnectors``."""
    param = _find_block_param(fblock)
    if param is None:
        return {}, None
    sname = _short_class(param.class_name)
    out: dict[str, Any] = {}
    if sname == "ClockParameter":
        out.update(_decode_clock_cams(param))
    elif sname == "CounterParameter":
        on_v = _unwrap_int_or_ref(param.fields.get("fOn"))
        off_v = _unwrap_int_or_ref(param.fields.get("fOff"))
        st_v = param.fields.get("fStartValue")
        if on_v is not None:
            out["on"] = on_v
        if off_v is not None:
            out["off"] = off_v
        if isinstance(st_v, int) and not isinstance(st_v, bool):
            out["start"] = st_v
    elif sname == "AmplifierParameter":
        out.update(_extract_measurement_params(param.fields.get("fMeasurement")))
    elif sname == "PIDParameter":
        sp = _unwrap_int_or_ref(param.fields.get("fSetpoint"))
        kc = _unwrap_int_or_ref(param.fields.get("fLoopGain"))
        if sp is not None:
            out["sp"] = sp
        if kc is not None:
            out["kc"] = round(float(kc), 2) if isinstance(kc, float) else kc
        it = param.fields.get("fIntegralTimer")
        if isinstance(it, JSerObject):
            ti = format_timer_preset(it.fields.get("fParamTime"))
            if ti:
                out["ti"] = ti
        out.update(_extract_measurement_params(param.fields.get("fMeasurement")))
    elif sname == "AnalogTriggerParameter":
        on_v = _unwrap_int_or_ref(param.fields.get("fOnTrigger"))
        off_v = _unwrap_int_or_ref(param.fields.get("fOffTrigger"))
        if on_v is not None:
            out["on"] = on_v
        if off_v is not None:
            out["off"] = off_v
        out.update(_extract_measurement_params(param.fields.get("fMeasurement")))
    elif sname == "AnalogComparatorParameter":
        on_v = _unwrap_int_or_ref(param.fields.get("fOnTrigger"))
        if on_v is None:
            on_v = _unwrap_int_or_ref(param.fields.get("fOn"))
        off_v = _unwrap_int_or_ref(param.fields.get("fOffTrigger"))
        if off_v is None:
            off_v = _unwrap_int_or_ref(param.fields.get("fOff"))
        if on_v is not None:
            out["on"] = on_v
        if off_v is not None:
            out["off"] = off_v
        out.update(_extract_measurement_params(param.fields.get("fMeasurement")))
    elif sname == "AnalogMuxParameter":
        for idx in range(1, 5):
            vv = _unwrap_int_or_ref(param.fields.get(f"fP{idx}"))
            if vv is not None:
                out[f"v{idx}"] = vv
    elif sname == "AnalogMathsParameter":
        vals: list[str] = []
        for idx in range(1, 5):
            vv = _unwrap_int_or_ref(param.fields.get(f"fP{idx}"))
            if vv is not None:
                out[f"v{idx}"] = vv
                vals.append(str(vv))
        ops_raw = param.fields.get("operator")
        ops: list[str] = []
        if isinstance(ops_raw, list):
            for o in ops_raw:
                if isinstance(o, int) and o in _MATH_OP_MAP:
                    ops.append(_MATH_OP_MAP[o])
                elif isinstance(o, str) and o.strip() in {"+", "-", "*", "/"}:
                    ops.append(o.strip())
        if vals:
            parts = [vals[0]]
            for i, v in enumerate(vals[1:]):
                op_sym = ops[i] if i < len(ops) else "+"
                parts.append(f"{op_sym}{v}")
            out["formula"] = "".join(parts)
    elif sname in ("OnDelayParameter", "OffDelayParameter", "RetentiveOnDelayParameter"):
        t_obj = param.fields.get("fTimer")
        if isinstance(t_obj, JSerObject):
            tp = format_timer_preset(t_obj.fields.get("fParamTime"))
            if tp:
                out["time"] = tp
    elif sname == "WipingRelayPECParameter":
        for src_key, dst_key in (("fTimer", "time"), ("fBreakTimer", "break_time")):
            t_obj = param.fields.get(src_key)
            if isinstance(t_obj, JSerObject):
                tp = format_timer_preset(t_obj.fields.get("fParamTime"))
                if tp:
                    out[dst_key] = tp
        cyc = _unwrap_int_or_ref(param.fields.get("fCycles"))
        if cyc is None:
            cyc = _unwrap_int_or_ref(param.fields.get("fNumberOfCycles"))
        if cyc is not None:
            out["cycles"] = cyc
    elif sname == "WipingRelayParameter":
        t_obj = param.fields.get("fTimer")
        if isinstance(t_obj, JSerObject):
            tp = format_timer_preset(t_obj.fields.get("fParamTime"))
            if tp:
                out["time"] = tp
    elif sname == "MessageParameter":
        msg_id = _unwrap_int_or_ref(param.fields.get("fMsgID"))
        if msg_id is None:
            msg_id = _unwrap_int_or_ref(param.fields.get("fMessageID"))
        if msg_id is not None:
            out["msg"] = int(msg_id)
        prio = _unwrap_int_or_ref(param.fields.get("fPriority"))
        if prio is not None:
            out["prio"] = int(prio)
        ack = param.fields.get("fReceipt")
        if isinstance(ack, bool):
            out["ack"] = ack
    elif sname == "PulseRelayParameter":
        pref = _as_str(param.fields.get("fPreference"))
        if pref:
            out["pref"] = pref
        elif isinstance(param.fields.get("fPreference"), int) and not isinstance(param.fields.get("fPreference"), bool):
            out["pref"] = param.fields["fPreference"]
    elif sname in ("AsymPulseGeneratorParameter", "RandomParameter"):
        for src_key, dst_key in (("fHighTime", "h_time"), ("fLowTime", "l_time")):
            t_obj = param.fields.get(src_key)
            if isinstance(t_obj, JSerObject):
                tp = format_timer_preset(t_obj.fields.get("fParamTime"))
                if tp:
                    out[dst_key] = tp
            elif t_obj is not None:
                tp = format_timer_preset(t_obj)
                if tp:
                    out[dst_key] = tp
    elif sname == "TriggerParameter":
        on_v = _unwrap_int_or_ref(param.fields.get("fOn"))
        off_v = _unwrap_int_or_ref(param.fields.get("fOff"))
        if on_v is not None:
            out["on"] = on_v
        if off_v is not None:
            out["off"] = off_v
        t_obj = param.fields.get("fTimer")
        if isinstance(t_obj, JSerObject):
            tp = format_timer_preset(t_obj.fields.get("fParamTime"))
            if tp:
                out["time"] = tp
    elif sname == "StairsSwitchParameter":
        for src_key, dst_key in (
            ("fTimer", "time"),
            ("fTimerToWarning", "warn_at"),
            ("fWarnAt", "warn_at"),
            ("fWarningTimer", "warn_time"),
            ("fWarnTime", "warn_time"),
        ):
            if dst_key in out:
                continue
            t_obj = param.fields.get(src_key)
            tp = ""
            if isinstance(t_obj, JSerObject):
                inner = t_obj.fields.get("fParamTime")
                tp = format_timer_preset(inner if inner is not None else t_obj)
            elif t_obj is not None:
                tp = format_timer_preset(t_obj)
            if not tp:
                continue
            if dst_key in ("warn_at", "warn_time") and tp in ("0.0s", "0.00s", "0s"):
                continue
            out[dst_key] = tp
    elif sname == "RampControlParameter":
        for src_key, dst_key in (
            ("fMax", "max"),
            ("fLevel1", "r1"),
            ("fLevel2", "r2"),
            ("fRate", "rate"),
            ("fOffset", "offset"),
        ):
            vv = _unwrap_int_or_ref(param.fields.get(src_key))
            if vv is not None:
                out[dst_key] = vv
        t_obj = param.fields.get("fTimer")
        if isinstance(t_obj, JSerObject):
            tp = format_timer_preset(t_obj.fields.get("fParamTime"))
            if tp:
                out["time"] = tp
        out.update(_extract_measurement_params(param.fields.get("fMeasurement")))
    elif sname == "ShiftRegisterParameter":
        bit_v = _unwrap_int_or_ref(param.fields.get("fStartBit"))
        if bit_v is None:
            bit_v = _unwrap_int_or_ref(param.fields.get("fBit"))
        if bit_v is not None:
            out["bit"] = int(bit_v)
    elif sname == "HoursCounterParameter":
        for src_key, dst_key in (("fMaintenance", "maint"), ("fOperating", "operating"), ("fStart", "start")):
            vv = _unwrap_int_or_ref(param.fields.get(src_key))
            if vv is not None:
                out[dst_key] = vv
    elif sname == "AstronomicalClockParameter":
        tz = _as_str(param.fields.get("fTimeZone"))
        if tz:
            out["tz"] = tz
        for src_key, dst_key in (("fSunrise", "sunrise"), ("fSunset", "sunset")):
            vv = _unwrap_int_or_ref(param.fields.get(src_key))
            if vv is not None:
                out[dst_key] = vv
    elif sname in ("AverageValueParameter", "AnalogFilterParameter"):
        smp = _unwrap_int_or_ref(param.fields.get("fSamples"))
        if smp is None:
            smp = _unwrap_int_or_ref(param.fields.get("fSampleCount"))
        if smp is not None:
            out["samples"] = int(smp)
    elif sname == "MaxMinParameter":
        mode = _as_str(param.fields.get("fMode"))
        if mode:
            out["mode"] = mode
        elif isinstance(param.fields.get("fMode"), int) and not isinstance(param.fields.get("fMode"), bool):
            out["mode"] = param.fields["fMode"]
    elif sname == "StopWatchParameter":
        tb = _as_str(param.fields.get("fTimebase"))
        if tb:
            out["timebase"] = tb
        elif isinstance(param.fields.get("fTimebase"), int) and not isinstance(param.fields.get("fTimebase"), bool):
            out["timebase"] = param.fields["fTimebase"]
    elif sname in ("AnalogNetworkNodeParameter", "NetworkNodeParameter"):
        # Omit fIPAddress for privacy; extract only block/bit/vm_address.
        blk_v = _as_str(param.fields.get("fBlock")) or _unwrap_int_or_ref(param.fields.get("fBlock"))
        if blk_v is not None and blk_v != "":
            out["block"] = blk_v
        bit_v = _unwrap_int_or_ref(param.fields.get("fBit"))
        if bit_v is not None:
            out["bit"] = int(bit_v)
        vm_v = _unwrap_int_or_ref(param.fields.get("fVMAddress"))
        if vm_v is not None:
            out["vm_address"] = int(vm_v)
    return out, param


def _resolve_kop_operand(block_obj: JSerObject, *, _depth: int = 0) -> str:
    """Resolve a human-readable operand label (e.g. ``Q1``, ``I4``, ``T3``, ``M1``) for a KOP block."""
    if _depth > 4:
        return ""
    short = _short_class(block_obj.class_name)
    num = block_obj.fields.get("fBlockNumber")
    prefix = block_obj.fields.get("fBlockNumberPrefix")

    if short in ("CoilBlock", "AnalogCoilBlock"):
        ref = block_obj.fields.get("fReferencedOutputBlock")
        if isinstance(ref, JSerObject):
            resolved = _resolve_kop_operand(ref, _depth=_depth + 1)
            if resolved:
                return resolved
        return ""

    if short in ("ContactBlock", "NegativContactBlock", "AnalogContactBlock"):
        vconn = block_obj.fields.get("fValueSourceInConnector")
        if isinstance(vconn, JSerObject):
            prev = vconn.fields.get("fPreviousConnector")
            if not isinstance(prev, JSerObject):
                prevs = vconn.fields.get("fPreviousConnectors")
                if isinstance(prevs, list) and prevs and isinstance(prevs[0], JSerObject):
                    prev = prevs[0]
            if isinstance(prev, JSerObject):
                owner = prev.fields.get("fOwner")
                if isinstance(owner, JSerObject):
                    resolved = _resolve_kop_operand(owner, _depth=_depth + 1)
                    if resolved:
                        return resolved
        np = block_obj.fields.get("fNumberPrefix")
        ln = block_obj.fields.get("lastNumberString")
        if isinstance(np, str) and np and np != "?" and isinstance(ln, str) and ln and ln != "?":
            return f"{np}{ln}"
        return ""

    # Standard referenced blocks (InputBlock, OutputBlock, MarkerBlock, Timer, Counter, etc.)
    if isinstance(num, int) and num > 0:
        if short == "InputBlock":
            return f"I{num}"
        if short == "OutputBlock":
            return f"Q{num}"
        if short == "MarkerBlock":
            return f"M{num}"
        if short == "VirtualOutputBlock":
            return f"X{num}"
        if short == "AnalogInputBlock":
            return f"AI{num}"
        if short == "AnalogOutputBlock":
            return f"AQ{num}"
        if isinstance(prefix, str) and prefix and prefix != "?":
            return f"{prefix}{num:03d}" if prefix == "B" and num < 1000 else f"{prefix}{num}"
    return ""


def _format_block_id(block_obj: JSerObject) -> str:
    prefix = block_obj.fields.get("fBlockNumberPrefix")
    num = block_obj.fields.get("fBlockNumber")
    if isinstance(prefix, str) and prefix and prefix != "?" and isinstance(num, int):
        if prefix == "B" and 0 <= num < 1000:
            return f"B{num:03d}"
        return f"{prefix}{num}"
    if isinstance(num, int):
        return f"B{num:03d}" if num < 1000 else f"B{num}"
    if num is not None:
        return _as_str(num)
    return ""


def _extract_position(obj: JSerObject) -> Position | None:
    for key in ("fDisplayBox", "fBounds", "displayBox", "bounds"):
        val = obj.fields.get(key)
        if isinstance(val, JSerObject):
            x = val.fields.get("x")
            y = val.fields.get("y")
            if isinstance(x, int) and isinstance(y, int):
                return Position(x=x, y=y)
    for xk, yk in (("fOriginX", "fOriginY"), ("fOriginX100", "fOriginY100"), ("x", "y")):
        x = obj.fields.get(xk)
        y = obj.fields.get(yk)
        if isinstance(x, int) and isinstance(y, int):
            return Position(x=x, y=y)
    return None


def _as_str(val: Any) -> str:
    if val is None:
        return ""
    if isinstance(val, str):
        return val
    if isinstance(val, (int, float, bool)):
        return str(val)
    if isinstance(val, JSerObject):
        for key in ("iso", "fText", "fWholeText", "fLineText"):
            inner = val.fields.get(key)
            if isinstance(inner, str):
                return inner
        return ""
    return ""


def _extract_comment_from_figure(fig: JSerObject) -> str:
    cf = fig.fields.get("fCommentFigure")
    if isinstance(cf, JSerObject):
        for k in ("fWholeText", "fLineText"):
            txt = cf.fields.get(k)
            if isinstance(txt, str) and txt.strip():
                return txt.strip()
        cp = cf.fields.get("fCommentParameter")
        if isinstance(cp, JSerObject):
            txt = cp.fields.get("fText")
            if isinstance(txt, str) and txt.strip():
                return txt.strip()
    cp = fig.fields.get("fCommentParameter")
    if isinstance(cp, JSerObject):
        txt = cp.fields.get("fText")
        if isinstance(txt, str) and txt.strip():
            return txt.strip()
    for k in ("fComment", "fWholeText", "fLineText", "fText"):
        txt = fig.fields.get(k)
        if isinstance(txt, str) and txt.strip():
            return txt.strip()
    return ""


def _walk_objects(roots: list[Any]) -> list[JSerObject]:
    """Depth-first cycle-safe collector of all ``JSerObject`` instances in ``roots``."""
    found: list[JSerObject] = []
    seen: set[int] = set()
    stack: list[Any] = list(reversed(roots))
    while stack:
        cur = stack.pop()
        if isinstance(cur, JSerObject):
            oid = id(cur)
            if oid in seen:
                continue
            seen.add(oid)
            found.append(cur)
            for v in cur.fields.values():
                if isinstance(v, (JSerObject, dict, list)):
                    stack.append(v)
            for a in cur.annotations:
                if isinstance(a, (JSerObject, dict, list)):
                    stack.append(a)
        elif isinstance(cur, dict):
            oid = id(cur)
            if oid in seen:
                continue
            seen.add(oid)
            for k, v in cur.items():
                if isinstance(k, (JSerObject, dict, list)):
                    stack.append(k)
                if isinstance(v, (JSerObject, dict, list)):
                    stack.append(v)
        elif isinstance(cur, list):
            oid = id(cur)
            if oid in seen:
                continue
            seen.add(oid)
            for item in cur:
                if isinstance(item, (JSerObject, dict, list)):
                    stack.append(item)
    return found


def _extract_encrypted_version(data: bytes) -> tuple[int | None, int | None]:
    if len(data) >= 10:
        major, minor = struct.unpack_from(">2i", data, 2)
        if 0 <= major <= 100 and 0 <= minor <= 100:
            return major, minor
    return None, None


def _connector_owner_id(conn_obj: Any, block_id_by_obj: dict[int, str]) -> str:
    if not isinstance(conn_obj, JSerObject):
        return _as_str(conn_obj)
    owner = conn_obj.fields.get("fOwner")
    if isinstance(owner, JSerObject):
        if id(owner) in block_id_by_obj:
            return block_id_by_obj[id(owner)]
        # InputIfcFigure / OutputIfcFigure -> fBlockConnector -> fOwner
        bc = owner.fields.get("fBlockConnector")
        if isinstance(bc, JSerObject):
            bowner = bc.fields.get("fOwner")
            if isinstance(bowner, JSerObject):
                if id(bowner) in block_id_by_obj:
                    return block_id_by_obj[id(bowner)]
                bid = _format_block_id(bowner)
                if bid:
                    return bid
        # Fallback if owner itself is a block object
        bid = _format_block_id(owner)
        if bid:
            return bid
        return _as_str(owner.fields.get("fID") or owner.fields.get("fName") or "")
    return _as_str(owner)


def format_timer_preset(param_time: Any, *, _depth: int = 0) -> str:
    """Format a LOGO! ``Timer.fParamTime`` object or scalar into a readable preset."""
    if param_time is None or _depth > 4:
        return ""
    if isinstance(param_time, str):
        cleaned = param_time.strip()
        return "" if "JSerObject(" in cleaned else cleaned
    if isinstance(param_time, bool):
        return ""
    if isinstance(param_time, (int, float)):
        return f"{param_time:g}s"
    if isinstance(param_time, JSerObject):
        cls = _short_class(param_time.class_name)
        if cls == "Reference":
            inner_unit = param_time.fields.get("fTimeUnit")
            if isinstance(inner_unit, JSerObject):
                inner_fmt = format_timer_preset(inner_unit, _depth=_depth + 1)
                if inner_fmt:
                    return inner_fmt
            raw_ms = param_time.fields.get("fTime")
            if isinstance(raw_ms, (int, float)) and not isinstance(raw_ms, bool):
                total_secs = max(0.0, float(raw_ms) / 1000.0)
                return f"{total_secs:.1f}s" if abs(total_secs - round(total_secs)) < 1e-6 else f"{total_secs:.2f}s"
            return ""
        raw_ms = param_time.fields.get("fTime")
        if not isinstance(raw_ms, (int, float)) or isinstance(raw_ms, bool):
            return ""
        total_secs = max(0.0, float(raw_ms) / 1000.0)
        if cls in ("Hours", "UnlimitedHours", "Minutes"):
            total_min = round(total_secs / 60.0)
            hrs, mins = divmod(total_min, 60)
            return f"{hrs:02d}:{mins:02d}"
        if abs(total_secs - round(total_secs)) < 1e-6:
            return f"{total_secs:.1f}s"
        return f"{total_secs:.2f}s"
    return ""


def _decode_message_lines(raw_rtf: Any) -> list[str]:
    if isinstance(raw_rtf, str):
        return [line.strip() for line in rtf_to_plain_text(raw_rtf).splitlines() if line.strip()]
    if not isinstance(raw_rtf, list):
        return []

    def resolved_ref(value: Any) -> tuple[str, str] | None:
        if not isinstance(value, JSerObject):
            return None
        fields = value.fields
        block = fields.get("fBlock")
        block_id = _format_block_id(block) if isinstance(block, JSerObject) else ""
        if not block_id:
            block_id = _as_str(fields.get("fBlockNumber") or fields.get("fBlock") or "")
        param = _as_str(
            fields.get("fParamName")
            or fields.get("fParameterName")
            or fields.get("fName")
            or fields.get("fParameter")
        )
        if block_id or param:
            return block_id, param
        return None

    def decode_item(item: JSerObject) -> str:
        contents = item.fields.get("fContents")
        if not isinstance(contents, list):
            return ""
        out: list[str] = []
        explicit_refs: list[Any] = []
        for key in ("fRef", "fParamRef", "fParameterRef", "fBlockRef"):
            ref = item.fields.get(key)
            if ref is not None:
                explicit_refs.append(ref)
        mp = item.fields.get("fMessageParameter")
        if isinstance(mp, JSerObject):
            explicit_refs.extend(mp.fields.get(key) for key in ("fRef", "fParamRef", "fParameterRef", "fBlockRef"))
        ref_index = 0
        i = 0
        while i < len(contents):
            code = contents[i]
            if not isinstance(code, int):
                i += 1
                continue
            if code in (20, 21, 22):
                ref = explicit_refs[ref_index] if ref_index < len(explicit_refs) else None
                ref_index += 1
                resolved = resolved_ref(ref)
                if resolved:
                    block_id, param = resolved
                    if code == 22:
                        out.append(f"[BAR:{block_id or 'IO'}]")
                    elif param:
                        out.append(f"[{block_id or 'B000'}.{param}]")
                    else:
                        out.append(f"[{block_id or 'PARAM'}]")
                else:
                    encoded = contents[i + 1] if i + 1 < len(contents) else None
                    trailing = contents[i + 2] if i + 2 < len(contents) else None
                    if code in (20, 22) and encoded == 0 and isinstance(trailing, int):
                        encoded = trailing
                    block_id = ""
                    if isinstance(encoded, int) and encoded > 0:
                        block_id = f"B{encoded:03d}"
                    if code == 20:
                        out.append(f"[{block_id or 'PARAM'}]")
                    elif code == 21:
                        param_code = trailing if isinstance(trailing, int) else "Param"
                        out.append(f"[{block_id or 'PARAM'}.{param_code}]")
                    else:
                        out.append(f"[BAR:{block_id or 'IO'}]")
                i += 3 if code in (20, 21, 22) and i + 2 < len(contents) else 1
                continue
            if code >= 32:
                out.append(_xml_safe_char(code))
            elif code in (20, 21):
                out.append("[B0xx.Param]" if code == 21 else "[B0xx]")
            elif code == 22:
                out.append("[BAR]" if isinstance(item.fields.get("fBarInfo"), JSerObject) else "[IO]")
            i += 1
        return "".join(out).strip("\x00 ").rstrip()

    lines: list[tuple[int, str]] = []
    for item in raw_rtf:
        if not isinstance(item, JSerObject) or _short_class(item.class_name) != "MessageLineRTF":
            continue
        line_number = item.fields.get("fLineNumber")
        try:
            number = int(line_number)
        except (TypeError, ValueError):
            number = 999
        text = decode_item(item)
        if text:
            lines.append((number, text))
    lines.sort(key=lambda pair: pair[0])
    return [text for _number, text in lines]


def _mark_nested_timers_seen(root: Any, seen_param_ids: set[int]) -> None:
    """Mark all ``Timer`` descendants reachable from ``root`` as consumed parameters."""
    stack: list[Any] = []
    if isinstance(root, JSerObject):
        stack.extend(root.fields.values())
    elif isinstance(root, (list, tuple)):
        stack.extend(root)
    elif isinstance(root, dict):
        stack.extend(root.values())
    visited: set[int] = set()
    while stack:
        cur = stack.pop()
        if isinstance(cur, JSerObject):
            oid = id(cur)
            if oid in visited:
                continue
            visited.add(oid)
            if _short_class(cur.class_name) == "Timer":
                seen_param_ids.add(oid)
                continue
            stack.extend(cur.fields.values())
            stack.extend(cur.annotations)
        elif isinstance(cur, (list, tuple)):
            stack.extend(cur)
        elif isinstance(cur, dict):
            stack.extend(cur.values())


def _record_param(param: Any, block_id: str, diagram: Diagram) -> None:
    if not isinstance(param, JSerObject):
        return
    sname = _short_class(param.class_name)
    if sname == "Timer":
        raw_pt = param.fields.get("fParamTime")
        formatted_pt = format_timer_preset(raw_pt)
        diagram.timers.append(
            TimerParam(
                block_id=block_id or _as_str(param.fields.get("fBlockNumber") or param.fields.get("fID") or ""),
                param_time=formatted_pt,
                passed_time=param.fields.get("fPassedTime"),
                available_time_units=param.fields.get("fAvailableTimeUnits"),
            )
        )
    elif sname == "CounterParameter":
        diagram.counters.append(
            CounterParam(
                block_id=block_id or _as_str(param.fields.get("fBlockNumber") or param.fields.get("fID") or ""),
                count=param.fields.get("fCount"),
                min_value=param.fields.get("fMin"),
                max_value=param.fields.get("fMax"),
                start_value=param.fields.get("fStartValue"),
                on_threshold=_unwrap_int_or_ref(param.fields.get("fOn")),
                off_threshold=_unwrap_int_or_ref(param.fields.get("fOff")),
                mode=param.fields.get("fMode"),
                long_counter=param.fields.get("fLongCounter"),
            )
        )
    elif sname == "PIDParameter":
        diagram.pids.append(
            PidParam(
                block_id=block_id or _as_str(param.fields.get("fBlockNumber") or param.fields.get("fID") or ""),
                loop_gain=param.fields.get("fLoopGain"),
                integral_timer=param.fields.get("fIntegralTimer"),
                sample_timer=param.fields.get("fSampleTimer"),
                setpoint=param.fields.get("fSetpoint"),
                manual_output=param.fields.get("fManualOutput"),
                direction=param.fields.get("fDirection"),
                decimal_place=param.fields.get("fDecimalPlace"),
            )
        )
    elif sname == "MessageParameter":
        rtf_entries = param.fields.get("fMessageRTFs")
        has_structured_text = isinstance(rtf_entries, list) and any(
            isinstance(entry, JSerObject) for entry in rtf_entries
        )
        if not has_structured_text:
            raw_lines = param.fields.get("fMessage")
            if isinstance(raw_lines, list):
                rows: list[str] = []
                for line in raw_lines:
                    if not isinstance(line, JSerObject) or _short_class(line.class_name) != "MessageLine":
                        continue
                    text = line.fields.get("fText")
                    if not isinstance(text, str):
                        continue
                    text = text.rstrip("\x00")
                    block_param = line.fields.get("fBlockParameter")
                    if isinstance(block_param, JSerObject):
                        ref_block = block_param.fields.get("fBlock")
                        ref_id = _format_block_id(ref_block) if isinstance(ref_block, JSerObject) else ""
                        param_name = _as_str(
                            block_param.fields.get("fParameterItemIdentifier")
                            or block_param.fields.get("fParameterName")
                            or block_param.fields.get("fName")
                            or ""
                        )
                        tag = f"[{ref_id or 'PARAM'}{'.' + param_name if param_name else ''}]"
                        position = line.fields.get("fParameterPosition")
                        try:
                            pos = max(0, min(len(text), int(position)))
                        except (TypeError, ValueError):
                            pos = len(text)
                        text = text[:pos] + tag + text[pos:]
                    rows.append(text)
                if len(rows) > 4:
                    rows = rows[:4]
                if rows:
                    normalized = (rows + [""] * 4)[:4]
                else:
                    normalized = []
                if normalized and any(text.strip() for text in normalized):
                    parent_block = param.fields.get("fBlock")
                    owning_id = _format_block_id(parent_block) if isinstance(parent_block, JSerObject) else block_id
                    existing = {
                        (message.block_id, tuple(message.lines), message.text_id)
                        for message in diagram.messages
                    }
                    text_id = _unwrap_int_or_ref(param.fields.get("fMsgNumber"))
                    key = (owning_id or "", tuple(normalized), text_id)
                    if key not in existing:
                        priority = _unwrap_int_or_ref(param.fields.get("fPriority"))
                        ack = param.fields.get("fReceipt")
                        char_set = param.fields.get("fDefaultCharSetID")
                        diagram.messages.append(
                            MessageText(
                                block_id=owning_id or "",
                                text_id=text_id,
                                char_set=char_set,
                                show_dest="BM",
                                priority=priority,
                                ack=ack,
                                lines=normalized,
                                message_line_rtf="\n".join(normalized),
                            )
                        )
    elif sname == "MessageParameter$MessageText":
        owner = param.fields.get("fOwner")
        owner_fields = owner.fields if isinstance(owner, JSerObject) else {}
        parent_block = owner_fields.get("fBlock")
        parent_fields = parent_block.fields if isinstance(parent_block, JSerObject) else owner_fields
        if isinstance(parent_block, JSerObject):
            owning_block_id = _format_block_id(parent_block)
        else:
            owning_block_id = ""
        priority = _unwrap_int_or_ref(parent_fields.get("fPriority"))
        if priority is None:
            priority = _unwrap_int_or_ref(owner_fields.get("fPriority"))
        ack = owner_fields.get("fReceipt")
        if not isinstance(ack, bool):
            ack = parent_fields.get("fReceipt")
        if not isinstance(ack, bool):
            ack = parent_fields.get("fAck")
        rtf = param.fields.get("fMessageLineRTF")
        lines = _decode_message_lines(rtf)
        clean_rtf = "\n".join(lines)
        diagram.messages.append(
            MessageText(
                block_id=owning_block_id or block_id or _as_str(param.fields.get("fBlockNumber") or param.fields.get("fID") or ""),
                text_id=param.fields.get("fTextID"),
                char_set=param.fields.get("fCharSet"),
                show_dest=param.fields.get("fShowDest"),
                show_on_web_server=param.fields.get("fShowOnWebServer"),
                ticker_type=param.fields.get("fTickerType"),
                message_line_rtf=clean_rtf,
                priority=priority,
                ack=ack,
                lines=lines,
            )
        )


def parse_lsc_bytes(data: bytes, *, path: str = "") -> ProjectDossier:
    """Parse a cleartext ``0x77 0x10`` or encrypted ``0x77 0x71`` LOGO! file."""
    ext = Path(path).suffix.lower() if path else ""
    body = data[4:] if data.startswith(b"\xac\xed\x00\x05") else data

    if body.startswith(MAGIC_ENCRYPTED_LSC):
        major, minor = _extract_encrypted_version(body)
        diag = make_oa004(OA004_PROTECTED_MESSAGE, location=path)
        ext_hdr = extract_extended_header(body) or {}
        return ProjectDossier(
            path=path,
            format_id="lsc",
            metadata_only=True,
            version=VersionInfo(
                major=major,
                minor=minor,
                zoom_percent=ext_hdr.get("zoom_percent"),
                figure_count=ext_hdr.get("figure_count"),
            ),
            diagnostics=[diag],
            settings={"encrypted": True, **ext_hdr},
        )

    reader = JavaSerReader(data)
    roots = reader.read_all_roots()

    version = VersionInfo()
    if reader.header is not None:
        version.major = reader.header.major
        version.minor = reader.header.minor
        version.zoom_percent = reader.header.zoom_percent
        version.figure_count = reader.header.figure_count
    elif roots and isinstance(roots[0], bytes) and len(roots[0]) >= 16:
        hdr = parse_lsc_header_block(roots[0])
        if hdr is not None:
            version.major = hdr.major
            version.minor = hdr.minor
            version.zoom_percent = hdr.zoom_percent
            version.figure_count = hdr.figure_count

    kind = "kop" if ext == ".lld" else "fbd"
    format_id = "lld" if ext == ".lld" else "lsc"
    if roots and isinstance(roots[-1], JSerObject):
        root_name = _short_class(roots[-1].class_name)
        if root_name == "LogoDrawingKOP":
            kind = "kop"
            format_id = "lld"
        elif root_name == "LogoDrawing":
            kind = "fbd"
            format_id = "lsc"

    diagram = Diagram(kind=kind, name=Path(path).stem if path else "")
    dossier = ProjectDossier(
        path=path,
        format_id=format_id,
        metadata_only=False,
        version=version,
        diagrams=[diagram],
    )

    comment_map: dict[str, str] = {}
    input_name_map: dict[str, str] = {}
    all_objects = _walk_objects(roots)

    # First pass: collect lookup maps, hardware, version, settings, history
    for obj in all_objects:
        sname = _short_class(obj.class_name)
        if sname == "LogoDrawingKOP":
            diagram.kind = "kop"
            dossier.format_id = "lld"
        if sname in ("LogoDrawing", "LogoDrawingKOP", "WiringDiagram"):
            hw = obj.fields.get("fHardware")
            if hw is not None and not dossier.hardware:
                dossier.hardware = _short_class(hw.class_name) if isinstance(hw, JSerObject) else _as_str(hw)
        elif sname == "Version":
            if obj.fields.get("fBuild") is not None:
                dossier.version.build = _as_str(obj.fields.get("fBuild"))
            if obj.fields.get("fRevision") is not None:
                dossier.version.revision = _as_str(obj.fields.get("fRevision"))
            if obj.fields.get("fBuildTime") is not None:
                dossier.version.build_time = _as_str(obj.fields.get("fBuildTime"))
        elif sname == "CommentManager":
            ht = obj.fields.get("fHashtable")
            if isinstance(ht, dict):
                for k, v in ht.items():
                    key = _as_str(k)
                    txt = _as_str(v).strip()
                    if key and txt:
                        comment_map[key] = txt
        elif sname == "InputNamesManager":
            ht = obj.fields.get("fHashtable")
            if isinstance(ht, dict):
                for k, v in ht.items():
                    key = _as_str(k)
                    txt = _as_str(v).strip()
                    if key and txt:
                        input_name_map[key] = txt

    # Second pass: extract real BlockFigure -> fBlock nodes and build lookup table
    block_id_by_obj: dict[int, str] = {}
    seen_param_ids: set[int] = set()
    block_objs: list[tuple[str, JSerObject]] = []
    attached_comment_ids: set[int] = set()
    attached_comment_texts: set[str] = set()

    for obj in all_objects:
        sname = _short_class(obj.class_name)
        if sname not in ("BlockFigure", "UDFBlockFigure"):
            continue
        cfig = obj.fields.get("fCommentFigure")
        if isinstance(cfig, JSerObject):
            attached_comment_ids.add(id(cfig))
        fblock = obj.fields.get("fBlock")
        if isinstance(fblock, JSerObject):
            opcode = _opcode_for_block_class(fblock.class_name)
            kop_op = (
                _resolve_kop_operand(fblock)
                if opcode in ("COIL", "CONTACT", "NC_CONTACT", "ANALOG_COIL", "ANALOG_CONTACT")
                else ""
            )
            bid = _format_block_id(fblock) or str(len(diagram.blocks) + 1)
            if opcode in ("COIL", "ANALOG_COIL") and bid in ("?0", "B000", ""):
                bid = kop_op or f"{opcode}{len(diagram.blocks) + 1}"
            if opcode == "ANALOG_CONTACT" and bid in ("?0", "B000", "") and kop_op:
                bid = kop_op
            user_name = _as_str(fblock.fields.get("fUserDefinedName"))
            udf_name = _as_str(fblock.fields.get("identifier") or fblock.fields.get("realHWType"))
            name = user_name or udf_name or kop_op or input_name_map.get(bid, "")
            comment = _extract_comment_from_figure(obj) or comment_map.get(bid, "")
            if comment:
                attached_comment_texts.add(comment.strip().lower())
            # Ensure duplicate KOP CoilBlock / ContactBlock instances get unique diagram IDs
            existing_ids = {b.id for b in diagram.blocks}
            if (
                opcode in ("COIL", "CONTACT", "NC_CONTACT", "POWER_RAIL", "ANALOG_COIL", "ANALOG_CONTACT")
                and bid in existing_ids
            ):
                seq = 2
                base_bid = kop_op if (opcode in ("COIL", "ANALOG_COIL") and kop_op) else bid
                while f"{base_bid}_{seq}" in existing_ids:
                    seq += 1
                bid = f"{base_bid}_{seq}"
            blk_params, raw_param = _decode_block_params(fblock)
            if raw_param is not None and id(raw_param) not in seen_param_ids:
                seen_param_ids.add(id(raw_param))
                _record_param(raw_param, bid, diagram)
                t_inner = raw_param.fields.get("fTimer")
                if isinstance(t_inner, JSerObject) and id(t_inner) not in seen_param_ids:
                    seen_param_ids.add(id(t_inner))
                    _record_param(t_inner, bid, diagram)
                # Nested child/UDF/APULSE/WIPE/PI and warning sub-timers are
                # exposed via block.params or their parent block; never emit them
                # again as orphaned top-level TimerParam entries with empty block IDs.
                _mark_nested_timers_seen(raw_param, seen_param_ids)
            _mark_nested_timers_seen(fblock, seen_param_ids)
            block_id_by_obj[id(fblock)] = bid
            block_id_by_obj[id(obj)] = bid
            block_objs.append((bid, fblock))
            if not dossier.hardware:
                hw = fblock.fields.get("fHardware")
                if isinstance(hw, JSerObject):
                    dossier.hardware = _short_class(hw.class_name)
        else:
            blk_params = {}
            bid = _as_str(
                obj.fields.get("fID")
                or obj.fields.get("fBlockNumber")
                or obj.fields.get("fName")
                or len(diagram.blocks) + 1
            )
            opcode = _as_str(obj.fields.get("fOpcode") or obj.fields.get("fType") or "")
            name = _as_str(obj.fields.get("fName") or input_name_map.get(bid, ""))
            comment = _extract_comment_from_figure(obj) or comment_map.get(bid, "")
            if comment:
                attached_comment_texts.add(comment.strip().lower())
            block_id_by_obj[id(obj)] = bid

        diagram.blocks.append(
            BlockNode(
                id=bid,
                opcode=opcode,
                name=name,
                comment=comment,
                position=_extract_position(obj),
                params=blk_params,
            )
        )

    # Third pass: extract logical wires directly from fBlock.fInConnectors
    seen_edges: set[tuple[str, str, str, bool]] = set()
    seen_pairs: set[tuple[str, str]] = set()
    for dst_id, fblock in block_objs:
        in_conns = fblock.fields.get("fInConnectors")
        if not isinstance(in_conns, list):
            continue
        for conn in in_conns:
            if not isinstance(conn, JSerObject):
                continue
            dst_pin = _as_str(conn.fields.get("fConnectorName"))
            negate = bool(conn.fields.get("fNegated", False))
            param = conn.fields.get("fParameter")
            if isinstance(param, JSerObject) and id(param) not in seen_param_ids:
                seen_param_ids.add(id(param))
                _record_param(param, dst_id, diagram)
            prev_list: list[JSerObject] = []
            prev_ids: set[int] = set()
            prev = conn.fields.get("fPreviousConnector")
            if isinstance(prev, JSerObject):
                prev_list.append(prev)
                prev_ids.add(id(prev))
            prevs = conn.fields.get("fPreviousConnectors")
            if isinstance(prevs, list):
                for p in prevs:
                    if isinstance(p, JSerObject) and id(p) not in prev_ids:
                        prev_list.append(p)
                        prev_ids.add(id(p))
            for pconn in prev_list:
                src_owner = pconn.fields.get("fOwner")
                src_id = (
                    block_id_by_obj.get(id(src_owner), _format_block_id(src_owner))
                    if isinstance(src_owner, JSerObject)
                    else ""
                )
                src_pin = _as_str(pconn.fields.get("fConnectorName"))
                if src_id and dst_id and src_id != dst_id:
                    edge_key = (src_id, dst_id, dst_pin, negate)
                    if edge_key not in seen_edges:
                        seen_edges.add(edge_key)
                        seen_pairs.add((src_id, dst_id))
                        diagram.connections.append(
                            ConnectionEdge(
                                source_block=src_id,
                                source_pin=src_pin,
                                target_block=dst_id,
                                target_pin=dst_pin,
                                negate=negate,
                                kind="elbow",
                            )
                        )

    # Fourth pass: FixedElbowConnection fallback, comments, cut connectors, rails, remaining params, settings
    for obj in all_objects:
        sname = _short_class(obj.class_name)
        if sname == "FixedElbowConnection":
            src = obj.fields.get("fStart") or obj.fields.get("fStartConnector") or obj.fields.get("fSource")
            dst = obj.fields.get("fEnd") or obj.fields.get("fEndConnector") or obj.fields.get("fTarget")
            src_id = _connector_owner_id(src, block_id_by_obj)
            dst_id = _connector_owner_id(dst, block_id_by_obj)
            src_pin = _as_str(src.fields.get("fIndex") if isinstance(src, JSerObject) else "")
            dst_pin = _as_str(dst.fields.get("fIndex") if isinstance(dst, JSerObject) else "")
            negate = bool(obj.fields.get("fNegate", False))
            if src_id and dst_id and src_id != dst_id and (src_id, dst_id) not in seen_pairs:
                edge_key = (src_id, dst_id, dst_pin, negate)
                if edge_key not in seen_edges:
                    seen_edges.add(edge_key)
                    seen_pairs.add((src_id, dst_id))
                    diagram.connections.append(
                        ConnectionEdge(
                            source_block=src_id,
                            source_pin=src_pin,
                            target_block=dst_id,
                            target_pin=dst_pin,
                            negate=negate,
                            kind="elbow",
                        )
                    )
        elif sname == "CommentTextFigure":
            if id(obj) in attached_comment_ids:
                continue
            text = _extract_comment_from_figure(obj)
            if text and text.strip().lower() not in attached_comment_texts:
                diagram.comments.append(CommentNote(text=text, position=_extract_position(obj)))
        elif sname in ("InputCutConnectFigure", "OutputCutConnectFigure"):
            pos = _extract_position(obj)
            tf = obj.fields.get("fCCTextFigure")
            label_txt = ""
            if isinstance(tf, JSerObject):
                label_txt = _as_str(tf.fields.get("fWholeText") or tf.fields.get("fLineText") or "").strip()
            diagram.cut_connectors.append(
                {
                    "kind": sname,
                    "label": label_txt,
                    "position": pos.to_dict() if pos else None,
                }
            )
        elif sname == "LeftPowerRailFigure":
            pos = _extract_position(obj)
            diagram.power_rails.append(
                {
                    "kind": sname,
                    "position": pos.to_dict() if pos else None,
                }
            )
        elif sname in ("Timer", "CounterParameter", "PIDParameter", "MessageParameter", "MessageParameter$MessageText"):
            if id(obj) not in seen_param_ids:
                seen_param_ids.add(id(obj))
                _record_param(obj, "", diagram)
        elif sname == "BlockVMMappingInfo$Param2VMInfo":
            dossier.vm_mappings.append(
                VmMapping(
                    address=obj.fields.get("address"),
                    length=obj.fields.get("length"),
                    param_item=obj.fields.get("paramItem"),
                )
            )
        elif sname == "EmailSetting":
            dossier.settings["EmailSetting.password"] = redact_secret(obj.fields.get("password"))
        elif sname == "DrawingProperties":
            props: dict[str, Any] = {}
            for k, v in obj.fields.items():
                if k == "fPassword":
                    props["DrawingProperties.fPassword"] = redact_secret(v)
                elif is_sensitive_field(str(k)):
                    props[k] = redact_secret(v)
                else:
                    props[k] = _as_str(v)
            dossier.settings["DrawingProperties"] = props
            dossier.settings["DrawingProperties.fPassword"] = redact_secret(
                obj.fields.get("fPassword")
            )
        elif sname == "WiringDiagram" and "fPassword" in obj.fields:
            dossier.settings["WiringDiagram.fPassword"] = redact_secret(
                obj.fields.get("fPassword")
            )
        elif sname == "Modular0" and "uploadPsw" in obj.fields:
            dossier.settings["Modular0.uploadPsw"] = redact_secret(obj.fields.get("uploadPsw"))
        elif sname == "DrawingHistoryEntry":
            dossier.history.append(
                DrawingHistoryEntry(
                    author=_as_str(obj.fields.get("fAuthor") or obj.fields.get("author") or ""),
                    date=_as_str(obj.fields.get("fDate") or obj.fields.get("date") or ""),
                    comment=_as_str(obj.fields.get("fComment") or obj.fields.get("comment") or ""),
                )
            )
        elif sname == "NetworkConfiguration":
            hw_cfg = _as_str(obj.fields.get("fHardware") or "") or dossier.hardware
            if hw_cfg and not dossier.hardware:
                dossier.hardware = hw_cfg
            dossier.settings["NetworkConfiguration"] = {
                "hardware": hw_cfg,
                "ip": _as_str(obj.fields.get("fIPAddress") or ""),
                "subnet": _as_str(obj.fields.get("fSubnetMask") or ""),
                "gateway": _as_str(obj.fields.get("fGateWay") or obj.fields.get("fGateway") or ""),
            }
            raw_conns = obj.fields.get("fEthernetConnections")
            if isinstance(raw_conns, list):
                for c_idx, conn_obj in enumerate(raw_conns, start=1):
                    if isinstance(conn_obj, JSerObject):
                        dossier.ethernet_connections.append(
                            _extract_ethernet_connection(conn_obj, c_idx)
                        )
        elif sname == "CloudTransferSetting":
            cloud_info: dict[str, Any] = {
                "enableSyncTime": bool(obj.fields.get("enableSyncTime", False)),
                "formatStyle": obj.fields.get("formatStyle") if isinstance(obj.fields.get("formatStyle"), int) else 0,
                "syncInterval": obj.fields.get("syncInterval") if isinstance(obj.fields.get("syncInterval"), int) else 0,
                "dataRecordCount": len(obj.fields.get("dataRecords")) if isinstance(obj.fields.get("dataRecords"), list) else 0,
            }
            for secret_key in ("password", "fPassword", "token", "secret", "accessKey"):
                if secret_key in obj.fields:
                    cloud_info[secret_key] = redact_secret(obj.fields.get(secret_key))
            dossier.settings["CloudTransferSetting"] = cloud_info

    # Redact any sensitive credential fields recursively before exposing settings.
    dossier.settings = redact_mapping(dossier.settings)

    # Build HardwareProfile from collected NetworkConfiguration + CloudTransferSetting + I/O counts
    net_cfg = dossier.settings.get("NetworkConfiguration")
    cloud_cfg = dossier.settings.get("CloudTransferSetting")
    hw_model = dossier.hardware or (net_cfg.get("hardware", "") if isinstance(net_cfg, dict) else "")
    dossier.hardware_profile = HardwareProfile(
        model=hw_model,
        family=_classify_logo_family(hw_model),
        ip=net_cfg.get("ip", "") if isinstance(net_cfg, dict) else "",
        subnet=net_cfg.get("subnet", "") if isinstance(net_cfg, dict) else "",
        gateway=net_cfg.get("gateway", "") if isinstance(net_cfg, dict) else "",
        cloud_enabled=bool(isinstance(cloud_cfg, dict)),
        io_summary=compute_io_summary(dossier.diagrams, hw_model),
    )

    # Extract embedded UDF sub-diagrams from UDFBlock.children / fInDeputies / fOutDeputies
    _extract_embedded_udf_diagrams(block_objs, diagram, dossier)

    # Mark ConnectionEdge.is_cut from extracted cut-connector labels (e.g. "B029/2")
    if diagram.cut_connectors and diagram.connections:
        cut_src_ids: set[str] = set()
        cut_dst_ids: set[str] = set()
        for cc in diagram.cut_connectors:
            lbl = str(cc.get("label") or "").strip()
            if not lbl:
                continue
            blk_ref = lbl.split("/", 1)[0].strip()
            if cc.get("kind") == "InputCutConnectFigure":
                cut_src_ids.add(blk_ref)
            elif cc.get("kind") == "OutputCutConnectFigure":
                cut_dst_ids.add(blk_ref)
        for conn in diagram.connections:
            if conn.source_block in cut_src_ids or conn.target_block in cut_dst_ids:
                conn.is_cut = True

    return dossier


_SERIES_IO_LIMITS: dict[str, dict[str, tuple[int, int]]] = {
    "LOGO! 9.0 / 9.1 (0BA3)": {
        "DI": (8, 64), "DQ": (4, 60), "AI": (4, 16), "AQ": (0, 16),
        "M": (128, 128), "AM": (128, 128), "NI": (512, 512), "NQ": (480, 480),
        "NAI": (128, 128), "NAQ": (128, 128),
    },
    "LOGO! 8 (0BA8)": {
        "DI": (8, 24), "DQ": (4, 20), "AI": (4, 8), "AQ": (0, 8),
        "M": (64, 64), "AM": (64, 64), "NI": (64, 64), "NQ": (64, 64),
        "NAI": (32, 32), "NAQ": (16, 16),
    },
    "LOGO! 7 (0BA7)": {"DI": (8, 24), "DQ": (4, 16), "AI": (4, 8), "AQ": (0, 2), "M": (27, 27), "AM": (16, 16)},
    "LOGO! 6 (0BA6)": {"DI": (8, 24), "DQ": (4, 16), "AI": (4, 8), "AQ": (0, 2), "M": (27, 27), "AM": (6, 6)},
    "LOGO! 4/5 (0BA4/0BA5)": {"DI": (8, 24), "DQ": (4, 16), "AI": (4, 8), "AQ": (0, 2), "M": (24, 24), "AM": (6, 6)},
}
_IO_LIMITS_BASE = _SERIES_IO_LIMITS["LOGO! 8 (0BA8)"]

_IO_OPCODE_TO_KEY: dict[str, str] = {
    "I": "DI",
    "Q": "DQ",
    "AI": "AI",
    "AQ": "AQ",
    "M": "M",
    "AM": "AM",
    "NI": "NI",
    "NQ": "NQ",
    "NAI": "NAI",
    "NAQ": "NAQ",
}


def _classify_logo_family(hw: str) -> str:
    low = (hw or "").lower()
    if "9.1" in low or "9.0" in low or "0ba3" in low:
        return "LOGO! 9.0 / 9.1 (0BA3)"
    if "logo8" in low or "0ba8" in low or "8." in low:
        return "LOGO! 8 (0BA8)"
    if "logo7" in low or "0ba7" in low or "7." in low:
        return "LOGO! 7 (0BA7)"
    if "logo6" in low or "0ba6" in low or "6." in low:
        return "LOGO! 6 (0BA6)"
    if "logo5" in low or "0ba5" in low or "5." in low or "logo4" in low or "0ba4" in low or "4." in low:
        return "LOGO! 4/5 (0BA4/0BA5)"
    return "LOGO! 8 (0BA8)"


def compute_io_summary(diagrams: list[Diagram], hardware: str = "") -> dict[str, dict[str, Any]]:
    """Compute used vs. base/max I/O capacity across diagrams."""
    family = _classify_logo_family(hardware)
    limits = _SERIES_IO_LIMITS.get(family, _SERIES_IO_LIMITS["LOGO! 8 (0BA8)"])
    used_ids: dict[str, set[str]] = {k: set() for k in limits}
    for diag in diagrams:
        for blk in diag.blocks:
            key = _IO_OPCODE_TO_KEY.get((blk.opcode or "").upper())
            if key is not None:
                used_ids.setdefault(key, set()).add(blk.id)
    summary: dict[str, dict[str, Any]] = {}
    all_keys = list(limits.keys()) + [k for k in used_ids if k not in limits]
    for key in all_keys:
        base_cap, max_cap = limits.get(key, (0, 0))
        used = len(used_ids.get(key, ()))
        summary[key] = {
            "used": used,
            "base": base_cap,
            "max": max_cap,
            "expansion_required": key in ("DI", "DQ", "AI", "AQ") and used > base_cap,
        }
    return summary


def _extract_transfer_list(raw: Any, direction: str) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    if not isinstance(raw, list):
        return out
    for item in raw:
        if not isinstance(item, JSerObject):
            continue
        f = item.fields
        local_addr = _as_str(f.get("fLocalAddress") or f.get("localAddress") or "")
        remote_addr = _as_str(f.get("fRemoteAddress") or f.get("remoteAddress") or "")
        length = _unwrap_int_or_ref(f.get("fLength") if "fLength" in f else f.get("length"))
        out.append(
            {
                "direction": direction,
                "local_address": local_addr,
                "remote_address": remote_addr,
                "length": int(length) if length is not None else 0,
            }
        )
    return out


def _extract_ethernet_connection(obj: JSerObject, idx: int) -> EthernetConnection:
    f = obj.fields
    is_client = bool(f.get("fClient", False))
    role = "Client" if is_client else "Server"
    local_tsap = _as_str(f.get("fLocalTsap") or f.get("fLocalTSAP") or "")
    remote_tsap = _as_str(f.get("fRemoteTsap") or f.get("fRemoteTSAP") or "")
    remote_ip = _as_str(f.get("fRemoteIP") or f.get("fRemoteIp") or f.get("fIPAddress") or "")
    protocol = _as_str(f.get("fProtocol") or "") or "S7"
    name = _as_str(f.get("fName") or f.get("name") or "") or f"Conn {idx}"
    transfers = _extract_transfer_list(f.get("fVMReadTransactions"), "Read")
    transfers.extend(_extract_transfer_list(f.get("fVMWriteTransactions"), "Write"))
    return EthernetConnection(
        name=name,
        role=role,
        local_tsap=local_tsap,
        remote_tsap=remote_tsap,
        remote_ip=remote_ip,
        protocol=protocol,
        transfers=transfers,
    )


def _extract_embedded_udf_diagrams(
    block_objs: list[tuple[str, JSerObject]],
    parent_diagram: Diagram,
    dossier: ProjectDossier,
) -> None:
    """Extract unique embedded UDF sub-diagrams from ``UDFBlock`` objects in ``.lsc`` files.

    Deduplicates identical UDF definitions by ``(name, topology_signature)`` so multiple
    instances share one sub-diagram, and links each parent ``UDF`` block via
    ``params["udf_diagram"]``. Gracefully skips black-box UDFs with no internal children.
    Never exposes ``password``, ``encryptedPassword``, or ``udfFilePath``.
    """
    parent_by_id = {b.id: b for b in parent_diagram.blocks}
    seen_defs: dict[tuple[str, tuple[Any, ...]], str] = {}
    used_names: set[str] = {d.name for d in dossier.diagrams if d.name}

    for parent_bid, fblock in block_objs:
        if _short_class(fblock.class_name) not in ("UDFBlock", "UdfBlock"):
            continue
        raw_children = fblock.fields.get("children")
        children = [c for c in raw_children if isinstance(c, JSerObject)] if isinstance(raw_children, list) else []
        if not children:
            # Missing or protected internal payload — keep black-box UDF node intact.
            continue

        raw_in_deps = fblock.fields.get("fInDeputies")
        in_deps = [d for d in raw_in_deps if isinstance(d, JSerObject)] if isinstance(raw_in_deps, list) else []
        raw_out_deps = fblock.fields.get("fOutDeputies")
        out_deps = [d for d in raw_out_deps if isinstance(d, JSerObject)] if isinstance(raw_out_deps, list) else []

        udf_label = (
            _as_str(fblock.fields.get("identifier"))
            or _as_str(fblock.fields.get("fUserDefinedName"))
            or _as_str(fblock.fields.get("realHWType"))
            or parent_bid
        ).strip()
        if not udf_label or "JSerObject(" in udf_label or "DE.siemens.ad." in udf_label:
            udf_label = f"UDF_{parent_bid}"

        child_ops = tuple(_opcode_for_block_class(c.class_name) for c in children)
        sig = (udf_label, (child_ops, len(in_deps), len(out_deps)))
        parent_node = parent_by_id.get(parent_bid)
        if sig in seen_defs:
            if parent_node is not None:
                parent_node.params["udf_diagram"] = seen_defs[sig]
            continue

        diag_name = udf_label
        if diag_name in used_names:
            seq = 2
            while f"{udf_label}_{seq}" in used_names:
                seq += 1
            diag_name = f"{udf_label}_{seq}"
        used_names.add(diag_name)
        seen_defs[sig] = diag_name

        udf_diag = Diagram(kind="udf", name=diag_name)
        member_id_by_obj: dict[int, str] = {}
        used_block_ids: set[str] = set()
        edge_sources: list[tuple[str, JSerObject]] = []

        for idx, dep in enumerate(in_deps, start=1):
            if id(dep) in member_id_by_obj:
                continue
            bid = f"IN{idx}"
            used_block_ids.add(bid)
            member_id_by_obj[id(dep)] = bid
            dname = _as_str(dep.fields.get("fUserDefinedName")) or bid
            udf_diag.blocks.append(BlockNode(id=bid, opcode="UDF_IN", name=dname))

        for idx, child in enumerate(children, start=1):
            if id(child) in member_id_by_obj:
                continue
            op = _opcode_for_block_class(child.class_name)
            base_id = _format_block_id(child) or f"B{idx:03d}"
            bid = base_id
            seq = 2
            while bid in used_block_ids:
                bid = f"{base_id}_{seq}"
                seq += 1
            used_block_ids.add(bid)
            member_id_by_obj[id(child)] = bid
            cname = _as_str(child.fields.get("fUserDefinedName"))
            cparams, _ = _decode_block_params(child)
            # Strip any accidental repr leaks
            clean_params = {
                k: v
                for k, v in cparams.items()
                if isinstance(v, (str, int, float, bool))
                and "JSerObject(" not in str(v)
                and "DE.siemens.ad." not in str(v)
            }
            udf_diag.blocks.append(BlockNode(id=bid, opcode=op, name=cname, params=clean_params))
            edge_sources.append((bid, child))

        for idx, dep in enumerate(out_deps, start=1):
            if id(dep) in member_id_by_obj:
                continue
            bid = f"OUT{idx}"
            used_block_ids.add(bid)
            member_id_by_obj[id(dep)] = bid
            dname = _as_str(dep.fields.get("fUserDefinedName")) or bid
            udf_diag.blocks.append(BlockNode(id=bid, opcode="UDF_OUT", name=dname))
            edge_sources.append((bid, dep))

        seen_edges: set[tuple[str, str, str, bool]] = set()
        for dst_id, jobj in edge_sources:
            in_conns = jobj.fields.get("fInConnectors")
            if not isinstance(in_conns, list):
                continue
            for conn in in_conns:
                if not isinstance(conn, JSerObject):
                    continue
                dst_pin = _as_str(conn.fields.get("fConnectorName"))
                negate = bool(conn.fields.get("fNegated", False))
                prev_list: list[JSerObject] = []
                prev_ids: set[int] = set()
                prev = conn.fields.get("fPreviousConnector")
                if isinstance(prev, JSerObject):
                    prev_list.append(prev)
                    prev_ids.add(id(prev))
                prevs = conn.fields.get("fPreviousConnectors")
                if isinstance(prevs, list):
                    for p in prevs:
                        if isinstance(p, JSerObject) and id(p) not in prev_ids:
                            prev_list.append(p)
                            prev_ids.add(id(p))
                for pconn in prev_list:
                    owner = pconn.fields.get("fOwner")
                    if not isinstance(owner, JSerObject):
                        continue
                    src_id = member_id_by_obj.get(id(owner))
                    if not src_id or src_id == dst_id:
                        continue
                    src_pin = _as_str(pconn.fields.get("fConnectorName"))
                    ekey = (src_id, dst_id, dst_pin, negate)
                    if ekey not in seen_edges:
                        seen_edges.add(ekey)
                        udf_diag.connections.append(
                            ConnectionEdge(
                                source_block=src_id,
                                source_pin=src_pin,
                                target_block=dst_id,
                                target_pin=dst_pin,
                                negate=negate,
                            )
                        )

        dossier.diagrams.append(udf_diag)
        if parent_node is not None:
            parent_node.params["udf_diagram"] = diag_name


def parse_lsc_file(path: str | Path) -> ProjectDossier:
    """Read and parse a ``.lsc`` or ``.lld`` file from disk."""
    file_path = Path(path)
    return parse_lsc_bytes(file_path.read_bytes(), path=str(file_path))