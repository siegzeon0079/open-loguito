"""Synthetic clean-room tests for v0.5.7 (OA004 header, LAD honesty, fit-to-width)."""

from __future__ import annotations

import struct
import xml.etree.ElementTree as ET

from open_zba.cli import inspect_bytes
from open_zba.detector import detect_bytes
from open_zba.model import BlockNode, ConnectionEdge, Diagram, ProjectDossier
from open_zba.render_html import render_html_dossier
from open_zba.render_svg import (
    derive_lad_rungs,
    render_dossier_views,
    render_fbd_svg,
    render_kop_svg,
)


def test_protected_header_unpacks_zoom_and_figures() -> None:
    body = b"\x77\x71" + struct.pack(">4i", 8, 4, 150, 27) + b"\x00" * 160
    data = b"\xac\xed\x00\x05" + body
    res = detect_bytes(data, path="p.lld")
    assert res.metadata_only and res.version == (8, 4)
    assert res.metadata["zoom_percent"] == 150
    assert res.metadata["figure_count"] == 27
    assert res.diagnostics[0].code == "OA004"
    assert "8.2 or earlier" in res.diagnostics[0].message
    dossier = inspect_bytes(data, path="p.lld")
    assert dossier.version.zoom_percent == 150
    assert dossier.version.figure_count == 27


def test_short_protected_header_falls_back_to_major_minor() -> None:
    data = b"\x77\x71" + struct.pack(">2i", 9, 0) + b"\x00" * 4
    res = detect_bytes(data, path="p.lsc")
    assert res.version == (9, 0)
    assert "zoom_percent" not in res.metadata


def test_midfile_magic_is_not_oa004() -> None:
    data = b"\x77\x10" + struct.pack(">4i", 8, 2, 100, 1) + b"LogoDrawing" + b"uploadPswq\x00\x00"
    assert b"\x77\x71" in data
    res = detect_bytes(data, path="clear.lsc")
    assert res.metadata_only is False
    assert res.diagnostics == []


def _diagram() -> Diagram:
    return Diagram(
        kind="fbd",
        name="Sample",
        blocks=[
            BlockNode(id="I1", opcode="I", name="StartBtn"),
            BlockNode(id="I2", opcode="I", name="StopBtn"),
            BlockNode(id="B001", opcode="AND"),
            BlockNode(id="Q1", opcode="Q", name="Motor"),
        ],
        connections=[
            ConnectionEdge(source_block="I1", target_block="B001"),
            ConnectionEdge(source_block="I2", target_block="B001", negate=True),
            ConnectionEdge(source_block="B001", target_block="Q1"),
        ],
    )


def test_derived_lad_never_draws_input_as_coil() -> None:
    diag = _diagram()
    rungs = derive_lad_rungs(diag)
    assert rungs is not None and len(rungs) == 1
    assert rungs[0][0].id == "Q1"
    svg = render_kop_svg(diag)
    ET.fromstring(svg)
    assert "StartBtn" in svg and "Motor" in svg
    assert svg.count("<path") == 2  # exactly one coil (two arcs)


def test_complex_diagram_translates_via_iec_lad() -> None:
    diag = _diagram()
    diag.blocks.append(BlockNode(id="B002", opcode="PI"))
    diag.connections[2] = ConnectionEdge(source_block="B002", target_block="Q1")
    diag.connections.append(ConnectionEdge(source_block="B001", target_block="B002"))
    # Strict single-rung derive_lad_rungs still rejects PI
    assert derive_lad_rungs(diag) is None
    # Full IEC 61131-3 LAD translator lowers it cleanly into numbered networks
    dossier = ProjectDossier(path="x.lsc", format_id="lsc", diagrams=[diag])
    view = render_dossier_views(dossier)[0]
    assert view["alt_kind"] == "LAD" and view["alt_svg"] is not None
    ET.fromstring(view["alt_svg"])
    assert "Network 1:" in view["alt_svg"]
    doc = render_html_dossier(dossier)
    assert 'data-toggle-view="alt"' in doc


def test_cut_connectors_disable_lad() -> None:
    diag = _diagram()
    diag.cut_connectors.append({"kind": "InputCutConnectFigure"})
    assert derive_lad_rungs(diag) is None


def test_wide_fbd_fits_pane_and_has_fit_toggle() -> None:
    blocks = [BlockNode(id=f"B{i:03d}", opcode="AND") for i in range(60)]
    svg = render_fbd_svg(Diagram(kind="fbd", name="Wide", blocks=blocks))
    assert "wide-svg" not in svg
    doc = render_html_dossier(ProjectDossier(path="w.lsc", format_id="lsc", diagrams=[
        Diagram(kind="fbd", name="Wide", blocks=blocks)]))
    assert 'data-zoom="fit"' in doc and 'data-zoom="100"' in doc
    assert "data-orig-viewbox" in doc
