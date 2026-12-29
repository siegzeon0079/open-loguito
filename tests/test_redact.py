"""Synthetic clean-room tests for open_zba.redact."""

from __future__ import annotations

from open_zba.redact import (
    REDACTED_NONE,
    REDACTED_SET,
    SENSITIVE_FIELDS,
    is_sensitive_field,
    redact_mapping,
    redact_secret,
)


def test_redact_secret_values() -> None:
    assert redact_secret("secret123") == REDACTED_SET
    assert redact_secret(b"\x01\x02") == REDACTED_SET
    assert redact_secret("") == REDACTED_NONE
    assert redact_secret("   ") == REDACTED_NONE
    assert redact_secret(b"") == REDACTED_NONE
    assert redact_secret(None) == REDACTED_NONE


def test_sensitive_fields_match_case_insensitively() -> None:
    expected = {
        "EmailSetting.password",
        "DrawingProperties.fPassword",
        "WiringDiagram.fPassword",
        "Modular0.uploadPsw",
    }
    assert expected == SENSITIVE_FIELDS
    for name in expected:
        assert is_sensitive_field(name)
        assert is_sensitive_field(name.lower())
        assert is_sensitive_field(name.upper())
    assert not is_sensitive_field("DrawingProperties.author")


def test_redact_mapping_preserves_non_sensitive() -> None:
    raw = {
        "EmailSetting.password": "hunter2",
        "DrawingProperties.fPassword": "",
        "WiringDiagram.fPassword": "abc",
        "Modular0.uploadPsw": None,
        "DrawingProperties.author": "engineer",
    }
    out = redact_mapping(raw)
    assert out["EmailSetting.password"] == REDACTED_SET
    assert out["DrawingProperties.fPassword"] == REDACTED_NONE
    assert out["WiringDiagram.fPassword"] == REDACTED_SET
    assert out["Modular0.uploadPsw"] == REDACTED_NONE
    assert out["DrawingProperties.author"] == "engineer"


def test_sensitive_token_matching_and_recursive_redaction() -> None:
    sensitive = {
        "password": "p1",
        "fPassword": "p2",
        "uploadPsw": "p3",
        "token": "t1",
        "secret": "s1",
        "accessKey": "a1",
        "nested": {
            "PassWord": "p4",
            "items": [{"apiToken": "t2"}, {"safe": "visible"}],
        },
    }
    for key in sensitive:
        if key != "nested":
            assert is_sensitive_field(key)
    raw = {
        **sensitive,
        "author": "engineer",
        "nested": {
            "PassWord": "p4",
            "items": [{"apiToken": "t2"}, {"safe": "visible"}],
        },
    }
    out = redact_mapping(raw)
    for key in ("password", "fPassword", "uploadPsw", "token", "secret", "accessKey"):
        assert out[key] == REDACTED_SET
    assert out["author"] == "engineer"
    assert out["nested"]["PassWord"] == REDACTED_SET
    assert out["nested"]["items"][0]["apiToken"] == REDACTED_SET
    assert out["nested"]["items"][1]["safe"] == "visible"
    assert "p1" not in str(out) and "t2" not in str(out) and "a1" not in str(out)
