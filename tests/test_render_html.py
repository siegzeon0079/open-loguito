"""Synthetic clean-room tests for open_zba.render_html."""

from __future__ import annotations

from open_zba.diagnostics import make_oa004
from open_zba.model import (
    BlockNode,
    ConnectionEdge,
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
    assert (
        '<meta http-equiv="Content-Security-Policy" content="default-src \'none\'; '
        "img-src 'self' data: blob:; style-src 'unsafe-inline'; script-src 'unsafe-inline';\"/>"
    ) in doc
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


def test_render_html_dossier_includes_st_panel_and_copy_controls() -> None:
    diag = Diagram(
        kind="fbd",
        name="StPanelDemo",
        blocks=[
            BlockNode(id="I1", opcode="I", name="Start"),
            BlockNode(id="Q1", opcode="Q", name="Run"),
        ],
        connections=[ConnectionEdge(source_block="I1", target_block="Q1")],
    )
    dossier = ProjectDossier(path="st_panel.lsc", format_id="lsc", diagrams=[diag])
    doc = render_html_dossier(dossier)
    assert 'data-toggle-view="st">ST</button>' in doc
    assert 'class="active" data-toggle-view="native">FBD</button>' in doc
    assert 'class="st-wrap svg-view-st"' in doc
    assert '<pre class="code-well"><code id="st-code-1">' in doc
    assert 'data-copy-st="st-code-1"' in doc
    assert "Copy ST" in doc
    assert "Download .st" in doc
    assert "Copiar ST" in doc
    assert "PROGRAM StPanelDemo" in doc
    assert "Q1 := I1;" in doc


def test_cli_report_exports_st_file(tmp_path, monkeypatch) -> None:
    from open_zba import cli

    diag = Diagram(
        kind="fbd",
        name="CliStDemo",
        blocks=[
            BlockNode(id="I1", opcode="I", name="Start"),
            BlockNode(id="Q1", opcode="Q", name="Run"),
        ],
        connections=[ConnectionEdge(source_block="I1", target_block="Q1")],
    )
    dossier = ProjectDossier(path="cli_st_demo.lsc", format_id="lsc", diagrams=[diag])
    src = tmp_path / "cli_st_demo.lsc"
    src.write_text("synthetic", encoding="ascii")
    monkeypatch.setattr(cli, "_inspect_path", lambda _path: dossier)

    html_out = tmp_path / "dossier.html"
    st_out = tmp_path / "exports" / "cli_st_demo.st"
    code = cli.main(
        ["report", str(src), "-o", str(html_out), "--st-out", str(st_out)]
    )
    assert code == 0
    assert html_out.is_file()
    assert st_out.is_file()
    st_text = st_out.read_text(encoding="utf-8")
    assert "(* File: cli_st_demo.lsc *)" in st_text
    assert "PROGRAM CliStDemo" in st_text
    assert "Q1 := I1;" in st_text


def test_open_zba_exports_st_helpers() -> None:
    import open_zba

    assert open_zba.__version__ == "0.10.0"
    assert callable(open_zba.lower_diagram_to_st)
    assert callable(open_zba.export_project_st)


def test_build_hardware_csv_neutralizes_formula_injection() -> None:
    import csv
    import io

    dossier = ProjectDossier(
        path="=cmd!A0.lsc",
        format_id="lsc",
        hardware="+SUM(1,2)",
        network_devices=[
            NetworkDevice(
                id="1",
                name="@SUM(1,1)",
                type="\t=1+1",
                ip="\r=evil",
                subnet="255.255.255.0",
                gateway="plain",
            ),
            NetworkDevice(id="2", name="-", type="LOGO8", ip="-5"),
        ],
    )
    rows = list(csv.reader(io.StringIO(build_hardware_csv(dossier))))
    flat = [cell for row in rows for cell in row]
    assert "'=cmd!A0.lsc" in flat
    assert "'+SUM(1,2)" in flat
    assert "'@SUM(1,1)" in flat
    assert "'\t=1+1" in flat
    assert "'\r=evil" in flat
    assert "-5" in flat  # numeric negative remains untouched
    assert "-" in flat  # literal dash remains untouched
