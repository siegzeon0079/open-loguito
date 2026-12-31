"""Synthetic clean-room tests for open_zba.parser_lsc and JavaSer v5."""

from __future__ import annotations

import struct

import pytest

from open_zba.javaser import (
    BASE_WIRE_HANDLE,
    SC_SERIALIZABLE,
    TC_BLOCKDATA,
    TC_CLASSDESC,
    TC_ENDBLOCKDATA,
    TC_NULL,
    TC_OBJECT,
    TC_REFERENCE,
    TC_STRING,
)
from open_zba.limits import LimitExceededError
from open_zba.parser_lsc import parse_lsc_bytes


def _u(s: str) -> bytes:
    raw = s.encode("utf-8")
    return struct.pack(">H", len(raw)) + raw


def _jstr(s: str) -> bytes:
    return bytes([TC_STRING]) + _u(s)


def _classdesc(name: str, fields: list[tuple[str, str]], flags: int = SC_SERIALIZABLE) -> bytes:
    out = bytearray()
    out.append(TC_CLASSDESC)
    out.extend(_u(name))
    out.extend(struct.pack(">qB", 1, flags))
    out.extend(struct.pack(">H", len(fields)))
    for tc, fname in fields:
        out.extend(tc.encode("ascii"))
        out.extend(_u(fname))
        if tc == "L":
            out.extend(_jstr("Ljava/lang/Object;"))
    out.append(TC_ENDBLOCKDATA)
    out.append(TC_NULL)  # no superclass
    return bytes(out)


def _blockdata16(major: int, minor: int, zoom: int, fig_count: int) -> bytes:
    return bytes([TC_BLOCKDATA, 16]) + struct.pack(">4i", major, minor, zoom, fig_count)


def test_parse_encrypted_v84_returns_metadata_only_oa004() -> None:
    data = b"\x77\x71" + struct.pack(">2i", 8, 4) + b"\x00" * 160
    dossier = parse_lsc_bytes(data, path="protected.lsc")
    assert dossier.format_id == "lsc"
    assert dossier.metadata_only is True
    assert dossier.version.major == 8
    assert dossier.version.minor == 4
    assert len(dossier.diagnostics) == 1
    assert dossier.diagnostics[0].code == "OA004"


def test_parse_synthetic_cleartext_lsc_with_redaction() -> None:
    header = _blockdata16(8, 3, 100, 1)
    # EmailSetting object with non-empty password -> must redact to "<set>"
    email_obj = (
        bytes([TC_OBJECT])
        + _classdesc("EmailSetting", [("L", "password")])
        + _jstr("TopSecretPass")
    )
    # DrawingProperties with empty password -> must redact to "<none>"
    props_obj = (
        bytes([TC_OBJECT])
        + _classdesc("DrawingProperties", [("L", "fPassword"), ("L", "author")])
        + _jstr("")
        + _jstr("engineer")
    )
    # LogoDrawing root
    root_obj = (
        bytes([TC_OBJECT])
        + _classdesc("LogoDrawing", [("L", "fHardware")])
        + _jstr("LOGO!8.3")
    )
    stream = header + email_obj + props_obj + root_obj
    dossier = parse_lsc_bytes(stream, path="demo.lsc")

    assert dossier.format_id == "lsc"
    assert dossier.metadata_only is False
    assert dossier.version.major == 8
    assert dossier.version.minor == 3
    assert dossier.version.zoom_percent == 100
    assert dossier.version.figure_count == 1
    assert dossier.hardware == "LOGO!8.3"

    out = dossier.to_dict()
    assert out["settings"]["EmailSetting.password"] == "<set>"
    assert out["settings"]["DrawingProperties.fPassword"] == "<none>"
    assert "TopSecretPass" not in str(out)


def _build_nested_chain_lsc(depth: int) -> bytes:
    """Build a synthetic cleartext .lsc with a linked-list object chain of ``depth`` nodes."""
    out = bytearray(_blockdata16(8, 3, 100, 0))
    # First object defines class Node(next: Object) -> handle 0 = classdesc, handle 1 = field type, handle 2 = obj0
    out.append(TC_OBJECT)
    out.extend(_classdesc("Node", [("L", "next")]))
    classdesc_ref = bytes([TC_REFERENCE]) + struct.pack(">i", BASE_WIRE_HANDLE)
    for _ in range(depth - 1):
        out.append(TC_OBJECT)
        out.extend(classdesc_ref)
    out.append(TC_NULL)
    return bytes(out)


def test_deeply_nested_graph_parses_without_recursion_error() -> None:
    stream = _build_nested_chain_lsc(450)
    dossier = parse_lsc_bytes(stream, path="deep.lsc")
    assert dossier.format_id == "lsc"
    assert dossier.to_dict()["format_id"] == "lsc"


def test_deeply_nested_graph_exceeding_bound_raises_limit_error() -> None:
    stream = _build_nested_chain_lsc(600)
    with pytest.raises(LimitExceededError, match="recursion depth"):
        parse_lsc_bytes(stream, path="too_deep.lsc")


def test_real_siemens_blockfigure_and_fblock_extraction() -> None:
    """Verify BlockFigure.fBlock opcode, ID, name, comment, position, and fInConnectors wire extraction."""
    header = _blockdata16(8, 3, 100, 2)
    # Use TC_CLASSDESC + TC_OBJECT for a minimal synthetic AndBlock -> OnDelayBlock pair
    from open_zba.javaser import JSerObject
    from open_zba.parser_lsc import (
        _extract_comment_from_figure,
        _extract_position,
        _format_block_id,
        _opcode_for_block_class,
    )

    and_block = JSerObject(
        class_name="DE.siemens.ad.logo.model.block.AndBlock",
        fields={
            "fBlockNumberPrefix": "B",
            "fBlockNumber": 1,
            "fUserDefinedName": "StartGate",
        },
    )
    ton_block = JSerObject(
        class_name="DE.siemens.ad.logo.model.block.OnDelayBlock",
        fields={
            "fBlockNumberPrefix": "B",
            "fBlockNumber": 2,
            "fUserDefinedName": "RunDelay",
        },
    )
    rect = JSerObject(class_name="java.awt.Rectangle", fields={"x": 140, "y": 220, "width": 0, "height": 0})
    comment_fig = JSerObject(
        class_name="DE.siemens.ad.pdraw.figures.CommentTextFigure",
        fields={"fWholeText": "Pump start delay", "fLineText": "Pump start delay"},
    )
    bf = JSerObject(
        class_name="DE.siemens.ad.pdraw.figures.BlockFigure",
        fields={
            "fBlock": ton_block,
            "fDisplayBox": rect,
            "fCommentFigure": comment_fig,
        },
    )
    assert _opcode_for_block_class(and_block.class_name) == "AND"
    assert _opcode_for_block_class(ton_block.class_name) == "TON"
    assert _format_block_id(and_block) == "B001"
    assert _format_block_id(ton_block) == "B002"
    pos = _extract_position(bf)
    assert pos is not None and (pos.x, pos.y) == (140, 220)
    assert _extract_comment_from_figure(bf) == "Pump start delay"

    # Full stream test via JavaSer wire bytes: verify BlockFigure.fBlock produces real opcode/name
    and_obj_bytes = (
        bytes([TC_OBJECT])
        + _classdesc(
            "DE.siemens.ad.logo.model.block.AndBlock",
            [("L", "fBlockNumberPrefix"), ("I", "fBlockNumber"), ("L", "fUserDefinedName")],
        )
        + _jstr("B")
        + struct.pack(">i", 7)
        + _jstr("Permissive")
    )
    bf_bytes = (
        bytes([TC_OBJECT])
        + _classdesc("DE.siemens.ad.pdraw.figures.BlockFigure", [("L", "fBlock")])
        + and_obj_bytes
    )
    dossier = parse_lsc_bytes(header + bf_bytes, path="real_shape.lsc")
    assert len(dossier.diagrams) == 1
    blocks = dossier.diagrams[0].blocks
    assert len(blocks) == 1
    assert blocks[0].id == "B007"
    assert blocks[0].opcode == "AND"
    assert blocks[0].name == "Permissive"
    assert blocks[0].opcode != "BLK"


def test_opcode_normalization_all_12_aliases() -> None:
    from open_zba.parser_lsc import _opcode_for_block_class

    cases = {
        "DE.siemens.ad.logo.model.block.AnalogTriggerBlock": "ATHR",
        "DE.siemens.ad.logo.model.block.WipingRelayPECBlock": "WIPE",
        "DE.siemens.ad.logo.model.block.TDFunctionKeyBlock": "TD_KEY",
        "DE.siemens.ad.logo.model.block.KeyInputBlock": "KEY",
        "DE.siemens.ad.logo.model.block.ShiftRegisterBlock": "SHREG",
        "DE.siemens.ad.logo.model.block.AnalogMathsBlock": "AMATH",
        "DE.siemens.ad.logo.model.block.AsymPulseGeneratorBlock": "APULSE",
        "DE.siemens.ad.logo.model.block.PecAndBlock": "AND_EDGE",
        "DE.siemens.ad.logo.model.block.PecNandBlock": "NAND_EDGE",
        "DE.siemens.ad.logo.model.block.AnalogMarkerBlock": "AM",
        "DE.siemens.ad.kop.model.block.AnalogCoilBlock": "ANALOG_COIL",
        "DE.siemens.ad.kop.model.block.AnalogContactBlock": "ANALOG_CONTACT",
    }
    for cname, expected in cases.items():
        assert _opcode_for_block_class(cname) == expected


def test_decode_counter_amplifier_pi_and_athr_params() -> None:
    from open_zba.javaser import JSerObject
    from open_zba.parser_lsc import _decode_block_params

    def int_ref(v: int) -> JSerObject:
        return JSerObject(
            class_name="DE.siemens.ad.logo.model.IntegerOrBlockReference",
            fields={
                "fIntValueProperties": JSerObject(
                    class_name="DE.siemens.ad.logo.model.IntValueProperties",
                    fields={"currentValue": v},
                ),
                "fReferenceItem": None,
            },
        )

    def meas(gain: int, offset: int, sensor: str = "Sensor0to10V") -> JSerObject:
        return JSerObject(
            class_name="DE.siemens.ad.logo.model.Measurement",
            fields={
                "fGain": gain,
                "fOffset": offset,
                "fSensor": JSerObject(
                    class_name=f"DE.siemens.ad.logo.model.Measurement${sensor}",
                    fields={},
                ),
            },
        )

    # Counter attached via fInConnectors[0].fParameter
    cnt_param = JSerObject(
        class_name="DE.siemens.ad.logo.model.CounterParameter",
        fields={"fOn": int_ref(5), "fOff": int_ref(2), "fStartValue": 0},
    )
    cnt_blk = JSerObject(
        class_name="DE.siemens.ad.logo.model.block.CounterBlock",
        fields={"fInConnectors": [JSerObject(class_name="Conn", fields={"fParameter": cnt_param})]},
    )
    p, _ = _decode_block_params(cnt_blk)
    assert p == {"on": 5, "off": 2, "start": 0}

    # Amplifier
    amp_param = JSerObject(
        class_name="DE.siemens.ad.logo.model.AmplifierParameter",
        fields={"fMeasurement": meas(150, -50, "SensorPT100")},
    )
    amp_blk = JSerObject(
        class_name="DE.siemens.ad.logo.model.block.AmplifierBlock",
        fields={"fInConnectors": [JSerObject(class_name="Conn", fields={"fParameter": amp_param})]},
    )
    p, _ = _decode_block_params(amp_blk)
    assert p == {"gain": 1.5, "offset": -50, "sensor": "PT100"}

    # PI controller
    pi_param = JSerObject(
        class_name="DE.siemens.ad.logo.model.PIDParameter",
        fields={
            "fSetpoint": int_ref(42),
            "fLoopGain": JSerObject(
                class_name="DE.siemens.ad.logo.model.DoubleValueProperties",
                fields={"currentValue": 0.5},
            ),
            "fIntegralTimer": JSerObject(
                class_name="DE.siemens.ad.logo.model.Timer",
                fields={
                    "fParamTime": JSerObject(
                        class_name="DE.siemens.ad.logo.model.TimeUnit",
                        fields={"fTime": 10000},
                    )
                },
            ),
            "fMeasurement": meas(100, 0),
        },
    )
    pi_blk = JSerObject(
        class_name="DE.siemens.ad.logo.model.block.PIDBlock",
        fields={"fInConnectors": [JSerObject(class_name="Conn", fields={"fParameter": pi_param})]},
    )
    p, _ = _decode_block_params(pi_blk)
    assert p == {"sp": 42, "kc": 0.5, "ti": "10.0s", "gain": 1.0, "offset": 0}

    # Analog Trigger
    athr_param = JSerObject(
        class_name="DE.siemens.ad.logo.model.AnalogTriggerParameter",
        fields={"fOnTrigger": int_ref(600), "fOffTrigger": int_ref(400), "fMeasurement": meas(100, 0)},
    )
    athr_blk = JSerObject(
        class_name="DE.siemens.ad.logo.model.block.AnalogTriggerBlock",
        fields={"fInConnectors": [JSerObject(class_name="Conn", fields={"fParameter": athr_param})]},
    )
    p, _ = _decode_block_params(athr_blk)
    assert p == {"on": 600, "off": 400, "gain": 1.0, "offset": 0}


def test_decode_hours_counter_uses_serialized_field_names_and_timer_units() -> None:
    from open_zba.javaser import JSerObject
    from open_zba.parser_lsc import _decode_block_params

    def timer(milliseconds: int) -> JSerObject:
        return JSerObject(
            class_name="DE.siemens.ad.logo.model.Timer",
            fields={
                "fParamTime": JSerObject(
                    class_name="DE.siemens.ad.logo.model.Hours",
                    fields={"fTime": milliseconds},
                )
            },
        )

    parameter = JSerObject(
        class_name="DE.siemens.ad.logo.model.HoursCounterParameter",
        fields={
            "fMaintenanceInterval": 0,
            "fOperatingTime": 12,
            "fOperatingTimeStart": 0,
            "fMI_Timer": timer(180000),
            "fOT_StartTimer": timer(0),
        },
    )
    block = JSerObject(
        class_name="DE.siemens.ad.logo.model.block.HoursCounterBlock",
        fields={"fParameter": parameter},
    )
    params, _ = _decode_block_params(block)
    assert params == {"maint": "00:03", "operating": 12, "start": "00:00"}


def test_decode_clock_parameter_cam_schedules() -> None:
    from open_zba.javaser import JSerObject
    from open_zba.parser_lsc import _decode_block_params

    cam1 = JSerObject(
        class_name="DE.siemens.ad.logo.model.CamParameter",
        fields={
            "fCurrentMode": 7,
            "fAvailableModes": [
                JSerObject(class_name=f"Mode{i}", fields={"fAbbreviation": "Mo..Fr" if i == 7 else ""})
                for i in range(12)
            ],
            "fOnTimeInactive": False,
            "fOffTimeInactive": False,
            "fOnTime": JSerObject(class_name="ClockHours", fields={"fInactive": False, "fTime": 8 * 3600 * 1000}),
            "fOffTime": JSerObject(class_name="ClockHours", fields={"fInactive": False, "fTime": (8 * 60 + 1) * 60 * 1000}),
        },
    )
    clock_param = JSerObject(
        class_name="DE.siemens.ad.logo.model.ClockParameter",
        fields={"fCam": [cam1]},
    )
    clk_blk = JSerObject(
        class_name="DE.siemens.ad.logo.model.block.ClockBlock",
        fields={"fClockParameter": clock_param},
    )
    p, _ = _decode_block_params(clk_blk)
    assert p == {"cam1": "Mo-Fr 08:00-08:01"}


def test_decode_stairs_switch_parameter_timer_and_warning_fields() -> None:
    from open_zba.javaser import JSerObject
    from open_zba.parser_lsc import _decode_block_params

    def timer_preset(ms: int) -> JSerObject:
        return JSerObject(
            class_name="DE.siemens.ad.logo.model.Timer",
            fields={
                "fParamTime": JSerObject(
                    class_name="DE.siemens.ad.logo.model.TimeUnit",
                    fields={"fTime": ms},
                )
            },
        )

    param = JSerObject(
        class_name="DE.siemens.ad.logo.model.StairsSwitchParameter",
        fields={
            "fTimer": timer_preset(20000),
            "fTimerToWarning": timer_preset(5000),
            "fWarningTimer": timer_preset(200),
        },
    )
    blk = JSerObject(
        class_name="DE.siemens.ad.logo.model.block.StairsSwitchBlock",
        fields={"fInConnectors": [JSerObject(class_name="Conn", fields={"fParameter": param})]},
    )
    decoded, raw = _decode_block_params(blk)
    assert decoded == {"time": "20.0s", "warn_at": "5.0s", "warn_time": "0.20s"}
    assert raw is param

    # Legacy/compatibility field names must still decode without overriding real keys.
    legacy_param = JSerObject(
        class_name="DE.siemens.ad.logo.model.StairsSwitchParameter",
        fields={
            "fTimer": timer_preset(1000),
            "fWarnAt": timer_preset(300),
            "fWarnTime": timer_preset(100),
        },
    )
    legacy_blk = JSerObject(
        class_name="DE.siemens.ad.logo.model.block.StairsSwitchBlock",
        fields={"fInConnectors": [JSerObject(class_name="Conn", fields={"fParameter": legacy_param})]},
    )
    legacy_decoded, _ = _decode_block_params(legacy_blk)
    assert legacy_decoded == {"time": "1.0s", "warn_at": "0.30s", "warn_time": "0.10s"}

    # Disabled warning timers (0.0s) must not shadow a populated legacy fallback.
    disabled_param = JSerObject(
        class_name="DE.siemens.ad.logo.model.StairsSwitchParameter",
        fields={
            "fTimer": timer_preset(10000),
            "fTimerToWarning": timer_preset(0),
            "fWarnAt": timer_preset(3000),
            "fWarningTimer": timer_preset(0),
            "fWarnTime": timer_preset(100),
        },
    )
    disabled_blk = JSerObject(
        class_name="DE.siemens.ad.logo.model.block.StairsSwitchBlock",
        fields={"fInConnectors": [JSerObject(class_name="Conn", fields={"fParameter": disabled_param})]},
    )
    disabled_decoded, _ = _decode_block_params(disabled_blk)
    assert disabled_decoded == {"time": "10.0s", "warn_at": "3.0s", "warn_time": "0.10s"}


def test_mark_nested_sub_timers_seen_for_pi_apulse_wipe_and_udf_children() -> None:
    from open_zba.javaser import JSerObject
    from open_zba.parser_lsc import _mark_nested_timers_seen

    def timer(ms: int) -> JSerObject:
        return JSerObject(
            class_name="DE.siemens.ad.logo.model.Timer",
            fields={
                "fParamTime": JSerObject(
                    class_name="DE.siemens.ad.logo.model.TimeUnit",
                    fields={"fTime": ms},
                )
            },
        )

    pi_timer = timer(1000)
    ap_timer = timer(2000)
    wipe_timer = timer(3000)
    udf_child_timer = timer(4000)
    root = JSerObject(
        class_name="DE.siemens.ad.logo.model.block.UDFBlock",
        fields={
            "fParameter": JSerObject(
                class_name="DE.siemens.ad.logo.model.PIDParameter",
                fields={"fIntegralTimer": pi_timer, "fSampleTimer": ap_timer},
            ),
            "fBreakTimer": wipe_timer,
            "children": [
                JSerObject(
                    class_name="DE.siemens.ad.logo.model.block.OnDelayBlock",
                    fields={
                        "fInConnectors": [
                            JSerObject(
                                class_name="Conn",
                                fields={
                                    "fParameter": JSerObject(
                                        class_name="DE.siemens.ad.logo.model.OnDelayParameter",
                                        fields={"fTimer": udf_child_timer},
                                    )
                                },
                            )
                        ]
                    },
                )
            ],
        },
    )
    seen: set[int] = set()
    _mark_nested_timers_seen(root, seen)
    assert {id(pi_timer), id(ap_timer), id(wipe_timer), id(udf_child_timer)} <= seen
