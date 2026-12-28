"""Synthetic clean-room tests for open_zba.fbd_to_lad and IEC LAD rendering."""

from __future__ import annotations

import xml.etree.ElementTree as ET

from open_zba.fbd_to_lad import SOURCE_ONLY_OPCODES, translate_fbd_to_lad
from open_zba.model import BlockNode, ConnectionEdge, Diagram, PidParam, ProjectDossier, TimerParam
from open_zba.render_svg import render_dossier_views, render_lad_networks_svg


def test_single_fanout_and_or_nor_nand_inlining() -> None:
    # Q1 <- AND(I1, NOT I2)
    diag = Diagram(
        kind="fbd",
        name="GateLogic",
        blocks=[
            BlockNode(id="I1", opcode="I", name="Start"),
            BlockNode(id="I2", opcode="I", name="Stop"),
            BlockNode(id="B001", opcode="AND"),
            BlockNode(id="Q1", opcode="Q", name="Motor"),
        ],
        connections=[
            ConnectionEdge(source_block="I1", target_block="B001"),
            ConnectionEdge(source_block="I2", target_block="B001", negate=True),
            ConnectionEdge(source_block="B001", target_block="Q1"),
        ],
    )
    nets = translate_fbd_to_lad(diag)
    assert len(nets) == 1
    net = nets[0]
    assert net.target_id == "Q1" and net.target_kind == "coil"
    assert net.expr is not None and net.expr.kind == "series"
    assert [c.contact.negated for c in net.expr.children] == [False, True]

    # OR -> parallel
    diag_or = Diagram(
        kind="fbd",
        name="OrLogic",
        blocks=[
            BlockNode(id="I1", opcode="I"),
            BlockNode(id="I2", opcode="I"),
            BlockNode(id="B001", opcode="OR"),
            BlockNode(id="Q1", opcode="Q"),
        ],
        connections=[
            ConnectionEdge(source_block="I1", target_block="B001"),
            ConnectionEdge(source_block="I2", target_block="B001"),
            ConnectionEdge(source_block="B001", target_block="Q1"),
        ],
    )
    or_nets = translate_fbd_to_lad(diag_or)
    assert or_nets[0].expr is not None and or_nets[0].expr.kind == "parallel"

    # NOR -> De Morgan series of NC contacts
    diag_nor = Diagram(
        kind="fbd",
        name="NorLogic",
        blocks=[
            BlockNode(id="I1", opcode="I"),
            BlockNode(id="I2", opcode="I"),
            BlockNode(id="B001", opcode="NOR"),
            BlockNode(id="Q1", opcode="Q"),
        ],
        connections=[
            ConnectionEdge(source_block="I1", target_block="B001"),
            ConnectionEdge(source_block="I2", target_block="B001"),
            ConnectionEdge(source_block="B001", target_block="Q1"),
        ],
    )
    nor_nets = translate_fbd_to_lad(diag_nor)
    assert nor_nets[0].expr is not None and nor_nets[0].expr.kind == "series"
    assert all(c.contact.negated for c in nor_nets[0].expr.children)


def test_feedback_cycle_and_cut_connectors_still_translate() -> None:
    diag = Diagram(
        kind="fbd",
        name="CycleTest",
        blocks=[
            BlockNode(id="I1", opcode="I", name="Start"),
            BlockNode(id="CLK", opcode="CLOCK"),
            BlockNode(id="B001", opcode="RS"),
            BlockNode(id="T001", opcode="TON"),
            BlockNode(id="Q1", opcode="Q", name="Pump"),
        ],
        connections=[
            ConnectionEdge(source_block="I1", target_block="B001", target_pin="S"),
            ConnectionEdge(source_block="Q1", target_block="B001", target_pin="R", negate=True),
            ConnectionEdge(source_block="B001", target_block="T001"),
            ConnectionEdge(source_block="T001", target_block="Q1"),
            ConnectionEdge(source_block="CLK", target_block="Q1"),
        ],
        cut_connectors=[{"kind": "InputCutConnectFigure"}],
        timers=[TimerParam(block_id="T001", param_time="5s")],
    )
    nets = translate_fbd_to_lad(diag)
    assert len(nets) >= 2
    assert all(n.target_opcode not in SOURCE_ONLY_OPCODES for n in nets)
    svg = render_lad_networks_svg(diag)
    ET.fromstring(svg)
    assert "Network 1:" in svg
    assert "T=5s" in svg


def test_multi_fanout_gate_emits_intermediate_coil() -> None:
    diag = Diagram(
        kind="fbd",
        name="FanoutTest",
        blocks=[
            BlockNode(id="I1", opcode="I"),
            BlockNode(id="I2", opcode="I"),
            BlockNode(id="B001", opcode="AND"),
            BlockNode(id="Q1", opcode="Q"),
            BlockNode(id="Q2", opcode="Q"),
        ],
        connections=[
            ConnectionEdge(source_block="I1", target_block="B001"),
            ConnectionEdge(source_block="I2", target_block="B001"),
            ConnectionEdge(source_block="B001", target_block="Q1"),
            ConnectionEdge(source_block="B001", target_block="Q2"),
        ],
    )
    nets = translate_fbd_to_lad(diag)
    ids = [n.target_id for n in nets]
    assert "B001" in ids and "Q1" in ids and "Q2" in ids


def test_complex_fbd_enables_lad_toggle_with_iec_networks() -> None:
    diag = Diagram(
        kind="fbd",
        name="PidDemo",
        blocks=[
            BlockNode(id="I1", opcode="I", name="Enable"),
            BlockNode(id="B001", opcode="PI", name="Loop"),
            BlockNode(id="Q1", opcode="Q", name="Valve"),
        ],
        connections=[
            ConnectionEdge(source_block="I1", target_block="B001"),
            ConnectionEdge(source_block="B001", target_block="Q1"),
        ],
        pids=[PidParam(block_id="B001", setpoint=50)],
    )
    dossier = ProjectDossier(path="pid.lsc", format_id="lsc", diagrams=[diag])
    view = render_dossier_views(dossier)[0]
    assert view["alt_kind"] == "LAD"
    assert view["alt_svg"] is not None
    ET.fromstring(view["alt_svg"])
    assert "Network 1:" in view["alt_svg"]
    assert "SP=50" in view["alt_svg"]


def test_native_kop_lld_lowers_to_iec_lad_networks() -> None:
    """Native KOP (.lld) diagrams lower POWER_RAIL/CONTACT/NC_CONTACT/COIL into IEC LAD networks."""
    diag = Diagram(
        kind="kop",
        name="KopLatchDemo",
        blocks=[
            BlockNode(id="B000", opcode="POWER_RAIL", name="L+"),
            BlockNode(id="B001", opcode="CONTACT", name="I1"),
            BlockNode(id="B002", opcode="CONTACT", name="Q1"),
            BlockNode(id="B003", opcode="NC_CONTACT", name="I2"),
            BlockNode(id="Q1", opcode="COIL", name="Q1"),
            BlockNode(id="T1", opcode="TON", name="T1"),
        ],
        connections=[
            ConnectionEdge(source_block="B000", target_block="B001"),
            ConnectionEdge(source_block="B000", target_block="B002"),
            ConnectionEdge(source_block="B001", target_block="B003"),
            ConnectionEdge(source_block="B002", target_block="B003"),
            ConnectionEdge(source_block="B003", target_block="Q1"),
            ConnectionEdge(source_block="B003", target_block="T1"),
        ],
        timers=[TimerParam(block_id="T1", param_time="5.0s")],
    )
    nets = translate_fbd_to_lad(diag)
    assert len(nets) == 2
    assert all(n.target_opcode not in ("POWER_RAIL", "CONTACT", "NC_CONTACT") for n in nets)
    assert all(n.target_id != "?0" and n.target_name != "?0" for n in nets)
    assert all(n.target_opcode != "NEGATIVCONTA" for n in nets)
    coil_net = next(n for n in nets if n.target_id == "Q1")
    assert coil_net.target_kind == "coil"
    assert coil_net.expr is not None and coil_net.expr.kind == "series"
    dossier = ProjectDossier(path="kop_demo.lld", format_id="lld", diagrams=[diag])
    view = render_dossier_views(dossier)[0]
    assert view["kind"] == "LAD"
    assert view["alt_kind"] == "FBD"
    assert "Network 1:" in (view["svg"] or "")
    assert "Ladder rungs could not be reconstructed" not in (view["svg"] or "")
    assert "JSerObject(" not in (view["svg"] or "")
    ET.fromstring(view["svg"] or "")


def test_source_only_keys_and_analog_contact_never_coils() -> None:
    from open_zba.fbd_to_lad import translate_fbd_to_lad
    from open_zba.model import BlockNode, ConnectionEdge, Diagram

    diag = Diagram(
        kind="fbd",
        name="KeysAndAnalog",
        blocks=[
            BlockNode(id="C1", opcode="TD_KEY", name="F1"),
            BlockNode(id="C2", opcode="KEY", name="Esc"),
            BlockNode(id="A1", opcode="ANALOG_CONTACT", name="AI1"),
            BlockNode(id="G1", opcode="AND_EDGE", name="B001"),
            BlockNode(id="Q1", opcode="AM", name="AM1"),
        ],
        connections=[
            ConnectionEdge(source_block="C1", target_block="G1"),
            ConnectionEdge(source_block="C2", target_block="G1"),
            ConnectionEdge(source_block="A1", target_block="G1"),
            ConnectionEdge(source_block="G1", target_block="Q1"),
        ],
    )
    nets = translate_fbd_to_lad(diag)
    target_ops = {n.target_opcode for n in nets}
    assert "TD_KEY" not in target_ops
    assert "KEY" not in target_ops
    assert "ANALOG_CONTACT" not in target_ops
    assert "AM" in target_ops


def test_edge_blocks_lower_to_r_trig_and_f_trig_with_real_pins() -> None:
    """AND_EDGE -> R_TRIG, NAND_EDGE -> F_TRIG, and FB primary_pin uses real IEC names."""
    from open_zba.fbd_to_lad import format_params_badge
    from open_zba.render_svg import render_lad_networks_svg

    diag = Diagram(
        kind="fbd",
        name="EdgeAndPins",
        blocks=[
            BlockNode(id="I1", opcode="I", name="Start"),
            BlockNode(id="I2", opcode="I", name="Enable"),
            BlockNode(id="B001", opcode="AND_EDGE"),
            BlockNode(id="B002", opcode="NAND_EDGE"),
            BlockNode(id="B003", opcode="TON"),
            BlockNode(id="B004", opcode="MSG", params={"msg": 1, "prio": 2, "ack": True}),
            BlockNode(id="M1", opcode="M"),  # 0-wire M coil -> suppressed
            BlockNode(id="Q1", opcode="Q"),
        ],
        connections=[
            ConnectionEdge(source_block="I1", target_block="B001"),
            ConnectionEdge(source_block="I2", target_block="B001"),
            ConnectionEdge(source_block="I1", target_block="B002"),
            ConnectionEdge(source_block="B001", target_block="B003"),
            ConnectionEdge(source_block="B003", target_block="Q1"),
            ConnectionEdge(source_block="B002", target_block="B004"),
        ],
    )
    nets = translate_fbd_to_lad(diag)
    by_id = {n.target_id: n for n in nets}
    assert by_id["B001"].target_kind == "fb"
    assert by_id["B001"].target_opcode == "R_TRIG"
    assert by_id["B001"].primary_pin == "CLK"
    assert by_id["B002"].target_opcode == "F_TRIG"
    assert by_id["B002"].primary_pin == "CLK"
    assert by_id["B003"].primary_pin == "IN"
    assert by_id["B004"].primary_pin == "EN"
    assert "M1" not in by_id
    assert format_params_badge(diag.blocks[5]) == "MSG#1 P2 ACK"

    svg = render_lad_networks_svg(diag)
    assert ">CLK<" in svg
    assert ">IN<" in svg
    assert ">I1 · Start<" in svg


def test_analog_inline_lad_and_key_opcodes() -> None:
    """Analog operands/targets render inline pills and KEY/TD_KEY/CKEY keep addresses."""
    from open_zba.render_svg import _IO_ADDR_OPCODES, render_lad_networks_svg

    assert {"KEY", "TD_KEY", "CKEY"} <= _IO_ADDR_OPCODES
    diag = Diagram(
        kind="fbd",
        name="AnalogInline",
        blocks=[
            BlockNode(id="AI1", opcode="AI", name="Temp"),
            BlockNode(id="AQ1", opcode="AQ", name="Valve"),
        ],
        connections=[ConnectionEdge(source_block="AI1", target_block="AQ1")],
    )
    translate_fbd_to_lad(diag)
    svg = render_lad_networks_svg(diag)
    assert "AI1 · Temp" in svg
    assert "AQ1" in svg
    assert "<rect" in svg


def test_ctud_reset_pin_preserved_and_unconnected_coil_suppressed() -> None:
    diag = Diagram(
        blocks=[
            BlockNode(id="I1", opcode="I"),
            BlockNode(id="B001", opcode="CTUD"),
            BlockNode(id="M1", opcode="M"),
        ],
        connections=[
            ConnectionEdge(source_block="I1", target_block="B001", target_pin="R"),
            ConnectionEdge(source_block="I1", target_block="B001", target_pin="CU"),
        ],
    )
    networks = translate_fbd_to_lad(diag)
    ctud = next(network for network in networks if network.target_id == "B001")
    assert ctud.primary_pin == "R"
    assert all(network.target_id != "M1" for network in networks)
