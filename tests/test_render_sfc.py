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
    assert "Inferred SFC / GRAFCET" in svg
    assert "SFC / GRAFCET Inferido" in svg
    root = ET.fromstring(svg)
    assert root.attrib["viewBox"]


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
