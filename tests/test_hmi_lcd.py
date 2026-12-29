"""Tests for LOGO! LCD/TDE HMI rendering."""

from open_zba.javaser import JSerObject
from open_zba.model import (
    BlockNode,
    ConnectionEdge,
    Diagram,
    MessageText,
    ProjectDossier,
    VersionInfo,
)
from open_zba.parser_lsc import _decode_message_lines, _record_param, compute_io_summary
from open_zba.render_hmi import (
    _trace_screen_backlight,
    detect_backlight_flags,
    render_hmi_panel_html,
)
from open_zba.render_html import render_html_dossier


def _dossier(hardware: str = "LOGO!8", messages=None, blocks=None) -> ProjectDossier:
    return ProjectDossier(
        path="synthetic",
        format_id="lsc",
        hardware=hardware,
        diagrams=[Diagram(blocks=blocks or [], messages=messages or [])],
    )


def test_per_series_capacities():
    assert compute_io_summary([], "0BA6")["DI"]["max"] == 24
    assert compute_io_summary([], "0BA8")["DQ"]["max"] == 20
    v91 = compute_io_summary([], "LOGO! 9.1")
    assert v91["DI"]["max"] == 64
    assert v91["DQ"]["max"] == 60


def test_backlight_colors():
    dossier = _dossier(blocks=[BlockNode(id="M25"), BlockNode(id="M26"), BlockNode(id="M28"), BlockNode(id="M31")])
    colors = {f["block_id"]: f["color"] for f in detect_backlight_flags(dossier)}
    assert colors["M25"] == "white"
    assert colors["M28"] == "amber"
    assert colors["M31"] == "red"
    dossier_v91 = _dossier("LOGO! 9.1", blocks=[BlockNode(id="M25"), BlockNode(id="M26")])
    colors = {f["block_id"]: f["color"] for f in detect_backlight_flags(dossier_v91)}
    assert colors["M25"] == "dark-green"
    assert colors["M26"] == "dark-green"


def test_hmi_geometry_escaping_and_html_views():
    message = MessageText(block_id="B001", text_id=1, lines=["SAFE <TEXT>", "STATUS"], priority=1)
    html_ba6 = render_hmi_panel_html(_dossier("0BA6", [message]))
    assert "4×12" in html_ba6
    assert "SAFE &lt;TEXT&gt;" in html_ba6
    assert "JSerObject(" not in html_ba6
    html_ba8 = render_hmi_panel_html(_dossier("0BA8", [message]))
    assert "6×16 BM / 6×20 TDE" in html_ba8
    dossier = _dossier("0BA8", [message])
    classic = render_html_dossier(dossier)
    compact = render_html_dossier(dossier)
    assert "LCD / TDE" in classic
    assert 'id="tab-hmi"' in classic
    assert 'data-tab="tab-hmi"' in classic
    assert "LCD / TDE" in compact


def test_structured_message_line_decoding_and_enum_pills():
    rtf = [
        JSerObject(
            class_name="DE.siemens.ad.logo.model.MessageLineRTF",
            fields={"fLineNumber": 1, "fContents": [80, 85, 77, 80, 32, 49]},
        ),
        JSerObject(
            class_name="DE.siemens.ad.logo.model.MessageLineRTF",
            fields={"fLineNumber": 0, "fContents": [83, 84, 65, 84, 85, 83, 32, 21]},
        ),
    ]
    lines = _decode_message_lines(rtf)
    assert lines == ["STATUS [PARAM.Param]", "PUMP 1"]
    assert "<DE.siemens.ad." not in "\n".join(lines)
    assert "JSerObject(" not in "\n".join(lines)
    message = MessageText(
        block_id="B001",
        lines=lines,
        show_dest=2,
        ticker_type=1,
        char_set=0,
    )
    panel = render_hmi_panel_html(_dossier("0BA8", [message]))
    assert "BM+TDE" in panel
    assert "Line" in panel
    assert "Set 1" in panel


def test_real_dynamic_ref_fallback_and_screen_metadata_data():
    rtf = JSerObject(
        class_name="DE.siemens.ad.logo.model.MessageLineRTF",
        fields={
            "fLineNumber": 0,
            "fContents": [65, 32, 21, 32, 67, 110, 116],
        },
    )
    lines = _decode_message_lines([rtf])
    assert "JSerObject(" not in "\n".join(lines)
    assert "<DE.siemens.ad." not in "\n".join(lines)
    message = MessageText(block_id="B032", lines=["A [B032.Cnt]"], show_dest=2, ticker_type=1, char_set=0)
    panel = render_hmi_panel_html(_dossier("0BA8", [message]))
    assert "data-hmi-meta=" in panel
    assert 'select class="hmi-screen"' in panel
    assert 'addEventListener("change"' in panel
    assert "BM+TDE" in panel


def test_legacy_message_lines_and_v7_geometry():
    block = JSerObject(
        class_name="DE.siemens.ad.logo.model.MessageBlock",
        fields={"fBlockNumber": 32, "fBlockNumberPrefix": ""},
    )
    param = JSerObject(
        class_name="DE.siemens.ad.logo.model.MessageParameter",
        fields={
            "fBlock": block,
            "fMessageRTFs": [None],
            "fMsgNumber": 7,
            "fPriority": JSerObject(class_name="java.lang.Integer", fields={"value": 1}),
            "fReceipt": True,
            "fDefaultCharSetID": 0,
            "fMessage": [
                JSerObject(class_name="DE.siemens.ad.logo.util.MessageLine", fields={"fLineNumber": 0, "fText": "\x00\x00\x00"}),
                JSerObject(class_name="DE.siemens.ad.logo.util.MessageLine", fields={"fLineNumber": 0, "fText": "\x00\x00\x00"}),
                JSerObject(class_name="DE.siemens.ad.logo.util.MessageLine", fields={"fLineNumber": 0, "fText": "STAR MODE\x00"}),
                JSerObject(class_name="DE.siemens.ad.logo.util.MessageLine", fields={"fLineNumber": 0, "fText": "MOTOR\x00"}),
            ],
        },
    )
    diagram = Diagram()
    _record_param(param, "", diagram)
    assert len(diagram.messages) == 1
    assert diagram.messages[0].lines == ["", "", "STAR MODE", "MOTOR"]
    dossier = ProjectDossier(path="synthetic", format_id="lld", hardware="Unknown", version=VersionInfo(major=7), diagrams=[diagram])
    panel = render_hmi_panel_html(dossier)
    assert "4×12" in panel


def test_logo5_geometry():
    dossier = _dossier("Logo5", [MessageText(block_id="B001", lines=["ONE"])])
    panel = render_hmi_panel_html(dossier)
    assert "4×12" in panel


def _contrast_ratio(fg: str, bg: str) -> float:
    def luminance(color: str) -> float:
        raw = color.lstrip("#")
        channels = [int(raw[i : i + 2], 16) / 255 for i in (0, 2, 4)]

        def linear(value: float) -> float:
            return value / 12.92 if value <= 0.04045 else ((value + 0.055) / 1.055) ** 2.4

        r, g, b = (linear(channel) for channel in channels)
        return 0.2126 * r + 0.7152 * g + 0.0722 * b

    hi, lo = sorted((luminance(fg), luminance(bg)), reverse=True)
    return (hi + 0.05) / (lo + 0.05)


def test_hmi_bezel_card_is_theme_aware_with_dark_lcd_bezel():
    message = MessageText(block_id="MSG", lines=["TEST"], priority=1)
    dossier = _dossier(
        "0BA8",
        [message],
        [BlockNode(id="MSG"), BlockNode(id="M25"), BlockNode(id="M28")],
    )
    panel = render_hmi_panel_html(dossier)
    doc = render_html_dossier(dossier)

    assert "M25 BM backlight" in panel
    assert "M28 BM amber alarm" in panel
    assert ">Default</button>" in panel

    # Outer HMI card, pills, and controls follow the active page theme tokens.
    assert ":root, [data-theme=\"light\"] {" in doc
    assert "[data-theme=\"dark\"] {" in doc
    assert "--bg-surface: #F7F8FA;" in doc
    assert "--bg-surface: #252B33;" in doc
    assert "--bg-elevated: #FFFFFF;" in doc
    assert "--bg-elevated: #2D3540;" in doc
    assert "--ink-primary: #1E242B;" in doc
    assert "--ink-primary: #E2E6EC;" in doc
    assert "--border: #CFD5DE;" in doc
    assert "--border: #38414D;" in doc
    assert ".hmi-bezel-card { border: 1px solid var(--border); border-radius: 8px; background: var(--bg-surface); color: var(--ink-primary); padding: 10px; margin: 8px 0; }" in doc
    assert ".hmi-pill { border:1px solid var(--border); border-radius:999px; padding:2px 7px; font:11px var(--font-mono); background:var(--bg-elevated); color:var(--ink-primary); }" in doc
    assert ".hmi-device { border:1px solid var(--border); background:var(--bg-elevated); color:var(--ink-primary); border-radius:4px; padding:3px 8px; cursor:pointer; }" in doc
    assert ".hmi-light-btn.hmi-active { outline:2px solid var(--accent-active); background:#1D4ED8; border-color:#1D4ED8; color:#FFFFFF; }" in doc
    assert '[data-theme="dark"] .hmi-light-btn.hmi-active { outline-color:#60A5FA; border-color:#93C5FD; }' in doc

    # Only the compact physical LCD enclosure remains dark; screen text stays dark on light tint.
    assert ".hmi-lcd-wrap { margin:10px auto; width:max-content; max-width:100%; padding:10px 14px; background:#20242a; border:3px solid #111827;" in doc
    assert ".hmi-lcd { background:var(--hmi-tint, #DFF4CE); color:#17202A;" in doc
    assert ".hmi-geometry { text-align:center; font:11px var(--font-mono); color:var(--ink-secondary); }" in doc
    assert ".hmi-fallback { margin-top:8px; color:var(--ink-primary); }" in doc

    for fg, bg in (
        ("#1E242B", "#F7F8FA"),
        ("#1E242B", "#FFFFFF"),
        ("#E2E6EC", "#252B33"),
        ("#E2E6EC", "#2D3540"),
        ("#FFFFFF", "#1D4ED8"),
        ("#17202A", "#DFF4CE"),
        ("#17202A", "#F1F5F9"),
        ("#17202A", "#FDE68A"),
        ("#17202A", "#FCA5A5"),
    ):
        assert _contrast_ratio(fg, bg) >= 4.5


def test_backlight_trace_and_clickable_tints():
    red = _dossier("0BA8", blocks=[BlockNode(id="MSG"), BlockNode(id="M29")])
    red.diagrams[0].connections = [ConnectionEdge(source_block="MSG", target_block="M29")]
    assert _trace_screen_backlight(red, "MSG") == "red"

    amber = _dossier("0BA8", blocks=[BlockNode(id="MSG"), BlockNode(id="M28")])
    amber.diagrams[0].connections = [ConnectionEdge(source_block="MSG", target_block="M28")]
    assert _trace_screen_backlight(amber, "MSG") == "amber"

    white = _dossier("0BA8", blocks=[BlockNode(id="MSG"), BlockNode(id="M25")])
    white.diagrams[0].connections = [ConnectionEdge(source_block="MSG", target_block="M25")]
    assert _trace_screen_backlight(white, "MSG") == "white"

    dark = _dossier("LOGO! 9.1", blocks=[BlockNode(id="MSG"), BlockNode(id="M25")])
    dark.diagrams[0].connections = [ConnectionEdge(source_block="MSG", target_block="M25")]
    assert _trace_screen_backlight(dark, "MSG") == "dark-green"

    panel = render_hmi_panel_html(
        _dossier("0BA8", [MessageText(block_id="MSG", lines=["TEST"])], [BlockNode(id="MSG"), BlockNode(id="M25")])
    )
    assert "data-hmi-tint=" in panel
    assert "data-hmi-meta=" in panel


def test_fcontents_filters_surrogates_and_xml_nonchars_in_html_and_svg() -> None:
    import xml.etree.ElementTree as ET

    from open_zba.render_svg import render_fbd_svg

    rtf = [
        JSerObject(
            class_name="DE.siemens.ad.logo.model.MessageLineRTF",
            fields={"fLineNumber": 0, "fContents": [65, 0xFFFF, 0xD800, 66]},
        )
    ]
    lines = _decode_message_lines(rtf)
    assert lines == ["AB"]
    diagram = Diagram(
        blocks=[BlockNode(id="B001", opcode="MSG", name="Message")],
        messages=[
            MessageText(
                block_id="B001",
                text_id=1,
                lines=lines,
                message_line_rtf="\n".join(lines),
            )
        ],
    )
    dossier = ProjectDossier(
        path="synthetic_surrogate.lsc",
        format_id="lsc",
        hardware="LOGO!8.3",
        diagrams=[diagram],
    )
    html_doc = render_html_dossier(dossier)
    html_doc.encode("utf-8")
    svg = render_fbd_svg(diagram, title=diagram.name)
    ET.fromstring(svg.encode("utf-8"))
    assert "\ud800" not in html_doc and "\uffff" not in html_doc
    assert "\ud800" not in svg and "\uffff" not in svg
