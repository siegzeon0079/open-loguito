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


def is_sensitive_field(field_name: str) -> bool:
    """Return True if ``field_name`` matches a mandatory redacted credential field."""
    return field_name.strip().lower() in _SENSITIVE_FIELDS_LOWER


def redact_secret(value: Any) -> str:
    """Return ``'<set>'`` if ``value`` is non-empty, otherwise ``'<none>'``."""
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
    return value


def redact_mapping(data: dict[str, Any]) -> dict[str, Any]:
    """Return a shallow copy of ``data`` with all sensitive credential fields redacted."""
    return {key: redact_field(key, value) for key, value in data.items()}
