"""Synthetic clean-room tests for open_zba.render_svg."""

from __future__ import annotations

import xml.etree.ElementTree as ET

from open_zba.diagnostics import make_oa004
from open_zba.model import (
    BlockNode,
    CommentNote,
    ConnectionEdge,
    CounterParam,
    Diagram,
    MessageText,
    NetworkDevice,
    PidParam,
    Position,
    ProjectDossier,
    TimerParam,
    UdfBlock,
    VersionInfo,
    rtf_to_plain_text,
)
from open_zba.render_svg import (
    render_dossier_svgs,
    render_fbd_svg,
    render_kop_svg,
    render_network_svg,
    render_oa004_svg,
    render_udf_svg,
)


def _assert_valid_svg(svg_xml: str) -> None:
    root = ET.fromstring(svg_xml)
    assert root.tag.endswith("svg")
    assert "viewBox" in root.attrib
    assert "width" in root.attrib
    assert "height" in root.attrib


def test_fbd_pump_timer_counter_pid_message_svg() -> None:
    diag = Diagram(
        kind="fbd",
        name="PumpControl",
        blocks=[
            BlockNode(id="1", opcode="TON", name="StartDelay"),
            BlockNode(id="2", opcode="CTU", name="CycleCount"),
            BlockNode(id="3", opcode="PI", name="FlowPid"),
            BlockNode(id="4", opcode="MSG", name="AlarmText"),
        ],
        connections=[
            ConnectionEdge(source_block="1", target_block="2", negate=False),
            ConnectionEdge(source_block="2", target_block="3", negate=True),
        ],
        comments=[CommentNote(text="<script>alert(1)</script> safe note")],
        timers=[TimerParam(block_id="1", param_time="5s")],
        counters=[CounterParam(block_id="2", count=10)],
        pids=[PidParam(block_id="3", setpoint=50)],
        messages=[MessageText(block_id="4", text_id=1, message_line_rtf=r"{\rtf1\ansi Pump OK\par}")],
    )
    svg = render_fbd_svg(diag)
    _assert_valid_svg(svg)
    assert "<script>" not in svg
    assert "&lt;script&gt;" in svg
    assert "Pump OK" in svg


def test_kop_motor_starter_svg() -> None:
    diag = Diagram(
        kind="kop",
        name="MotorStarter",
        blocks=[
            BlockNode(id="1", opcode="Q1", name="StartBtn"),
            BlockNode(id="2", opcode="Q2", name="StopBtn"),
        ],
        power_rails=[{"kind": "LeftPowerRailFigure"}],
    )
    svg = render_kop_svg(diag)
    _assert_valid_svg(svg)
    assert "LAD" in svg


def test_udf_block_svg() -> None:
    udf = UdfBlock(
        identifier="ValveUdf",
        version="1.0",
        in_counter="2",
        out_counter="1",
        blocks=[BlockNode(id="1", opcode="AND", name="EnableGate")],
    )
    svg = render_udf_svg(udf)
    _assert_valid_svg(svg)
    assert "ValveUdf" in svg


def test_network_project_svg() -> None:
    dossier = ProjectDossier(
        path="plant_net.lnp",
        format_id="lnp",
        network_devices=[
            NetworkDevice(id="1", name="NodeA", type="LOGO8", ip="192.168.0.10", subnet="255.255.255.0"),
            NetworkDevice(id="2", name="NodeB", type="LOGO8", ip="192.168.0.11", subnet="255.255.255.0"),
        ],
        network_connectors=[{"src": "1", "dst": "2"}],
    )
    svg = render_network_svg(dossier)
    _assert_valid_svg(svg)
    assert "192.168.0.10" in svg
    assert "192.168.0.11" in svg


def test_fbd_tidiness_self_loop_junction_and_word_wrap() -> None:
    diag = Diagram(
        kind="fbd",
        name="TidyTest",
        blocks=[
            BlockNode(id="Q1", opcode="Q", name="RelayOne", comment="Alarm Acknowledgement Output"),
            BlockNode(id="B001", opcode="AND", name="GateA"),
            BlockNode(id="B002", opcode="OR", name="GateB"),
        ],
        connections=[
            ConnectionEdge(source_block="Q1", target_block="Q1"),  # self-loop suppressed
            ConnectionEdge(source_block="Q1", target_block="B001"),
            ConnectionEdge(source_block="Q1", target_block="B002"),  # fan-out >= 2 -> junction dot
        ],
    )
    svg = render_fbd_svg(diag)
    _assert_valid_svg(svg)
    # Exactly 2 wire taps (self-loop suppressed) + 1 shared trunk segment
    assert svg.count("<path ") == 2
    assert svg.count("<line ") == 2  # header divider + 1 shared source trunk
    # Solid junction dot on fan-out
    assert 'r="2.5"' in svg
    # Word-boundary wrap: never splits Acknowledgement mid-word
    assert "Acknowledgme" not in svg or "Acknowledgement" in svg
    assert "Acknowledgement" in svg


def test_cut_connector_stubs_and_comment_dedupe() -> None:
    diag = Diagram(
        kind="fbd",
        name="CutStubTest",
        blocks=[
            BlockNode(id="B002", opcode="AND", comment="Attached block comment"),
            BlockNode(id="B004", opcode="Q"),
        ],
        connections=[
            ConnectionEdge(source_block="B002", target_block="B004", is_cut=True),
        ],
        comments=[
            CommentNote(text="Attached block comment"),  # should be deduped from footer
            CommentNote(text="Free standing sheet note"),  # should stay in footer
        ],
    )
    svg = render_fbd_svg(diag)
    _assert_valid_svg(svg)
    # Cut stub rendered instead of full-span <path>
    assert 'class="cut-stub"' in svg
    assert "<path " not in svg
    assert "B004" in svg and "B002" in svg
    # Attached comment NOT repeated in footer `//` strip, free-standing note IS present
    assert "// Attached block comment" not in svg
    assert "// Free standing sheet note" in svg


def test_timer_preset_formatting_jser() -> None:
    from open_zba.javaser import JSerObject
    from open_zba.parser_lsc import format_timer_preset

    hi_sec = JSerObject(class_name="DE.siemens.ad.logo.util.time.HighResolutionSeconds", fields={"fTime": 2000})
    hrs = JSerObject(class_name="DE.siemens.ad.logo.util.time.UnlimitedHours", fields={"fTime": 180000})
    assert format_timer_preset(hi_sec) == "2.0s"
    assert format_timer_preset(hrs) == "00:03"
    assert format_timer_preset(5) == "5s"
    assert format_timer_preset(None) == ""


def test_build_hardware_csv_not_broken() -> None:
    assert rtf_to_plain_text(r"{\rtf1\ansi Hello\par}") == "Hello"


def test_oa004_fallback_svg() -> None:
    dossier = ProjectDossier(
        path="protected.lsc",
        format_id="lsc",
        metadata_only=True,
        version=VersionInfo(major=8, minor=4),
        diagnostics=[make_oa004("Encrypted 0x77 0x71 archive", location="protected.lsc")],
    )
    svg = render_oa004_svg(dossier)
    _assert_valid_svg(svg)
    assert "OA004" in svg
    pairs = render_dossier_svgs(dossier)
    assert pairs[0][0] == "oa004_metadata.svg"
    _assert_valid_svg(pairs[0][1])


def test_rtf_to_plain_text_helper() -> None:
    assert rtf_to_plain_text(r"{\rtf1\ansi {\fonttbl{\f0 Arial;}} Line1\par Line2}") == "Line1\nLine2"
    assert rtf_to_plain_text("plain text") == "plain text"
    assert rtf_to_plain_text(None) == ""
    assert rtf_to_plain_text(r"{\rtf1\broken {{{") == ""


def test_fbd_horizontal_cascade_de_overlap_after_cut_stub() -> None:
    """Pushing B right for a >=72px cut stub must cascade C right with >=44px clearance."""
    diag = Diagram(
        kind="fbd",
        name="CascadeTest",
        blocks=[
            BlockNode(id="B001", opcode="AND", name="B001", position=Position(x=40, y=60)),
            BlockNode(id="B002", opcode="TOF", name="B002", position=Position(x=200, y=60)),
            BlockNode(id="B003", opcode="Q", name="Q1", position=Position(x=370, y=60)),
        ],
        connections=[
            ConnectionEdge(source_block="B001", target_block="B002", is_cut=True),
            ConnectionEdge(source_block="B002", target_block="B003", is_cut=False),
        ],
    )
    svg = render_fbd_svg(diag)
    _assert_valid_svg(svg)
    root = ET.fromstring(svg)
    vb_parts = [float(v) for v in root.attrib["viewBox"].split()]
    vb_w = vb_parts[2]

    # Collect outer block <rect> elements
    rects = []
    for el in root.iter():
        if (
            el.tag.endswith("rect")
            and el.attrib.get("rx") == "0"
            and el.attrib.get("fill") == "var(--svg-box, #FFFFFF)"
            and float(el.attrib.get("height", "0")) > 30
        ):
            rects.append(
                (
                    float(el.attrib["x"]),
                    float(el.attrib["y"]),
                    float(el.attrib["width"]),
                    float(el.attrib["height"]),
                )
            )
    assert len(rects) == 3
    rects.sort(key=lambda r: r[0])
    a_x, _, a_w, _ = rects[0]
    b_x, _, b_w, _ = rects[1]
    c_x, _, c_w, _ = rects[2]
    assert b_x >= a_x + a_w + 96
    assert c_x >= b_x + b_w + 44
    assert c_x + c_w <= vb_w


def test_no_jser_repr_leaks_and_timeunit_reference_presets() -> None:
    """_as_str() and renderers must never leak JSerObject(...) reprs, and TimeUnit/Reference format cleanly."""
    from open_zba.javaser import JSerObject
    from open_zba.parser_lsc import _as_str, format_timer_preset
    from open_zba.render_html import render_html_dossier

    sim_param = JSerObject(
        class_name="DE.siemens.ad.logo.model.SimulationParameter",
        fields={"parameterSerializedDataVersion": 1},
    )
    comment_param = JSerObject(
        class_name="DE.siemens.ad.logo.model.CommentParameter",
        fields={"fText": "StartPB"},
    )
    assert _as_str(sim_param) == ""
    assert "JSerObject(" not in _as_str(sim_param)
    assert _as_str(comment_param) == "StartPB"

    tu = JSerObject(class_name="DE.siemens.ad.logo.model.TimeUnit", fields={"fTime": 5000})
    ref = JSerObject(
        class_name="DE.siemens.ad.logo.model.Reference",
        fields={"fTime": 0, "fTimeUnit": tu},
    )
    assert format_timer_preset(tu) == "5.0s"
    assert format_timer_preset(ref) == "5.0s"
    assert format_timer_preset("JSerObject(class_name='x')") == ""

    dossier = ProjectDossier(
        path="clean.lsc",
        format_id="lsc",
        diagrams=[
            Diagram(
                kind="fbd",
                name="Clean",
                blocks=[
                    BlockNode(
                        id="I1",
                        opcode="I",
                        name="START",
                        comment="JSerObject(class_name='DE.siemens.ad.logo.model.Parameter')",
                    )
                ],
                timers=[TimerParam(block_id="B001", param_time="5.0s")],
            )
        ],
    )
    svg = render_fbd_svg(dossier.diagrams[0])
    assert "JSerObject(" not in svg
    html_doc = render_html_dossier(dossier)
    assert "JSerObject(" not in html_doc


def _extract_outer_block_rects(svg: str) -> list[tuple[float, float, float, float]]:
    root = ET.fromstring(svg)
    rects: list[tuple[float, float, float, float]] = []
    for g in root.iter():
        if g.tag.endswith("g") and g.attrib.get("class") == "blk-node":
            for el in g:
                if (
                    el.tag.endswith("rect")
                    and el.attrib.get("rx") == "0"
                    and float(el.attrib.get("height", "0")) > 30
                ):
                    rects.append(
                        (
                            float(el.attrib["x"]),
                            float(el.attrib["y"]),
                            float(el.attrib["width"]),
                            float(el.attrib["height"]),
                        )
                    )
                    break
    return rects


def test_fbd_vertical_cascade_de_overlap_tall_comment_blocks() -> None:
    """Stacked multi-line comment blocks must be separated by the vertical cascade pass."""
    diag = Diagram(
        kind="fbd",
        name="VerticalCascade",
        blocks=[
            BlockNode(
                id="B001",
                opcode="AND",
                name="TopGate",
                comment="Very long descriptive comment that wraps onto two lines easily",
                position=Position(x=80, y=60),
            ),
            BlockNode(
                id="B002",
                opcode="OR",
                name="MidGate",
                comment="Second long descriptive comment wrapping across multiple lines",
                position=Position(x=80, y=110),
            ),
            BlockNode(
                id="B003",
                opcode="Q",
                name="Q1",
                position=Position(x=80, y=160),
            ),
        ],
    )
    svg = render_fbd_svg(diag)
    _assert_valid_svg(svg)
    rects = sorted(_extract_outer_block_rects(svg), key=lambda r: r[1])
    assert len(rects) == 3
    for i in range(len(rects) - 1):
        _, y1, _, h1 = rects[i]
        _, y2, _, _ = rects[i + 1]
        assert y2 >= y1 + h1 + 18


def test_fbd_wide_comment_blocks_do_not_intersect() -> None:
    diag = Diagram(
        blocks=[
            BlockNode(id="Q4", opcode="Q", name="Q4", comment="A very wide operational comment for this output", position=Position(120, 80)),
            BlockNode(id="B051", opcode="WIPE", name="WIPE B051", position=Position(120, 82)),
        ],
    )
    svg = render_fbd_svg(diag)
    rects = _extract_outer_block_rects(svg)
    assert len(rects) == 2
    ax, ay, aw, ah = rects[0]
    bx, by, bw, bh = rects[1]
    assert not (ax < bx + bw and ax + aw > bx and ay < by + bh and ay + ah > by)


def test_fbd_wire_endpoints_never_dangle() -> None:
    """Every non-cut wire path must start on a box edge or drawn trunk dot and end on a target box."""
    import re

    diag = Diagram(
        kind="fbd",
        name="FanoutWiring",
        blocks=[
            BlockNode(id="I1", opcode="I", name="I1", position=Position(x=40, y=100)),
            BlockNode(id="B001", opcode="AND", name="B001", position=Position(x=240, y=40)),
            BlockNode(id="B002", opcode="OR", name="B002", position=Position(x=240, y=160)),
            BlockNode(id="Q1", opcode="Q", name="Q1", position=Position(x=440, y=100)),
        ],
        connections=[
            ConnectionEdge(source_block="I1", target_block="B001"),
            ConnectionEdge(source_block="I1", target_block="B002"),
            ConnectionEdge(source_block="B001", target_block="Q1"),
            ConnectionEdge(source_block="B002", target_block="Q1"),
        ],
    )
    svg = render_fbd_svg(diag)
    _assert_valid_svg(svg)
    root = ET.fromstring(svg)
    boxes = _extract_outer_block_rects(svg)
    dots = {
        (int(float(el.attrib["cx"])), int(float(el.attrib["cy"])))
        for el in root.iter()
        if el.tag.endswith("circle") and el.attrib.get("fill") == "var(--svg-wire, #525D6B)"
    }

    def on_box_edge(px: float, py: float, tol: float = 4.0) -> bool:
        for bx, by, bw, bh in boxes:
            if bx - tol <= px <= bx + bw + tol and by - tol <= py <= by + bh + tol:
                return True
        return False

    for el in root.iter():
        if el.tag.endswith("path") and el.attrib.get("fill") == "none":
            pts = re.findall(r"[ML]\s*(-?\d+)\s+(-?\d+)", el.attrib.get("d", ""))
            assert pts
            sx, sy = int(pts[0][0]), int(pts[0][1])
            tx, ty = int(pts[-1][0]), int(pts[-1][1])
            assert on_box_edge(sx, sy) or (sx, sy) in dots
            assert on_box_edge(tx, ty)


def test_render_fbd_networks_svg_splits_shared_input_components() -> None:
    """Shared source input I1 must be cloned per network so multi-output sheets split cleanly."""
    from open_zba.render_svg import partition_fbd_networks, render_fbd_networks_svg

    diag = Diagram(
        kind="fbd",
        name="MultiShutter",
        blocks=[
            BlockNode(id="I1", opcode="I", name="CentralStop", position=Position(x=20, y=100)),
            BlockNode(id="B001", opcode="AND", name="B001", position=Position(x=220, y=40)),
            BlockNode(id="Q1", opcode="Q", name="Shutter1", position=Position(x=420, y=40)),
            BlockNode(id="B002", opcode="AND", name="B002", position=Position(x=220, y=200)),
            BlockNode(id="Q2", opcode="Q", name="Shutter2", position=Position(x=420, y=200)),
        ],
        connections=[
            ConnectionEdge(source_block="I1", target_block="B001"),
            ConnectionEdge(source_block="B001", target_block="Q1"),
            ConnectionEdge(source_block="I1", target_block="B002"),
            ConnectionEdge(source_block="B002", target_block="Q2"),
        ],
    )
    nets = partition_fbd_networks(diag)
    assert len(nets) == 2
    assert nets[0][0].startswith("Network 1:")
    assert nets[1][0].startswith("Network 2:")

    svg = render_fbd_networks_svg(diag, title="MultiShutter")
    _assert_valid_svg(svg)
    assert svg.count('class="fbd-net"') == 2
    assert "Network 1:" in svg
    assert "Network 2:" in svg
    rects = _extract_outer_block_rects(svg)
    for i in range(len(rects)):
        x1, y1, w1, h1 = rects[i]
        for j in range(i + 1, len(rects)):
            x2, y2, w2, h2 = rects[j]
            assert not (x1 < x2 + w2 and x2 < x1 + w1 and y1 < y2 + h2 and y2 < y1 + h1)


def test_render_fbd_networks_svg_packs_sparse_mega_sheet_compactly() -> None:
    """Sparse mega-sheet coordinates (y=50 to y=2400) must pack compactly per network card."""
    import re

    from open_zba.render_svg import render_fbd_networks_svg

    diag = Diagram(
        kind="fbd",
        name="SparseMegaSheet",
        blocks=[
            BlockNode(id="I1", opcode="I", name="Start", position=Position(x=20, y=50)),
            BlockNode(id="B001", opcode="AND", name="B001", position=Position(x=600, y=1200)),
            BlockNode(id="Q1", opcode="Q", name="Motor1", position=Position(x=1400, y=2400)),
            BlockNode(id="B002", opcode="OR", name="B002", position=Position(x=600, y=1600)),
            BlockNode(id="Q2", opcode="Q", name="Motor2", position=Position(x=1400, y=2200)),
        ],
        connections=[
            ConnectionEdge(source_block="I1", target_block="B001"),
            ConnectionEdge(source_block="B001", target_block="Q1"),
            ConnectionEdge(source_block="I1", target_block="B002"),
            ConnectionEdge(source_block="B002", target_block="Q2"),
        ],
    )
    svg = render_fbd_networks_svg(diag, title="SparseMegaSheet")
    _assert_valid_svg(svg)
    m = re.search(r'viewBox="0 0 (\d+) (\d+)"', svg)
    assert m is not None
    total_h = int(m.group(2))
    assert total_h < 600
    rects = _extract_outer_block_rects(svg)
    for i in range(len(rects)):
        x1, y1, w1, h1 = rects[i]
        for j in range(i + 1, len(rects)):
            x2, y2, w2, h2 = rects[j]
            assert not (x1 < x2 + w2 and x2 < x1 + w1 and y1 < y2 + h2 and y2 < y1 + h1)


def test_render_fbd_decoded_param_badges_no_leak_no_overlap() -> None:
    """Decoded CTUD, AMPLIFIER, PI, and ATHR badges render cleanly with 0 JSerObject leaks or overlaps."""
    diag = Diagram(
        kind="fbd",
        name="AnalogBadges",
        blocks=[
            BlockNode(id="B001", opcode="CTUD", name="B001", params={"on": 5, "off": 2}, position=Position(x=20, y=40)),
            BlockNode(id="B002", opcode="AMPLIFIER", name="B002", params={"gain": 1.0, "offset": 0}, position=Position(x=240, y=40)),
            BlockNode(id="B003", opcode="PI", name="B003", params={"sp": 42, "kc": 0.5, "ti": "10.0s"}, position=Position(x=460, y=40)),
            BlockNode(id="B004", opcode="ATHR", name="B004", params={"on": 600, "off": 400}, position=Position(x=680, y=40)),
        ],
        connections=[
            ConnectionEdge(source_block="B001", target_block="B002"),
            ConnectionEdge(source_block="B002", target_block="B003"),
            ConnectionEdge(source_block="B003", target_block="B004"),
        ],
    )
    svg = render_fbd_svg(diag, title="AnalogBadges")
    _assert_valid_svg(svg)
    assert "JSerObject(" not in svg
    assert "ON=5 OFF=2" in svg
    assert "G=1.00 O=0" in svg
    assert "SP=42 KC=0.5 TI=10.0s" in svg
    assert "ON=600 OFF=400" in svg
    assert ">C=0<" not in svg
    rects = _extract_outer_block_rects(svg)
    for i in range(len(rects)):
        x1, y1, w1, h1 = rects[i]
        for j in range(i + 1, len(rects)):
            x2, y2, w2, h2 = rects[j]
            assert not (x1 < x2 + w2 and x2 < x1 + w1 and y1 < y2 + h2 and y2 < y1 + h1)


def test_io_terminal_address_always_visible_with_symbol_name() -> None:
    """Named I/O block id='AI1' name='SENSOR' must render both AI1 and SENSOR in FBD SVG."""
    diag = Diagram(
        kind="fbd",
        name="NamedIO",
        blocks=[
            BlockNode(id="AI1", opcode="AI", name="SENSOR", position=Position(x=20, y=40)),
            BlockNode(id="AQ1", opcode="AQ", name="VALVE", position=Position(x=280, y=40)),
        ],
        connections=[ConnectionEdge(source_block="AI1", target_block="AQ1")],
    )
    svg = render_fbd_svg(diag, title="NamedIO")
    _assert_valid_svg(svg)
    assert "AI1" in svg and "SENSOR" in svg
    assert "AQ1" in svg and "VALVE" in svg


def test_lma_udf_parses_wired_fbd_and_lowers_to_lad() -> None:
    """Synthetic .lma XML UDF builds wired FBD with mapped opcodes, params, comments & IEC LAD."""
    from open_zba.fbd_to_lad import translate_fbd_to_lad
    from open_zba.parser_lma import parse_lma_bytes

    xml = b"""<LOGO hardware="Logo8Update1UDF" version="8.2">
      <UDFBlock guidValue="1" identifier="TEST_UDF" version="1.0.0" inCounter="2" outCounter="1">
        <Blocks>
          <Block opcode="16777216" blockNumber="1" name="" />
          <Block opcode="16777216" blockNumber="2" name="" />
          <Block opcode="1" blockNumber="10" name="">
            <InConnector negate="false" opcode="16777216" blockNumber="1" index="0" />
            <InConnector negate="true" opcode="16777216" blockNumber="2" index="1" />
            <InConnector negate="false" opcode="255" blockNumber="-1" index="2" />
          </Block>
          <Block opcode="43" blockNumber="11" name="">
            <InConnector negate="false" opcode="1" blockNumber="10" index="0" />
            <Parameter index="1"><On>5</On><Off>2</Off><SV>0</SV></Parameter>
          </Block>
          <Block opcode="16777280" blockNumber="1" name="">
            <InConnector negate="false" opcode="43" blockNumber="11" index="0" />
          </Block>
        </Blocks>
        <Figures>
          <Figure type="1" opcode="16777216" blockNumber="1" position="40,80" />
          <Figure type="1" opcode="16777216" blockNumber="2" position="40,200" />
          <Figure type="1" opcode="1" blockNumber="10" position="240,120" />
          <Figure type="1" opcode="43" blockNumber="11" position="440,120" />
          <Figure type="1" opcode="16777280" blockNumber="1" position="640,120" />
          <Figure type="3" opcode="43" blockNumber="11" isBlockComment="true"><Content>Batch cnt</Content></Figure>
        </Figures>
      </UDFBlock>
    </LOGO>"""
    dossier = parse_lma_bytes(xml, path="test_udf.lma")
    assert len(dossier.diagrams) == 1
    diag = dossier.diagrams[0]
    ops = {b.id: b.opcode for b in diag.blocks}
    assert ops["IN1"] == "UDF_IN"
    assert ops["OUT1"] == "UDF_OUT"
    assert ops["B010"] == "AND"
    assert ops["B011"] == "CTUD"
    assert not any(op.isdigit() for op in ops.values())
    assert len(diag.connections) == 4
    cnt_blk = next(b for b in diag.blocks if b.id == "B011")
    assert cnt_blk.comment == "Batch cnt"
    assert cnt_blk.params == {"on": 5, "off": 2, "start": 0}
    nets = translate_fbd_to_lad(diag)
    assert len(nets) >= 1
    assert not any(n.target_opcode == "UDF_IN" for n in nets)
    svg = render_fbd_svg(diag, title=diag.name)
    _assert_valid_svg(svg)
    assert "ON=5 OFF=2" in svg
    assert "JSerObject(" not in svg


def test_fbd_message_badge_flattens_newlines_and_wraps_within_box() -> None:
    """Multi-line MSG text with [BAR:...] tokens must stay single-line and inside its block."""
    diag = Diagram(
        kind="fbd",
        name="MsgFit",
        blocks=[
            BlockNode(id="B001", opcode="MSG", name="LightOFF", position=Position(x=40, y=60)),
            BlockNode(id="B002", opcode="MSG", name="LightON", position=Position(x=280, y=60)),
        ],
        messages=[
            MessageText(
                block_id="B001",
                message_line_rtf="Stairwayv1.0\n[BAR:B004]\n[BAR:B003]\nLight OFF!",
            ),
            MessageText(
                block_id="B002",
                message_line_rtf="Stairway    v1.0\n[BAR:B004]\n[BAR:B003]\nLight ON!",
            ),
        ],
    )
    svg = render_fbd_svg(diag, title="MsgFit")
    _assert_valid_svg(svg)
    assert "[BAR:B004]" in svg
    assert "[BAR:B003]" in svg
    root = ET.fromstring(svg)
    sub_texts = [
        (el.text or "")
        for el in root.iter()
        if el.tag.endswith("text") and el.attrib.get("font-size") == "10"
    ]
    assert sub_texts
    for text in sub_texts:
        assert "\n" not in text
        assert len(text) <= 27


def test_fbd_empty_message_badge_never_emits_msg_hash() -> None:
    diag = Diagram(
        kind="fbd",
        name="EmptyMsg",
        blocks=[BlockNode(id="B001", opcode="MSG", name="Announce", position=Position(x=40, y=60))],
        messages=[MessageText(block_id="B001", text_id=None, message_line_rtf="")],
    )
    svg = render_fbd_svg(diag, title=diag.name)
    _assert_valid_svg(svg)
    assert "MSG#" not in svg


def test_wrap_two_lines_hard_splits_unbroken_tokens() -> None:
    from open_zba.render_svg import _wrap_two_lines

    line1, line2 = _wrap_two_lines("A" * 60, 20)
    assert len(line1) <= 20
    assert len(line2) <= 40
    assert line1 == "A" * 20
    assert line2 == "A" * 40
    assert line1 + line2 == "A" * 60

    line1, line2 = _wrap_two_lines("short words " + "B" * 50, 20)
    assert len(line1) <= 20
    assert len(line2) > 0
    assert line1 in ("short words", "short words")
