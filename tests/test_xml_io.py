"""Synthetic clean-room tests for safe XML parsing."""

from __future__ import annotations

import pytest

from open_zba.xml_io import parse_xml_bytes_safe


def test_parse_xml_bytes_safe_parses_plain_xml() -> None:
    root = parse_xml_bytes_safe(b'<?xml version="1.0"?><LOGO version="8.3"/>')
    assert root.tag == "LOGO"
    assert root.attrib["version"] == "8.3"


@pytest.mark.parametrize(
    "payload",
    [
        b'<!DOCTYPE logo [<!ENTITY xxe "boom">]><LOGO/>',
        b'<!ENTITY xxe "boom">',
    ],
)
def test_parse_xml_bytes_safe_rejects_utf8_dtd_and_entity(payload: bytes) -> None:
    with pytest.raises(ValueError, match="DTD or ENTITY"):
        parse_xml_bytes_safe(payload)


@pytest.mark.parametrize("encoding", ["utf-16-le", "utf-16-be"])
def test_parse_xml_bytes_safe_rejects_utf16_dtd_and_entity(encoding: str) -> None:
    text = '<?xml version="1.0"?><!DOCTYPE logo [<!ENTITY xxe "boom">]><LOGO/>'
    boms = {"utf-16-le": b"\xff\xfe", "utf-16-be": b"\xfe\xff"}
    payload = boms[encoding] + text.encode(encoding)
    with pytest.raises(ValueError, match="DTD or ENTITY"):
        parse_xml_bytes_safe(payload)

    # Also cover BOM-less UTF-16 payloads.
    payload_no_bom = text.encode(encoding)
    with pytest.raises(ValueError, match="DTD or ENTITY"):
        parse_xml_bytes_safe(payload_no_bom)
