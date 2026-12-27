"""Synthetic clean-room tests for open_zba.render_html."""

from __future__ import annotations

from open_zba.diagnostics import make_oa004
from open_zba.model import (
    BlockNode,
    Diagram,
    MessageText,
    NetworkDevice,
    ProjectDossier,
    VersionInfo,
)
from open_zba.render_html import build_hardware_csv, render_html_dossier


def test_render_html_dossier_controls_escaping_and_redaction() -> None:
    dossier = ProjectDossier(
        path="demo_plant.lnp",
        format_id="lnp",
        hardware="LOGO!8.3",
        version=VersionInfo(major=8, minor=3),
        diagrams=[
            Diagram(
                kind="fbd",
                name="Main",
                blocks=[BlockNode(id="1", opcode="AND", name='<img src=x onerror="alert(1)">')],
                messages=[
                    MessageText(
                        block_id="1",
                        text_id=1,
                        message_line_rtf=r"{\rtf1\ansi Status OK\par}",
                    )
                ],
            )
        ],
        network_devices=[
            NetworkDevice(
                id="1",
                name="NodeA",
                type="LOGO8",
                ip="192.168.0.10",
                subnet="255.255.255.0",
                gateway="192.168.0.1",
            )
        ],
        settings={
            "EmailSetting.password": "SuperSecretRawValue",
            "DrawingProperties.fPassword": "",
        },
        diagnostics=[make_oa004("Synthetic OA004 note", location="demo_plant.lnp")],
    )
    doc = render_html_dossier(dossier)
    assert "<!DOCTYPE html>" in doc
    assert "SuperSecretRawValue" not in doc
    assert "&lt;set&gt;" in doc or "<set>" in doc
    assert "&lt;none&gt;" in doc or "<none>" in doc
    assert '<img src=x onerror="alert(1)">' not in doc
    assert "&lt;img src=x" in doc
    assert "Status OK" in doc
    assert "OA004" in doc
    # Mode controls: Light/Dark, Classic/Compact, EN/ES
    assert 'data-theme="light"' in doc
    assert 'id="theme-toggle"' in doc
    assert 'data-set-layout="classic"' in doc
    assert 'data-set-layout="compact"' in doc
    assert 'data-set-lang="en"' in doc
    assert 'data-set-lang="es"' in doc
    # Zero external CDN links (only the standard SVG XML namespace is allowed)
    assert "https://" not in doc
    assert "http://" not in doc.replace("http://www.w3.org/2000/svg", "")
    # Canonical 6-tab open-awl order with default active Blocks & Diagrams
    assert 'class="tab-btn active" data-tab="tab-blocks"' in doc
    assert "Blocks &amp; Diagrams" in doc
    assert "Symbol Table" in doc
    assert "Cross-Reference" in doc
    assert "Lint" in doc
    assert "Hardware" in doc
    assert "Export" in doc
    assert "Bloques y Diagramas" in doc
    assert "Tabla de Símbolos" in doc
    assert "Referencias Cruzadas" in doc
    # Exact open-awl 2-line inner header + severity KPI pills
    assert "<h1>demo_plant</h1>" in doc
    assert "open-zba ISA-101 Dossier" in doc
    assert 'class="kpis" id="kpi-bar"' in doc
    assert "kpi sev-error" in doc
    assert "kpi sev-warn" in doc
    assert "kpi sev-info" in doc
    assert "&#9650; 1 " in doc
    # ES KPI translations
    assert "kpi_blocks_lbl: 'Bloques'" in doc
    assert "kpi_symbols_lbl: 'Símbolos'" in doc
    assert "kpi_wires_lbl: 'Conexiones'" in doc
    assert "kpi_errors_lbl: 'Errores'" in doc
    assert "kpi_warnings_lbl: 'Advertencias'" in doc
    # Block Explorer row parity: name LEFT, badge RIGHT, justify-content: space-between
    assert "justify-content: space-between" in doc
    assert 'class="be-list"' in doc
    assert '<span class="be-name">Main</span><span class="be-badge">FBD</span>' in doc
    # Save PNG / Copy PNG & FBD|LAD toggle present on convertible diagrams
    assert "data-save-png=" in doc
    assert "data-copy-png=" in doc
    assert "Guardar PNG" in doc
    assert "Copiar PNG" in doc
    assert 'data-toggle-view="native"' in doc
    assert 'data-toggle-view="alt"' in doc
    # True sibling .compact-shell layout + localStorage persistence keys
    assert 'class="compact-shell" id="compact-shell"' in doc
    assert 'class="compact-sidebar"' in doc
    assert 'class="compact-nav" id="compact-nav"' in doc
    assert 'class="compact-main"' in doc
    assert 'class="compact-section"' in doc
    assert 'class="compact-block-card"' in doc
    assert "open_zba_theme" in doc
    assert "open_zba_layout" in doc
    assert "open_zba_lang" in doc
    assert "nav_overview: 'Resumen'" in doc


def test_build_hardware_csv_contains_cpu_and_devices() -> None:
    dossier = ProjectDossier(
        path="net.lnp",
        format_id="lnp",
        hardware="LOGO!8.3",
        network_devices=[NetworkDevice(id="1", name="NodeA", type="LOGO8", ip="192.168.0.10")],
    )
    csv_text = build_hardware_csv(dossier)
    assert "Name,Model,Category,Address,Details" in csv_text
    assert "LOGO!8.3" in csv_text
    assert "NodeA" in csv_text
    assert "192.168.0.10" in csv_text
