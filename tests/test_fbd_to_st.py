"""Synthetic clean-room tests for open_zba.fbd_to_st (IEC 61131-3 ST)."""

from __future__ import annotations

from open_zba.fbd_to_st import _timer_literal, export_project_st, lower_diagram_to_st
from open_zba.model import (
    BlockNode,
    ConnectionEdge,
    Diagram,
    ProjectDossier,
    TimerParam,
)


def test_tier1_boolean_negated_edges_timer_rs_ctud() -> None:
    diag = Diagram(
        kind="fbd",
        name="Tier1Demo",
        blocks=[
            BlockNode(id="I1", opcode="I", name="Start"),
            BlockNode(id="I2", opcode="I", name="Stop"),
            BlockNode(id="B001", opcode="AND", name="RunGate"),
            BlockNode(id="T1", opcode="TON", name="RunDelay"),
            BlockNode(id="Q1", opcode="Q", name="Motor"),
            BlockNode(id="RS1", opcode="RS", name="Latch"),
            BlockNode(id="Q2", opcode="Q", name="Latched"),
            BlockNode(id="CTUD1", opcode="CTUD", name="Counter", params={"on": 5, "off": 2}),
            BlockNode(id="Q3", opcode="Q", name="CountReached"),
        ],
        connections=[
            ConnectionEdge(source_block="I1", target_block="B001"),
            ConnectionEdge(source_block="I2", target_block="B001", negate=True),
            ConnectionEdge(source_block="B001", target_block="T1"),
            ConnectionEdge(source_block="T1", target_block="Q1"),
            ConnectionEdge(source_block="I1", target_block="RS1", target_pin="S"),
            ConnectionEdge(source_block="Q1", target_block="RS1", target_pin="R"),
            ConnectionEdge(source_block="RS1", target_block="Q2"),
            ConnectionEdge(source_block="I1", target_block="CTUD1", target_pin="Cnt"),
            ConnectionEdge(source_block="I2", target_block="CTUD1", target_pin="R"),
            ConnectionEdge(source_block="CTUD1", target_block="Q3"),
        ],
        timers=[TimerParam(block_id="T1", param_time="5s")],
    )
    st = lower_diagram_to_st(diag)
    assert "PROGRAM Tier1Demo" in st
    assert "VAR_INPUT" in st and "I1 : BOOL; (* Start *)" in st
    assert "I2 : BOOL; (* Stop *)" in st
    assert "B001 := I1 AND NOT (I2);" in st
    assert "T1 : TON;" in st
    assert "T1(IN := B001, PT := T#5s);" in st
    assert "Q1 := T1.Q;" in st
    assert "RS1 : RS;" in st
    assert "RS1(S := I1, R1 := Q1);" in st
    assert "Q2 := RS1.Q1;" in st
    assert "CTUD1 : CTUD;" in st
    assert "CTUD1(CU := I1, R := I2, PV := 5);" in st
    assert "Q3 := CTUD1.QU;" in st
    assert "END_PROGRAM" in st


def test_feedback_cycle_is_deterministic_and_keeps_assignments() -> None:
    diag = Diagram(
        kind="fbd",
        name="CycleDemo",
        blocks=[
            BlockNode(id="I1", opcode="I", name="Start"),
            BlockNode(id="B001", opcode="AND", name="LoopA"),
            BlockNode(id="B002", opcode="NOT", name="LoopB"),
            BlockNode(id="Q1", opcode="Q", name="OutA"),
            BlockNode(id="Q2", opcode="Q", name="OutB"),
            BlockNode(id="RS1", opcode="RS", name="Latch"),
            BlockNode(id="Q3", opcode="Q", name="LatchOut"),
        ],
        connections=[
            ConnectionEdge(source_block="I1", target_block="B001"),
            ConnectionEdge(source_block="B002", target_block="B001"),
            ConnectionEdge(source_block="B001", target_block="B002"),
            ConnectionEdge(source_block="B001", target_block="Q1"),
            ConnectionEdge(source_block="B002", target_block="Q2"),
            ConnectionEdge(source_block="I1", target_block="RS1", target_pin="S"),
            ConnectionEdge(source_block="Q3", target_block="RS1", target_pin="R", negate=True),
            ConnectionEdge(source_block="RS1", target_block="Q3"),
        ],
    )
    first = lower_diagram_to_st(diag)
    second = lower_diagram_to_st(diag)
    assert first == second
    assert "B001 := I1 AND B002;" in first
    assert "B002 := NOT (B001);" in first
    assert "Q1 := B001;" in first
    assert "Q2 := B002;" in first
    assert "Q3 := RS1.Q1;" in first
    assert "RS1(S := I1, R1 := NOT (Q3));" in first
    assert "END_PROGRAM" in first


def test_tier2_analog_and_math_blocks_use_params() -> None:
    diag = Diagram(
        kind="fbd",
        name="AnalogDemo",
        blocks=[
            BlockNode(id="AI1", opcode="AI", name="Sensor"),
            BlockNode(
                id="B001",
                opcode="AMPLIFIER",
                name="Amp",
                params={"gain": 2.5, "offset": 1.5},
            ),
            BlockNode(
                id="B002",
                opcode="AMATH",
                name="Math",
                params={"formula": "v1*2", "v1": 10},
            ),
            BlockNode(id="AQ1", opcode="AQ", name="AnalogOut"),
            BlockNode(
                id="B003",
                opcode="ATHR",
                name="Threshold",
                params={"on": 80, "off": 20},
            ),
            BlockNode(id="Q1", opcode="Q", name="AboveThreshold"),
        ],
        connections=[
            ConnectionEdge(source_block="AI1", target_block="B001"),
            ConnectionEdge(source_block="B001", target_block="B002"),
            ConnectionEdge(source_block="B002", target_block="AQ1"),
            ConnectionEdge(source_block="AI1", target_block="B003"),
            ConnectionEdge(source_block="B003", target_block="Q1"),
        ],
    )
    st = lower_diagram_to_st(diag)
    assert "AI1 : INT; (* Sensor *)" in st
    assert "B001 : INT; (* Amp; gain=2.5; offset=1.5 *)" in st
    assert "B001 := (AI1 * 2.5) + 1.5; (* gain=2.5; offset=1.5 *)" in st
    assert "B002 := v1*2;" in st
    assert "formula=v1*2" in st
    assert "AQ1 : INT; (* AnalogOut *)" in st
    assert "B003 := (AI1 >= 80);" in st
    assert "on=80; off=20" in st
    assert "Q1 : BOOL; (* AboveThreshold *)" in st


def test_tier3_clock_cams_and_unknown_opcode_fallback() -> None:
    diag = Diagram(
        kind="fbd",
        name="SpecialDemo",
        blocks=[
            BlockNode(
                id="CLK1",
                opcode="CLOCK",
                name="WeeklyShift",
                params={
                    "cam1": "Mo-Fr 08:00-17:00",
                    "cam2": "Sa 09:00-12:00",
                },
            ),
            BlockNode(id="I1", opcode="I", name="Enable"),
            BlockNode(id="B001", opcode="MYSTERY", name="VendorWidget"),
            BlockNode(id="Q1", opcode="Q", name="WidgetOut"),
        ],
        connections=[
            ConnectionEdge(source_block="CLK1", target_block="B001"),
            ConnectionEdge(source_block="I1", target_block="B001"),
            ConnectionEdge(source_block="B001", target_block="Q1"),
        ],
    )
    st = lower_diagram_to_st(diag)
    assert "CLK1 : BOOL; (* WeeklyShift; cam1=Mo-Fr 08:00-17:00; cam2=Sa 09:00-12:00 *)" in st
    assert "(* CLOCK CLK1: cam1=Mo-Fr 08:00-17:00; cam2=Sa 09:00-12:00 *)" in st
    assert "B001 : MYSTERY; (* VendorWidget *)" in st
    assert "B001(IN1 := CLK1, IN2 := I1);" in st
    assert "Q1 := B001.Q;" in st
    assert "JSerObject(" not in st


def test_native_kop_rail_contacts_and_coil() -> None:
    diag = Diagram(
        kind="kop",
        name="KopDemo",
        blocks=[
            BlockNode(id="B000", opcode="POWER_RAIL", name="L+"),
            BlockNode(id="B001", opcode="CONTACT", name="I1"),
            BlockNode(id="B002", opcode="NC_CONTACT", name="I2"),
            BlockNode(id="Q1", opcode="COIL", name="Q1"),
        ],
        connections=[
            ConnectionEdge(source_block="B000", target_block="B001"),
            ConnectionEdge(source_block="B001", target_block="B002"),
            ConnectionEdge(source_block="B002", target_block="Q1"),
        ],
    )
    st = lower_diagram_to_st(diag)
    assert "PROGRAM KopDemo" in st
    assert "I1 : BOOL;" in st
    assert "I2 : BOOL;" in st
    assert "Q1 : BOOL;" in st
    assert "Q1 := I1 AND NOT (I2);" in st
    assert "POWER_RAIL" not in st
    assert "END_PROGRAM" in st


def test_lma_udf_lowers_to_function_block() -> None:
    diag = Diagram(
        kind="fbd",
        name="GateUDF (v1.0 IN:2 OUT:1)",
        blocks=[
            BlockNode(id="IN1", opcode="UDF_IN", name="A"),
            BlockNode(id="IN2", opcode="UDF_IN", name="B"),
            BlockNode(id="B001", opcode="AND", name="Gate"),
            BlockNode(id="OUT1", opcode="UDF_OUT", name="Y"),
        ],
        connections=[
            ConnectionEdge(source_block="IN1", target_block="B001"),
            ConnectionEdge(source_block="IN2", target_block="B001"),
            ConnectionEdge(source_block="B001", target_block="OUT1"),
        ],
    )
    st = lower_diagram_to_st(diag)
    assert "FUNCTION_BLOCK GateUDF" in st
    assert "PROGRAM" not in st
    assert "IN1 : BOOL; (* A *)" in st
    assert "IN2 : BOOL; (* B *)" in st
    assert "OUT1 : BOOL; (* Y *)" in st
    assert "B001 := IN1 AND IN2;" in st
    assert "OUT1 := B001;" in st
    assert "END_FUNCTION_BLOCK" in st


def test_constants_and_empty_diagram() -> None:
    const_diag = Diagram(
        kind="fbd",
        name="ConstDemo",
        blocks=[
            BlockNode(id="B000", opcode="HI"),
            BlockNode(id="B001", opcode="LO"),
            BlockNode(id="B002", opcode="OR"),
            BlockNode(id="Q1", opcode="Q"),
        ],
        connections=[
            ConnectionEdge(source_block="B000", target_block="B002"),
            ConnectionEdge(source_block="B001", target_block="B002"),
            ConnectionEdge(source_block="B002", target_block="Q1"),
        ],
    )
    const_st = lower_diagram_to_st(const_diag)
    assert "B002 := TRUE OR FALSE;" in const_st
    assert "Q1 := B002;" in const_st

    empty = lower_diagram_to_st(Diagram(kind="fbd", name="EmptyDemo"))
    assert "PROGRAM EmptyDemo" in empty
    assert "(* Empty diagram" in empty
    assert "END_PROGRAM" in empty

    unnamed = lower_diagram_to_st(Diagram())
    assert "PROGRAM EmptyProgram" in unnamed
    assert "END_PROGRAM" in unnamed


def test_export_project_st_contains_headers_and_all_diagrams() -> None:
    main_diag = Diagram(
        kind="fbd",
        name="MainLogic",
        blocks=[
            BlockNode(id="I1", opcode="I", name="Run"),
            BlockNode(id="Q1", opcode="Q", name="Out"),
        ],
        connections=[ConnectionEdge(source_block="I1", target_block="Q1")],
    )
    udf_diag = Diagram(
        kind="fbd",
        name="GateUDF",
        blocks=[
            BlockNode(id="IN1", opcode="UDF_IN"),
            BlockNode(id="OUT1", opcode="UDF_OUT"),
        ],
        connections=[ConnectionEdge(source_block="IN1", target_block="OUT1")],
    )
    project = ProjectDossier(
        path="synthetic_project.lsc",
        format_id="lsc",
        hardware="Logo8",
        diagrams=[main_diag, udf_diag],
    )
    exported = export_project_st(project)
    assert exported == export_project_st(project)
    assert exported.endswith("\n")
    assert "(* File: synthetic_project.lsc *)" in exported
    assert "(* Diagram 1 of 2: MainLogic *)" in exported
    assert "(* Diagram 2 of 2: GateUDF *)" in exported
    assert "PROGRAM MainLogic" in exported
    assert "FUNCTION_BLOCK GateUDF" in exported
    assert "Q1 := I1;" in exported
    assert "OUT1 := IN1;" in exported

    empty_project = ProjectDossier(path="empty.lnp", format_id="lnp")
    empty_export = export_project_st(empty_project)
    assert "(* No diagrams found in project *)" in empty_export


def test_numeric_lma_pins_map_to_defaults_without_bogus_in() -> None:
    diag = Diagram(
        kind="fbd",
        name="NumericPinUDF",
        blocks=[
            BlockNode(id="IN1", opcode="UDF_IN", name="Start"),
            BlockNode(id="IN2", opcode="UDF_IN", name="Preset"),
            BlockNode(id="T001", opcode="TON", name="Delay0"),
            BlockNode(id="T002", opcode="TON", name="Delay1"),
            BlockNode(id="OUT1", opcode="UDF_OUT", name="Done"),
        ],
        connections=[
            ConnectionEdge(source_block="IN1", target_block="T001", target_pin="0"),
            ConnectionEdge(source_block="IN1", target_block="T002", target_pin="1"),
            ConnectionEdge(source_block="T001", target_block="OUT1"),
        ],
        timers=[TimerParam(block_id="T001", param_time="2s")],
    )
    st = lower_diagram_to_st(diag)
    assert "FUNCTION_BLOCK NumericPinUDF" in st
    assert "T001(IN := IN1, PT := T#2s);" in st
    assert "T001(IN := FALSE" not in st
    assert "T002(IN := FALSE, PT := IN1);" in st
    assert "V_0" not in st
    assert "V_1" not in st
    assert "OUT1 := T001.Q;" in st


def test_kop_contacts_referencing_fb_instances() -> None:
    diag = Diagram(
        kind="kop",
        name="KopTimerContact",
        blocks=[
            BlockNode(id="I1", opcode="I", name="Start"),
            BlockNode(id="T1", opcode="TON", name="Delay"),
            BlockNode(id="C2", opcode="CTUD", name="Counter", params={"on": 4}),
            BlockNode(id="B000", opcode="POWER_RAIL", name="L+"),
            BlockNode(id="B001", opcode="CONTACT", name="T1"),
            BlockNode(id="B002", opcode="NC_CONTACT", name="C2"),
            BlockNode(id="Q1", opcode="COIL", name="Q1"),
        ],
        connections=[
            ConnectionEdge(source_block="I1", target_block="T1", target_pin="IN"),
            ConnectionEdge(source_block="I1", target_block="C2", target_pin="Cnt"),
            ConnectionEdge(source_block="B000", target_block="B001"),
            ConnectionEdge(source_block="B001", target_block="B002"),
            ConnectionEdge(source_block="B002", target_block="Q1"),
        ],
        timers=[TimerParam(block_id="T1", param_time="3s")],
    )
    st = lower_diagram_to_st(diag)
    assert "T1 : TON;" in st
    assert "C2 : CTUD;" in st
    assert "T1 : BOOL" not in st
    assert "C2 : BOOL" not in st
    assert "T1_2" not in st
    assert "C2_2" not in st
    assert "T1(IN := I1, PT := T#3s);" in st
    assert "C2(CU := I1, PV := 4);" in st
    assert "Q1 := T1.Q AND NOT (C2.QU);" in st


def test_timer_literal_normalizes_colon_and_preserves_iec_time() -> None:
    cases = {
        "00:05": "T#5s",
        "01:30": "T#1m30s",
        "00:00": "T#0s",
        "01:02:03": "T#1h2m3s",
        "2.0s": "T#2.0s",
        "T#2.0s": "T#2.0s",
        "500ms": "T#500ms",
        "T#500ms": "T#500ms",
        "T#00:05": "T#5s",
        "T1.Q": "T#0s",
        "ref(B001)": "T#0s",
    }
    for raw, expected in cases.items():
        assert _timer_literal(raw) == expected


def test_timer_literal_used_in_lowered_st() -> None:
    diag = Diagram(
        kind="fbd",
        name="TimerLiteralDemo",
        blocks=[
            BlockNode(id="I1", opcode="I", name="Start"),
            BlockNode(id="T1", opcode="TON", name="Delay"),
            BlockNode(id="T2", opcode="TON", name="PrefixedDelay"),
            BlockNode(id="Q1", opcode="Q", name="Done"),
        ],
        connections=[
            ConnectionEdge(source_block="I1", target_block="T1"),
            ConnectionEdge(source_block="I1", target_block="T2"),
            ConnectionEdge(source_block="T1", target_block="Q1"),
        ],
        timers=[
            TimerParam(block_id="T1", param_time="01:30"),
            TimerParam(block_id="T2", param_time="T#00:05"),
        ],
    )
    st = lower_diagram_to_st(diag)
    assert "T1(IN := I1, PT := T#1m30s);" in st
    assert "T2(IN := I1, PT := T#5s);" in st
    assert "T#01:30" not in st
    assert "T#00:05" not in st


def test_combine_deduplicates_repeated_expressions_in_order() -> None:
    diag = Diagram(
        kind="fbd",
        name="DedupeDemo",
        blocks=[
            BlockNode(id="I1", opcode="I", name="A"),
            BlockNode(id="I2", opcode="I", name="B"),
            BlockNode(id="B001", opcode="AND"),
            BlockNode(id="Q1", opcode="Q"),
        ],
        connections=[
            ConnectionEdge(source_block="I1", target_block="B001", target_pin="0"),
            ConnectionEdge(source_block="I1", target_block="B001", target_pin="1"),
            ConnectionEdge(source_block="I2", target_block="B001", target_pin="2"),
            ConnectionEdge(source_block="B001", target_block="Q1"),
        ],
    )
    st = lower_diagram_to_st(diag)
    assert "B001 := I1 AND I2;" in st
    assert "I1 AND I1" not in st


def test_var_sections_use_natural_numeric_sorting() -> None:
    diag = Diagram(
        kind="fbd",
        name="NaturalSortDemo",
        blocks=[
            BlockNode(id="I10", opcode="I"),
            BlockNode(id="I2", opcode="I"),
            BlockNode(id="I1", opcode="I"),
            BlockNode(id="Q10", opcode="Q"),
            BlockNode(id="Q2", opcode="Q"),
            BlockNode(id="Q1", opcode="Q"),
        ],
    )
    st = lower_diagram_to_st(diag)
    assert st.index("I1 : BOOL;") < st.index("I2 : BOOL;") < st.index("I10 : BOOL;")
    assert st.index("Q1 : BOOL;") < st.index("Q2 : BOOL;") < st.index("Q10 : BOOL;")


def test_edge_blocks_lower_to_r_trig_f_trig_in_st() -> None:
    """AND_EDGE / NAND_EDGE lower to R_TRIG / F_TRIG instances with CLK := ... in ST."""
    diag = Diagram(
        kind="fbd",
        name="EdgeStDemo",
        blocks=[
            BlockNode(id="I1", opcode="I"),
            BlockNode(id="I2", opcode="I"),
            BlockNode(id="B001", opcode="AND_EDGE"),
            BlockNode(id="B002", opcode="NAND_EDGE"),
            BlockNode(id="Q1", opcode="Q"),
            BlockNode(id="Q2", opcode="Q"),
        ],
        connections=[
            ConnectionEdge(source_block="I1", target_block="B001"),
            ConnectionEdge(source_block="I2", target_block="B001"),
            ConnectionEdge(source_block="I1", target_block="B002"),
            ConnectionEdge(source_block="B001", target_block="Q1"),
            ConnectionEdge(source_block="B002", target_block="Q2"),
        ],
    )
    st = lower_diagram_to_st(diag)
    assert ": R_TRIG;" in st
    assert ": F_TRIG;" in st
    assert "CLK := I1 AND I2" in st
    assert "CLK := NOT (I1)" in st


def test_new_lsc_and_lma_opcodes_and_param_decoders() -> None:
    """Verify new _OPCODE_MAP, _LMA_OPCODE_MAP, and _decode_block_params classes."""
    from open_zba.javaser import JSerObject
    from open_zba.parser_lma import _lma_block_id, _lma_opcode
    from open_zba.parser_lsc import _OPCODE_MAP, _decode_block_params

    for cls_name, expected in [
        ("TriggerBlock", "FREQ"),
        ("RandomBlock", "RAND"),
        ("AnalogNetworkNodeBlock", "NAI"),
        ("NetworkNodeBlock", "NI"),
        ("RampControlBlock", "ARAMP"),
        ("SOutputBlock", "NQ"),
        ("StairsSwitchBlock", "STAIR"),
        ("ClockBlock", "CLOCK"),
        ("ShiftRegisterInputBlock", "SHREG"),
        ("DeputyBlock", "DEPUTY"),
    ]:
        assert _OPCODE_MAP[cls_name] == expected

    assert _lma_opcode("44") == "FREQ"
    assert _lma_opcode("16777344") == "M"
    assert _lma_opcode("16777664") == "X"
    assert _lma_block_id("16777344", "3") == "M3"
    assert _lma_block_id("16777664", "2") == "X2"

    msg_param = JSerObject(
        class_name="DE.siemens.ad.logo.model.MessageParameter",
        fields={"fMsgID": 5, "fPriority": 1, "fReceipt": True},
    )
    net_param = JSerObject(
        class_name="DE.siemens.ad.logo.model.NetworkNodeParameter",
        fields={"fBlock": "NI1", "fBit": 2, "fVMAddress": 10, "fIPAddress": "192.168.0.10"},
    )
    msg_blk = JSerObject(class_name="DE.siemens.ad.logo.model.MessageBlock", fields={"fParameter": msg_param})
    net_blk = JSerObject(class_name="DE.siemens.ad.logo.model.NetworkNodeBlock", fields={"fParameter": net_param})

    m_out, _ = _decode_block_params(msg_blk)
    assert m_out == {"msg": 5, "prio": 1, "ack": True}
    n_out, _ = _decode_block_params(net_blk)
    assert n_out == {"block": "NI1", "bit": 2, "vm_address": 10}
    assert "192.168.0.10" not in str(n_out)
