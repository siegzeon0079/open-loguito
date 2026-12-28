"""Tests for L7.4 features: 0BA8 VM/Modbus card, Network View link colors, and AI/DI pin-overlap lint."""

from open_zba.lint import OA010_AI_DI_PIN_OVERLAP, check_ai_di_pin_overlap
from open_zba.model import BlockNode, Diagram, EthernetConnection, HardwareProfile, ProjectDossier
from open_zba.render_hardware import render_hardware_panel_html, render_topology_svg
from open_zba.render_html import render_html_dossier


def test_vm_modbus_reference_card_present_in_hardware_panel():
    dossier = ProjectDossier(path="synthetic.lsc", format_id="lsc")
    html = render_hardware_panel_html(dossier)
    assert "V0–V850" in html
    assert "984" in html
    assert "985–990" in html
    assert "1024–1031" in html
    assert "1032–1063" in html
    assert "1064–1071" in html
    assert "1072–1103" in html
    assert "1104–1117" in html
    assert "1118–1245" in html
    assert "1246–1261" in html
    assert "1262–1389" in html
    assert "1390–1405" in html
    assert "1406–1469" in html
    assert "502–510" in html
    assert "20.00–27.00" in html
    assert "00.01–18.FF" in html
    assert "02.00" in html


def test_network_topology_link_colors_and_legend():
    dossier = ProjectDossier(
        path="synthetic.lsc",
        format_id="lsc",
        hardware_profile=HardwareProfile(model="0BA8", family="LOGO! 8", ip="192.168.0.10"),
        ethernet_connections=[
            EthernetConnection(name="S7_Peer", role="Client", protocol="S7", remote_ip="192.168.0.20"),
            EthernetConnection(name="MB_Drive", role="Client", protocol="Modbus TCP", remote_ip="192.168.0.30"),
        ],
    )
    svg = render_topology_svg(dossier)
    assert "net-link-s7" in svg
    assert "net-link-modbus" in svg
    assert "net-legend" in svg
    assert "PC ↔ Device" in svg
    assert "LOGO!/S7/HMI/CIM" in svg
    assert "Modbus TCP" in svg
    assert "Read-only NI/NQ" in svg


def test_ai_di_pin_overlap_positive_and_negative():
    # Positive: AI1 + I7
    d1 = Diagram(
        name="Main",
        blocks=[BlockNode(id="AI1", opcode="AI"), BlockNode(id="I7", opcode="I")],
    )
    f1 = check_ai_di_pin_overlap(d1)
    assert len(f1) == 1
    assert f1[0].code == OA010_AI_DI_PIN_OVERLAP
    assert "AI1" in f1[0].message and "I7" in f1[0].message

    # Positive: AI3 + I1
    d2 = Diagram(
        name="Main",
        blocks=[BlockNode(id="AI3", opcode="AI"), BlockNode(id="I1", opcode="I")],
    )
    f2 = check_ai_di_pin_overlap(d2)
    assert len(f2) == 1
    assert f2[0].code == OA010_AI_DI_PIN_OVERLAP
    assert "AI3" in f2[0].message and "I1" in f2[0].message

    # Negative: AI1 + I1 (no shared terminal)
    d3 = Diagram(
        name="Main",
        blocks=[BlockNode(id="AI1", opcode="AI"), BlockNode(id="I1", opcode="I")],
    )
    assert check_ai_di_pin_overlap(d3) == []

    # Integrated into HTML Lint tab
    doc = render_html_dossier(ProjectDossier(path="synthetic.lsc", format_id="lsc", diagrams=[d1]))
    assert OA010_AI_DI_PIN_OVERLAP in doc
