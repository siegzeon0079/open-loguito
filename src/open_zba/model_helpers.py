"""Serialization and RTF helpers for the public domain model."""

from __future__ import annotations

import re
from typing import Any

_MAX_JSON_SAFE_DEPTH = 32
_RTF_DEST_RE = re.compile(r"\{\\\*(?:[^{}]|\{[^{}]*\})*\}")
_RTF_HEX_RE = re.compile(r"\\'([0-9a-fA-F]{2})")
_RTF_CTRL_RE = re.compile(r"\\[a-zA-Z]+-?\d* ?")

def rtf_to_plain_text(value: Any) -> str:
    """Safely convert an RTF string (or fallback value) into readable plain text.

    Pure stdlib, never raises on malformed RTF, and preserves ASCII/Latin text.
    """
    if value is None:
        return ""
    if not isinstance(value, str):
        text = str(_json_safe(value))
    else:
        text = value
    if not text:
        return ""
    if not text.lstrip().startswith("{\\rtf"):
        return text.replace("\x00", "").strip()
    # Iteratively drop destination groups {\*\...}
    cleaned = text
    for _ in range(4):
        updated = _RTF_DEST_RE.sub("", cleaned)
        if updated == cleaned:
            break
        cleaned = updated
    # Drop font/color/stylesheet headers when well-formed
    cleaned = re.sub(r"\{\\(?:fonttbl|colortbl|stylesheet|info)(?:[^{}]|\{[^{}]*\})*\}", "", cleaned)
    # Convert line breaks & common escapes before stripping generic control words
    cleaned = cleaned.replace("\\par", "\n").replace("\\line", "\n").replace("\\tab", "\t")
    cleaned = cleaned.replace("\\{", "{").replace("\\}", "}").replace("\\\\", "\\")
    cleaned = _RTF_HEX_RE.sub(lambda m: bytes.fromhex(m.group(1)).decode("cp1252", errors="replace"), cleaned)
    cleaned = _RTF_CTRL_RE.sub("", cleaned)
    cleaned = cleaned.replace("{", "").replace("}", "").replace("\x00", "")
    return "\n".join(line.strip() for line in cleaned.splitlines() if line.strip())

def _json_safe(val: Any, *, _depth: int = 0, _seen: set[int] | None = None) -> Any:
    """Convert non-JSON-native values to depth-bounded, cycle-safe JSON primitives."""
    if val is None or isinstance(val, (str, int, float, bool)):
        return val
    if isinstance(val, (bytes, bytearray)):
        return val.hex()
    cname = getattr(val, "class_name", None)
    if cname:
        name = getattr(val, "name", None)
        if isinstance(name, str) and name:
            return f"<{cname}.{name}>"
        return f"<{cname}>"
    if _depth >= _MAX_JSON_SAFE_DEPTH:
        return "<max-depth>"
    seen = set() if _seen is None else _seen
    oid = id(val)
    if oid in seen:
        return "<cycle>"
    if isinstance(val, dict):
        seen.add(oid)
        try:
            return {
                str(k): _json_safe(v, _depth=_depth + 1, _seen=seen)
                for k, v in val.items()
            }
        finally:
            seen.discard(oid)
    if isinstance(val, (list, tuple)):
        seen.add(oid)
        try:
            return [_json_safe(v, _depth=_depth + 1, _seen=seen) for v in val]
        finally:
            seen.discard(oid)
    return str(val)
