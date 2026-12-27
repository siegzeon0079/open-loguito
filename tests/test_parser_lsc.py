"""Synthetic clean-room tests for open_zba.parser_lsc and JavaSer v5."""

from __future__ import annotations

import struct

from open_zba.javaser import (
    SC_SERIALIZABLE,
    TC_BLOCKDATA,
    TC_CLASSDESC,
    TC_ENDBLOCKDATA,
    TC_NULL,
    TC_OBJECT,
    TC_STRING,
)
from open_zba.parser_lsc import parse_lsc_bytes


def _u(s: str) -> bytes:
    raw = s.encode("utf-8")
    return struct.pack(">H", len(raw)) + raw


def _jstr(s: str) -> bytes:
    return bytes([TC_STRING]) + _u(s)


def _classdesc(name: str, fields: list[tuple[str, str]], flags: int = SC_SERIALIZABLE) -> bytes:
    out = bytearray()
    out.append(TC_CLASSDESC)
    out.extend(_u(name))
    out.extend(struct.pack(">qB", 1, flags))
    out.extend(struct.pack(">H", len(fields)))
    for tc, fname in fields:
        out.extend(tc.encode("ascii"))
        out.extend(_u(fname))
        if tc == "L":
            out.extend(_jstr("Ljava/lang/Object;"))
    out.append(TC_ENDBLOCKDATA)
    out.append(TC_NULL)  # no superclass
    return bytes(out)


def _blockdata16(major: int, minor: int, zoom: int, fig_count: int) -> bytes:
    return bytes([TC_BLOCKDATA, 16]) + struct.pack(">4i", major, minor, zoom, fig_count)


def test_parse_encrypted_v84_returns_metadata_only_oa004() -> None:
    data = b"\x77\x71" + struct.pack(">2i", 8, 4) + b"\x00" * 160
    dossier = parse_lsc_bytes(data, path="protected.lsc")
    assert dossier.format_id == "lsc"
    assert dossier.metadata_only is True
    assert dossier.version.major == 8
    assert dossier.version.minor == 4
    assert len(dossier.diagnostics) == 1
    assert dossier.diagnostics[0].code == "OA004"


def test_parse_synthetic_cleartext_lsc_with_redaction() -> None:
    header = _blockdata16(8, 3, 100, 1)
    # EmailSetting object with non-empty password -> must redact to "<set>"
    email_obj = (
        bytes([TC_OBJECT])
        + _classdesc("EmailSetting", [("L", "password")])
        + _jstr("TopSecretPass")
    )
    # DrawingProperties with empty password -> must redact to "<none>"
    props_obj = (
        bytes([TC_OBJECT])
        + _classdesc("DrawingProperties", [("L", "fPassword"), ("L", "author")])
        + _jstr("")
        + _jstr("engineer")
    )
    # LogoDrawing root
    root_obj = (
        bytes([TC_OBJECT])
        + _classdesc("LogoDrawing", [("L", "fHardware")])
        + _jstr("LOGO!8.3")
    )
    stream = header + email_obj + props_obj + root_obj
    dossier = parse_lsc_bytes(stream, path="demo.lsc")

    assert dossier.format_id == "lsc"
    assert dossier.metadata_only is False
    assert dossier.version.major == 8
    assert dossier.version.minor == 3
    assert dossier.version.zoom_percent == 100
    assert dossier.version.figure_count == 1
    assert dossier.hardware == "LOGO!8.3"

    out = dossier.to_dict()
    assert out["settings"]["EmailSetting.password"] == "<set>"
    assert out["settings"]["DrawingProperties.fPassword"] == "<none>"
    assert "TopSecretPass" not in str(out)
