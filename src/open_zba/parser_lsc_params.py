"""Typed LOGO! block-parameter, clock, and timer decoding helpers."""

from __future__ import annotations

from typing import Any

from open_zba.javaser import JSerObject
from open_zba.parser_lsc_constants import _CAM_DEFAULT_MODES, _MATH_OP_MAP
from open_zba.parser_lsc_values import (
    _as_str,
    _extract_measurement_params,
    _find_block_param,
    _short_class,
    _unwrap_int_or_ref,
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
        for src_key, dst_key in (
            ("fMaintenanceInterval", "maint"),
            ("fOperatingTime", "operating"),
            ("fOperatingTimeStart", "start"),
        ):
            vv = _unwrap_int_or_ref(param.fields.get(src_key))
            if vv is not None:
                out[dst_key] = vv
        for src_key, dst_key in (("fMI_Timer", "maint"), ("fOT_StartTimer", "start")):
            timer = param.fields.get(src_key)
            if isinstance(timer, JSerObject):
                preset = format_timer_preset(timer.fields.get("fParamTime"))
                if preset:
                    out[dst_key] = preset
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
