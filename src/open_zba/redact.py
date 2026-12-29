"""Mandatory credential redaction helpers for Siemens LOGO!Soft Comfort projects."""

from __future__ import annotations

from typing import Any

REDACTED_SET = "<set>"
REDACTED_NONE = "<none>"

SENSITIVE_FIELDS: frozenset[str] = frozenset(
    {
        "EmailSetting.password",
        "DrawingProperties.fPassword",
        "WiringDiagram.fPassword",
        "Modular0.uploadPsw",
    }
)

_SENSITIVE_FIELDS_LOWER: frozenset[str] = frozenset(f.lower() for f in SENSITIVE_FIELDS)
_SENSITIVE_TOKENS: tuple[str, ...] = (
    "password",
    "psw",
    "passwd",
    "secret",
    "token",
    "accesskey",
)


def is_sensitive_field(field_name: str) -> bool:
    """Return True if ``field_name`` matches a redacted credential field or secret token."""
    name = str(field_name).strip().lower()
    if name in _SENSITIVE_FIELDS_LOWER:
        return True
    return any(token in name for token in _SENSITIVE_TOKENS)


def redact_secret(value: Any) -> str:
    """Return ``'<set>'`` if ``value`` is non-empty, otherwise ``'<none>'``."""
    if isinstance(value, str) and value in (REDACTED_SET, REDACTED_NONE):
        return value
    if value is None:
        return REDACTED_NONE
    if isinstance(value, (bytes, bytearray)):
        return REDACTED_SET if len(value) > 0 else REDACTED_NONE
    if isinstance(value, str):
        return REDACTED_SET if len(value.strip()) > 0 else REDACTED_NONE
    return REDACTED_SET if bool(value) else REDACTED_NONE


def redact_field(field_name: str, value: Any) -> Any:
    """Redact ``value`` when ``field_name`` is sensitive; otherwise return it unchanged."""
    if is_sensitive_field(field_name):
        return redact_secret(value)
    return _redact_nested(value)


def _redact_nested(value: Any) -> Any:
    if isinstance(value, dict):
        out: dict[Any, Any] = {}
        for key, item in value.items():
            if is_sensitive_field(str(key)):
                out[key] = redact_secret(item)
            else:
                out[key] = _redact_nested(item)
        return out
    if isinstance(value, list):
        return [_redact_nested(item) for item in value]
    if isinstance(value, tuple):
        return tuple(_redact_nested(item) for item in value)
    return value


def redact_mapping(data: dict[str, Any]) -> dict[str, Any]:
    """Return a recursive copy of ``data`` with sensitive credential fields redacted."""
    out: dict[str, Any] = {}
    for key, value in data.items():
        if is_sensitive_field(str(key)):
            out[key] = redact_secret(value)
        else:
            out[key] = _redact_nested(value)
    return out
