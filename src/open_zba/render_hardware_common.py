"""Shared escaping and link helpers for hardware renderers."""

from __future__ import annotations

import html
import re
from typing import Any

_MONO = "ui-monospace, SFMono-Regular, Menlo, Consolas, monospace"

_SANS = "ui-sans-serif, system-ui, -apple-system, Segoe UI, Roboto, sans-serif"

_CTRL_CHARS_RE = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\ud800-\udfff\ufffe\uffff]")

_DANGEROUS_CSV_PREFIXES = ("=", "+", "-", "@", "\t", "\r")

_NUMERIC_CELL_RE = re.compile(r"^[+-]?(?:\d+(?:\.\d*)?|\.\d+)(?:[eE][+-]?\d+)?$")

_NET_LINK_COLORS = {
    "pc": "#2E7D5B",      # Green: PC <-> device
    "s7": "#2563EB",      # Blue: LOGO! <-> LOGO!/S7/HMI/CIM
    "modbus": "#D97706",  # Amber/Yellow: LOGO! <-> Modbus TCP
    "ro": "#64748B",      # Gray: read-only NI/NQ
}

def csv_safe_cell(value: Any) -> Any:
    """Prefix formula-like non-numeric CSV cells with a single quote."""
    if value is None:
        return ""
    if isinstance(value, bool):
        return str(value)
    if isinstance(value, (int, float)):
        return value
    text = str(value)
    if not text or text == "-":
        return text
    if text[0] in _DANGEROUS_CSV_PREFIXES and not _NUMERIC_CELL_RE.fullmatch(text):
        return "'" + text
    return text

def _classify_link_kind(label: str) -> str:
    low = (label or "").lower()
    if "modbus" in low:
        return "modbus"
    if "pc" in low or "pg" in low:
        return "pc"
    if any(tok in low for tok in ("ni", "nq", "readonly", "read-only", "read only")):
        return "ro"
    return "s7"

def _esc(val: Any) -> str:
    if val is None or isinstance(val, (dict, list, tuple)):
        return ""
    s = _CTRL_CHARS_RE.sub("", str(val))
    if "JSerObject(" in s:
        return ""
    return html.escape(s, quote=True)

def _short(text: str, max_len: int) -> str:
    s = text or ""
    return s if len(s) <= max_len else s[: max_len - 1] + "…"
