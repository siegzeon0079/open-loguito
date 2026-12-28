"""Synthetic English-only ASCII unit tests for IEC 61131-3 IL renderer & HTML wiring."""

from __future__ import annotations

from open_zba.model import BlockNode, ConnectionEdge, Diagram, ProjectDossier, TimerParam
from open_zba.render_html import render_html_dossier
from open_zba.render_il import export_project_il, render_diagram_il


def test_render_diagram_il_fbd_negated_and_timer() -> None:
    """FBD diagram with AND, negated input, TON timer, and Q coil renders valid IL."""
    diag = Diagram(
        kind="fbd",
        name="PumpControl",
        blocks=[
            BlockNode(id="I1", opcode="I", name="Start"),
            BlockNode(id="I2", opcode="I", name="Stop"),
            BlockNode(id="B001", opcode="AND"),
            BlockNode(id="T001", opcode="TON", comment="Delay"),
            BlockNode(id="Q1", opcode="Q", name="Pump"),
        ],
        connections=[
            ConnectionEdge(source_block="I1", target_block="B001"),
            ConnectionEdge(source_block="I2", target_block="B001", negate=True),
            ConnectionEdge(source_block="B001", target_block="T001"),
            ConnectionEdge(source_block="T001", target_block="Q1"),
        ],
        timers=[TimerParam(block_id="T001", param_time="5s")],
    )
    il = render_diagram_il(diag)
    assert il.startswith("(* open-loguito IEC 61131-3 Instruction List (IL) *)")
    assert "PROGRAM PumpControl" in il
    assert "END_PROGRAM" in il
    assert "LD    I1" in il
    assert "ANDN  I2" in il
    assert "ST    B001" in il
    assert "CAL   T001" in il
    assert "ST    Q1" in il
    assert "JSerObject(" not in il
    assert "DE.siemens.ad." not in il


def test_render_diagram_il_kop_and_udf() -> None:
    """Native KOP (.lld) with NC_CONTACT and .lma UDF use LDN and FUNCTION_BLOCK."""
    kop = Diagram(
        kind="kop",
        name="KopStarter",
        blocks=[
            BlockNode(id="L1", opcode="POWER_RAIL"),
            BlockNode(id="C1", opcode="CONTACT", name="I1"),
            BlockNode(id="C2", opcode="NC_CONTACT", name="I2"),
            BlockNode(id="Q1", opcode="COIL", name="Motor"),
        ],
        connections=[
            ConnectionEdge(source_block="L1", target_block="C1"),
            ConnectionEdge(source_block="C1", target_block="C2"),
            ConnectionEdge(source_block="C2", target_block="Q1"),
        ],
    )
    kop_il = render_diagram_il(kop)
    assert "PROGRAM KopStarter" in kop_il
    assert "LDN   C2" in kop_il
    assert "ST    Q1" in kop_il

    udf = Diagram(
        kind="udf",
        name="ValveBlock",
        blocks=[
            BlockNode(id="IN1", opcode="UDF_IN", name="Cmd"),
            BlockNode(id="B001", opcode="RS"),
            BlockNode(id="OUT1", opcode="UDF_OUT", name="Valve"),
        ],
        connections=[
            ConnectionEdge(source_block="IN1", target_block="B001"),
            ConnectionEdge(source_block="B001", target_block="OUT1"),
        ],
    )
    udf_il = render_diagram_il(udf)
    assert "FUNCTION_BLOCK ValveBlock" in udf_il
    assert "END_FUNCTION_BLOCK" in udf_il
    assert "S     B001" in udf_il


def test_html_il_toggle_copy_and_export() -> None:
    """HTML dossier exposes IL view toggle, Copy IL button, and downloadable .il export."""
    diag = Diagram(
        kind="fbd",
        name="DemoIL",
        blocks=[
            BlockNode(id="I1", opcode="I"),
            BlockNode(id="Q1", opcode="Q"),
        ],
        connections=[ConnectionEdge(source_block="I1", target_block="Q1")],
    )
    dossier = ProjectDossier(path="demo_il.lsc", format_id="lsc", diagrams=[diag])
    il_all = export_project_il(dossier)
    assert "PROGRAM DemoIL" in il_all

    html_doc = render_html_dossier(dossier)
    assert 'data-toggle-view="il"' in html_doc
    assert "svg-view-il" in html_doc
    assert "Copy IL" in html_doc
    assert 'download="program.il"' in html_doc
    assert "SFC (Inferred)" in html_doc
    assert "JSerObject(" not in html_doc
