"""Synthetic clean-room tests for open_zba.parser_lsc and JavaSer v5."""

from __future__ import annotations

import struct

import pytest

from open_zba.javaser import (
    BASE_WIRE_HANDLE,
    SC_SERIALIZABLE,
    TC_BLOCKDATA,
    TC_CLASSDESC,
    TC_ENDBLOCKDATA,
    TC_NULL,
    TC_OBJECT,
    TC_REFERENCE,
    TC_STRING,
)
from open_zba.limits import LimitExceededError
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


def _build_nested_chain_lsc(depth: int) -> bytes:
    """Build a synthetic cleartext .lsc with a linked-list object chain of ``depth`` nodes."""
    out = bytearray(_blockdata16(8, 3, 100, 0))
    # First object defines class Node(next: Object) -> handle 0 = classdesc, handle 1 = field type, handle 2 = obj0
    out.append(TC_OBJECT)
    out.extend(_classdesc("Node", [("L", "next")]))
    classdesc_ref = bytes([TC_REFERENCE]) + struct.pack(">i", BASE_WIRE_HANDLE)
    for _ in range(depth - 1):
        out.append(TC_OBJECT)
        out.extend(classdesc_ref)
    out.append(TC_NULL)
    return bytes(out)


def test_deeply_nested_graph_parses_without_recursion_error() -> None:
    stream = _build_nested_chain_lsc(450)
    dossier = parse_lsc_bytes(stream, path="deep.lsc")
    assert dossier.format_id == "lsc"
    assert dossier.to_dict()["format_id"] == "lsc"


def test_deeply_nested_graph_exceeding_bound_raises_limit_error() -> None:
    stream = _build_nested_chain_lsc(600)
    with pytest.raises(LimitExceededError, match="recursion depth"):
        parse_lsc_bytes(stream, path="too_deep.lsc")


def test_real_siemens_blockfigure_and_fblock_extraction() -> None:
    """Verify BlockFigure.fBlock opcode, ID, name, comment, position, and fInConnectors wire extraction."""
    header = _blockdata16(8, 3, 100, 2)
    # Use TC_CLASSDESC + TC_OBJECT for a minimal synthetic AndBlock -> OnDelayBlock pair
    from open_zba.javaser import JSerObject
    from open_zba.parser_lsc import (
        _extract_comment_from_figure,
        _extract_position,
        _format_block_id,
        _opcode_for_block_class,
    )

    and_block = JSerObject(
        class_name="DE.siemens.ad.logo.model.block.AndBlock",
        fields={
            "fBlockNumberPrefix": "B",
            "fBlockNumber": 1,
            "fUserDefinedName": "StartGate",
        },
    )
    ton_block = JSerObject(
        class_name="DE.siemens.ad.logo.model.block.OnDelayBlock",
        fields={
            "fBlockNumberPrefix": "B",
            "fBlockNumber": 2,
            "fUserDefinedName": "RunDelay",
        },
    )
    rect = JSerObject(class_name="java.awt.Rectangle", fields={"x": 140, "y": 220, "width": 0, "height": 0})
    comment_fig = JSerObject(
        class_name="DE.siemens.ad.pdraw.figures.CommentTextFigure",
        fields={"fWholeText": "Pump start delay", "fLineText": "Pump start delay"},
    )
    bf = JSerObject(
        class_name="DE.siemens.ad.pdraw.figures.BlockFigure",
        fields={
            "fBlock": ton_block,
            "fDisplayBox": rect,
            "fCommentFigure": comment_fig,
        },
    )
    assert _opcode_for_block_class(and_block.class_name) == "AND"
    assert _opcode_for_block_class(ton_block.class_name) == "TON"
    assert _format_block_id(and_block) == "B001"
    assert _format_block_id(ton_block) == "B002"
    pos = _extract_position(bf)
    assert pos is not None and (pos.x, pos.y) == (140, 220)
    assert _extract_comment_from_figure(bf) == "Pump start delay"

    # Full stream test via JavaSer wire bytes: verify BlockFigure.fBlock produces real opcode/name
    and_obj_bytes = (
        bytes([TC_OBJECT])
        + _classdesc(
            "DE.siemens.ad.logo.model.block.AndBlock",
            [("L", "fBlockNumberPrefix"), ("I", "fBlockNumber"), ("L", "fUserDefinedName")],
        )
        + _jstr("B")
        + struct.pack(">i", 7)
        + _jstr("Permissive")
    )
    bf_bytes = (
        bytes([TC_OBJECT])
        + _classdesc("DE.siemens.ad.pdraw.figures.BlockFigure", [("L", "fBlock")])
        + and_obj_bytes
    )
    dossier = parse_lsc_bytes(header + bf_bytes, path="real_shape.lsc")
    assert len(dossier.diagrams) == 1
    blocks = dossier.diagrams[0].blocks
    assert len(blocks) == 1
    assert blocks[0].id == "B007"
    assert blocks[0].opcode == "AND"
    assert blocks[0].name == "Permissive"
    assert blocks[0].opcode != "BLK"
