"""Synthetic clean-room tests for open_zba.parser_lma."""

from __future__ import annotations

from open_zba.parser_lma import parse_lma_bytes


def test_parse_lma_udf_xml() -> None:
    xml = (
        b'<?xml version="1.0" encoding="UTF-8"?>'
        b'<LOGO hardware="LOGO!8.3" version="8.3">'
        b'<UDFBlock guidValue="g-1" identifier="MyTimer" comments="Demo UDF" '
        b'version="1.0" blockNumber="1" inCounter="1" outCounter="1" validity="true">'
        b'<Block opcode="AND" blockNumber="2" name="B002"/>'
        b'<Connector index="0" opcode="AND" blockNumber="2" direction="OUT" type="BOOL"/>'
        b'<InConnector negate="false" opcode="AND" blockNumber="2" index="0"/>'
        b"</UDFBlock>"
        b"</LOGO>"
    )
    dossier = parse_lma_bytes(xml, path="demo.lma")
    assert dossier.format_id == "lma"
    assert dossier.hardware == "LOGO!8.3"
    assert dossier.version.major == 8
    assert dossier.version.minor == 3
    assert len(dossier.udfs) == 1
    udf = dossier.udfs[0]
    assert udf.identifier == "MyTimer"
    assert len(udf.blocks) == 1
    assert udf.blocks[0].opcode == "AND"
    assert len(udf.connectors) == 1
    assert len(udf.in_connectors) == 1
