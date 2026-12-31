"""Primitive class, scalar, identifier, and position decoding helpers."""

from __future__ import annotations

from typing import Any

from open_zba.javaser import JSerObject
from open_zba.model import Position
from open_zba.parser_lsc_constants import _OPCODE_MAP, _TRUNC_ALIAS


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
