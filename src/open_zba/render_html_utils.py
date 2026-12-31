"""HTML escaping helpers shared by dossier sections."""

from __future__ import annotations

import html
import re

_CTRL_CHARS_RE = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\ud800-\udfff\ufffe\uffff]")

def _esc(val: object) -> str:
    if val is None or not isinstance(val, (str, int, float, bool)):
        return ""
    text = _CTRL_CHARS_RE.sub("", str(val))
    if "JSerObject(" in text:
        return ""
    return html.escape(text, quote=True)
