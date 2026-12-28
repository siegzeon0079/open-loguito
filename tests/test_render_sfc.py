"""Tests for conditional inferred SFC/GRAFCET views."""

import xml.etree.ElementTree as ET

from open_zba.model import BlockNode, ConnectionEdge, Diagram, ProjectDossier
from open_zba.render_html import render_html_dossier
from open_zba.render_sfc import extract_sfc_model, render_diagram_sfc_svg


def test_combinational_diagram_is_not_qualified():
    diagram = Diagram(
        blocks=[
            BlockNode(id="I1", opcode="I"),
            BlockNode(id="B1", opcode="AND"),
            BlockNode(id="Q1", opcode="Q"),
        ],
        connections=[
            ConnectionEdge(source_block="I1", target_block="B1"),
            ConnectionEdge(source_block="B1", target_block="Q1"),
        ],
    )
    assert extract_sfc_model(diagram) is None
    assert render_diagram_sfc_svg(diagram) is None


def test_rs_sequence_qualifies_and_renders():
    diagram = Diagram(
        blocks=[
            BlockNode(id="I1", opcode="I", name="Start"),
            BlockNode(id="B1", opcode="RS", name="Stage A"),
            BlockNode(id="B2", opcode="RS", name="Stage B"),
            BlockNode(id="Q1", opcode="Q"),
            BlockNode(id="M29", opcode="M"),
        ],
        connections=[
            ConnectionEdge(source_block="I1", target_block="B1"),
            ConnectionEdge(source_block="B1", target_block="B2"),
            ConnectionEdge(source_block="B2", target_block="Q1"),
            ConnectionEdge(source_block="B2", target_block="M29"),
        ],
    )
    model = extract_sfc_model(diagram)
    assert model is not None
    assert len(model.steps) >= 3
    svg = render_diagram_sfc_svg(diagram)
    assert svg is not None
    assert ">SFC (Inferred)</text>" in svg
    assert ">SFC (Inferido)</text>" not in svg
    assert ">S0 · Initial step</text>" in svg
    assert ">S0 · Paso inicial</text>" not in svg
    assert 'data-en="SFC (Inferred)"' in svg
    assert 'data-es="SFC (Inferido)"' in svg
    root = ET.fromstring(svg)
    assert root.attrib["viewBox"]

    svg_es = render_diagram_sfc_svg(diagram, lang="es")
    assert svg_es is not None
    assert ">SFC (Inferido)</text>" in svg_es
    assert ">SFC (Inferred)</text>" not in svg_es
    assert ">S0 · Paso inicial</text>" in svg_es
    assert ">S0 · Initial step</text>" not in svg_es
    assert ">bucle / completo</text>" in svg_es
    assert ">loop / complete</text>" not in svg_es
    ET.fromstring(svg_es)


def test_timer_chain_qualifies():
    diagram = Diagram(
        blocks=[
            BlockNode(id="I1", opcode="I"),
            BlockNode(id="T1", opcode="TON", name="Delay 1"),
            BlockNode(id="T2", opcode="TON", name="Delay 2"),
            BlockNode(id="Q1", opcode="Q"),
        ],
        connections=[
            ConnectionEdge(source_block="I1", target_block="T1"),
            ConnectionEdge(source_block="T1", target_block="T2"),
            ConnectionEdge(source_block="T2", target_block="Q1"),
        ],
    )
    assert extract_sfc_model(diagram) is not None


def test_html_only_adds_sfc_toggle_for_qualified_diagrams():
    qualified = Diagram(
        blocks=[
            BlockNode(id="I1", opcode="I"),
            BlockNode(id="B1", opcode="RS"),
            BlockNode(id="B2", opcode="RS"),
        ],
        connections=[
            ConnectionEdge(source_block="I1", target_block="B1"),
            ConnectionEdge(source_block="B1", target_block="B2"),
        ],
    )
    doc = render_html_dossier(ProjectDossier(path="synthetic", format_id="lsc", diagrams=[qualified]))
    assert 'data-toggle-view="sfc"' in doc

    combinational = Diagram(
        blocks=[BlockNode(id="I1", opcode="I"), BlockNode(id="B1", opcode="AND"), BlockNode(id="Q1", opcode="Q")],
        connections=[
            ConnectionEdge(source_block="I1", target_block="B1"),
            ConnectionEdge(source_block="B1", target_block="Q1"),
        ],
    )
    doc = render_html_dossier(ProjectDossier(path="synthetic", format_id="lsc", diagrams=[combinational]))
    assert 'data-toggle-view="sfc"' not in doc


def test_unconnected_timers_do_not_qualify():
    diagram = Diagram(
        blocks=[
            BlockNode(id="I1", opcode="I"),
            BlockNode(id="T1", opcode="TON"),
            BlockNode(id="Q1", opcode="Q"),
            BlockNode(id="I2", opcode="I"),
            BlockNode(id="T2", opcode="TON"),
            BlockNode(id="Q2", opcode="Q"),
        ],
        connections=[
            ConnectionEdge(source_block="I1", target_block="T1"),
            ConnectionEdge(source_block="T1", target_block="Q1"),
            ConnectionEdge(source_block="I2", target_block="T2"),
            ConnectionEdge(source_block="T2", target_block="Q2"),
        ],
    )
    assert extract_sfc_model(diagram) is None


def test_three_timer_chain_keeps_all_stages():
    diagram = Diagram(
        blocks=[
            BlockNode(id="I1", opcode="I"),
            BlockNode(id="T1", opcode="TON"),
            BlockNode(id="T2", opcode="TON"),
            BlockNode(id="T3", opcode="TON"),
            BlockNode(id="Q1", opcode="Q"),
        ],
        connections=[
            ConnectionEdge(source_block="I1", target_block="T1"),
            ConnectionEdge(source_block="T1", target_block="T2"),
            ConnectionEdge(source_block="T2", target_block="T3"),
            ConnectionEdge(source_block="T3", target_block="Q1"),
        ],
    )
    model = extract_sfc_model(diagram)
    assert model is not None
    # S0 + T1 + T2 + T3
    assert len(model.steps) == 4


def test_unrelated_m_flags_sharing_input_do_not_qualify():
    diagram = Diagram(
        blocks=[
            BlockNode(id="I1", opcode="I"),
            BlockNode(id="M1", opcode="M"),
            BlockNode(id="M2", opcode="M"),
        ],
        connections=[
            ConnectionEdge(source_block="I1", target_block="M1"),
            ConnectionEdge(source_block="I1", target_block="M2"),
        ],
    )
    assert extract_sfc_model(diagram) is None


def test_sfc_isa101_theme_targets_and_loop_geometry():
    diagram = Diagram(
        blocks=[
            BlockNode(id="I1", opcode="I", name="Start"),
            BlockNode(id="B001", opcode="RS", name="Stage 1"),
            BlockNode(id="B002", opcode="RS", name="Stage 2"),
            BlockNode(id="Q1", opcode="Q"),
        ],
        connections=[
            ConnectionEdge(source_block="I1", target_block="B001"),
            ConnectionEdge(source_block="B001", target_block="B002"),
            ConnectionEdge(source_block="B002", target_block="Q1"),
        ],
    )
    model = extract_sfc_model(diagram)
    assert model is not None
    # Action uses real target ID Q1, never bare "S Q"
    all_actions = [a for s in model.steps for a in s.actions]
    assert any("Q1" in a for a in all_actions)
    assert all(a != "S Q" for a in all_actions)

    svg = render_diagram_sfc_svg(diagram)
    assert svg is not None
    # Native ISA-101 CSS custom properties (no stark --svg-canvas fallback)
    assert "var(--svg-bg" in svg
    assert "var(--svg-box" in svg
    assert "var(--svg-wire" in svg
    assert "var(--svg-var-lbl" in svg
    assert "--svg-canvas" not in svg
    # Dynamic step box width clears S0 · Initial step / S0 · Paso inicial with >= 14px padding
    root = ET.fromstring(svg)
    ns = {"s": "http://www.w3.org/2000/svg"}
    rects = root.findall("s:rect", ns)
    # rects[0] = background, rects[1] = S0 outer border, rects[2] = S0 inner double border
    s0_outer_w = int(rects[1].attrib["width"])
    s0_inner_w = int(rects[2].attrib["width"])
    s0_text_len = max(len("S0 · Initial step"), len("S0 · Paso inicial"))
    assert s0_outer_w >= max(168, s0_text_len * 9 + 36)
    # Approximate 13px bold monospace char width ~8px -> >= 14px padding on each side inside inner border
    assert (s0_inner_w - s0_text_len * 8) / 2 >= 14
    # Step -> Action horizontal connector stub (30px wide)
    s0_right = int(rects[1].attrib["x"]) + s0_outer_w
    assert f'x1="{s0_right}"' in svg and f'x2="{s0_right + 30}"' in svg
    # Loop return line stays cleanly above S0 (top=114, s0_top=87, loop_y=69)
    assert "V 69 H 330 V 87" in svg
    assert ">loop / complete</text>" in svg


def test_sfc_long_step_label_expands_step_box_and_viewbox():
    long_name = "Very Long Compressor Sequence Stage Alpha"
    diagram = Diagram(
        blocks=[
            BlockNode(id="I1", opcode="I", name="Start"),
            BlockNode(id="B001", opcode="RS", name=long_name),
            BlockNode(id="B002", opcode="RS", name="Done"),
            BlockNode(id="Q1", opcode="Q"),
        ],
        connections=[
            ConnectionEdge(source_block="I1", target_block="B001"),
            ConnectionEdge(source_block="B001", target_block="B002"),
            ConnectionEdge(source_block="B002", target_block="Q1"),
        ],
    )
    svg = render_diagram_sfc_svg(diagram)
    assert svg is not None
    root = ET.fromstring(svg)
    ns = {"s": "http://www.w3.org/2000/svg"}
    vb_parts = [int(v) for v in root.attrib["viewBox"].split()]
    vb_w = vb_parts[2]
    rects = root.findall("s:rect", ns)
    step_w = int(rects[1].attrib["width"])
    expected_chars = len(f"S1 · {long_name}")
    assert step_w >= expected_chars * 9 + 36
    # Verify every rect stays strictly within viewBox width
    for r in rects[1:]:
        rx = int(r.attrib["x"])
        rw = int(r.attrib["width"])
        assert rx >= 0
        assert rx + rw <= vb_w
