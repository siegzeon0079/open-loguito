"""Clean-room parser for Siemens LOGO!Soft Comfort ``.lsc`` / ``.lld`` binary files."""

from __future__ import annotations

import struct
from pathlib import Path
from typing import Any

from open_zba.detector import OA004_PROTECTED_MESSAGE, extract_extended_header
from open_zba.diagnostics import make_oa004
from open_zba.javaser import JavaSerReader, JSerObject, parse_lsc_header_block
from open_zba.model import (
    BlockNode,
    CommentNote,
    ConnectionEdge,
    CounterParam,
    Diagram,
    DrawingHistoryEntry,
    MessageText,
    PidParam,
    Position,
    ProjectDossier,
    TimerParam,
    VersionInfo,
    VmMapping,
)
from open_zba.redact import redact_secret

MAGIC_CLEARTEXT_LSC = b"\x77\x10"
MAGIC_ENCRYPTED_LSC = b"\x77\x71"
ENCRYPTED_HEADER_OFFSET = 119

_OPCODE_MAP: dict[str, str] = {
    "AndBlock": "AND",
    "AndEdgeBlock": "AND&",
    "OrBlock": "OR",
    "XorBlock": "XOR",
    "NotBlock": "NOT",
    "NandBlock": "NAND",
    "NandEdgeBlock": "NAND&",
    "NorBlock": "NOR",
    "LatchingRelayBlock": "RS",
    "RsBlock": "RS",
    "PulseRelayBlock": "PULSE",
    "OnDelayBlock": "TON",
    "OffDelayBlock": "TOF",
    "OnOffDelayBlock": "TON/TOF",
    "RetentiveOnDelayBlock": "TONR",
    "WipingRelayBlock": "TP",
    "EdgeTriggeredWipingRelayBlock": "TP",
    "CounterBlock": "CTUD",
    "UpDownCounterBlock": "CTUD",
    "HoursCounterBlock": "HOURS",
    "ThresholdTriggerBlock": "FREQ",
    "AnalogMuxBlock": "AMUX",
    "AnalogComparatorBlock": "ACMP",
    "AnalogAmplifierBlock": "AAMP",
    "AnalogRampBlock": "ARAMP",
    "AnalogThresholdTriggerBlock": "ATHR",
    "AnalogWatchdogBlock": "AWDG",
    "AnalogFilterBlock": "AFILT",
    "AnalogMathBlock": "MATH",
    "ArithmetikBlock": "MATH",
    "MaxMinBlock": "MAX/MIN",
    "AverageValueBlock": "AVG",
    "PiControllerBlock": "PI",
    "PIControllerBlock": "PI",
    "PIDBlock": "PI",
    "PwmBlock": "PWM",
    "MessageBlock": "MSG",
    "MessageTextBlock": "MSG",
    "InputBlock": "I",
    "OutputBlock": "Q",
    "MarkerBlock": "M",
    "AnalogInputBlock": "AI",
    "AnalogOutputBlock": "AQ",
    "AnalogMarkerBlock": "AM",
    "NetworkInputBlock": "NI",
    "NetworkOutputBlock": "NQ",
    "NetworkAnalogInputBlock": "NAI",
    "NetworkAnalogOutputBlock": "NAQ",
    "HighBlock": "HI",
    "LowBlock": "LO",
    "VirtualOutputBlock": "X",
    "AsyncPulseGeneratorBlock": "APULSE",
    "SymmetricalPulseGeneratorBlock": "SPULSE",
    "WeeklyTimerBlock": "WTIM",
    "YearlyTimerBlock": "YTIM",
    "AstronomicalClockBlock": "ASTRO",
    "ShiftRegisterBlock": "SHF",
    "SoftkeyBlock": "KEY",
    "CursorKeyBlock": "CKEY",
    "StopWatchBlock": "STOPW",
    "DataLogBlock": "DLOG",
    "FloatToIntegerBlock": "F2I",
    "IntegerToFloatBlock": "I2F",
    "UdfBlock": "UDF",
    "UDFBlock": "UDF",
    "LeftPowerRailBlock": "POWER_RAIL",
    "ContactBlock": "CONTACT",
    "NegativContactBlock": "NC_CONTACT",
    "CoilBlock": "COIL",
}


def _short_class(cname: str) -> str:
    return cname.rsplit(".", 1)[-1]


def _opcode_for_block_class(class_name: str) -> str:
    short = _short_class(class_name)
    if short in _OPCODE_MAP:
        return _OPCODE_MAP[short]
    stem = short.removesuffix("Block")
    return stem.upper()[:12] or "BLK"


def _resolve_kop_operand(block_obj: JSerObject, *, _depth: int = 0) -> str:
    """Resolve a human-readable operand label (e.g. ``Q1``, ``I4``, ``T3``, ``M1``) for a KOP block."""
    if _depth > 4:
        return ""
    short = _short_class(block_obj.class_name)
    num = block_obj.fields.get("fBlockNumber")
    prefix = block_obj.fields.get("fBlockNumberPrefix")

    if short == "CoilBlock":
        ref = block_obj.fields.get("fReferencedOutputBlock")
        if isinstance(ref, JSerObject):
            resolved = _resolve_kop_operand(ref, _depth=_depth + 1)
            if resolved:
                return resolved
        return ""

    if short in ("ContactBlock", "NegativContactBlock"):
        vconn = block_obj.fields.get("fValueSourceInConnector")
        if isinstance(vconn, JSerObject):
            prev = vconn.fields.get("fPreviousConnector")
            if not isinstance(prev, JSerObject):
                prevs = vconn.fields.get("fPreviousConnectors")
                if isinstance(prevs, list) and prevs and isinstance(prevs[0], JSerObject):
                    prev = prevs[0]
            if isinstance(prev, JSerObject):
                owner = prev.fields.get("fOwner")
                if isinstance(owner, JSerObject):
                    resolved = _resolve_kop_operand(owner, _depth=_depth + 1)
                    if resolved:
                        return resolved
        np = block_obj.fields.get("fNumberPrefix")
        ln = block_obj.fields.get("lastNumberString")
        if isinstance(np, str) and np and np != "?" and isinstance(ln, str) and ln and ln != "?":
            return f"{np}{ln}"
        return ""

    # Standard referenced blocks (InputBlock, OutputBlock, MarkerBlock, Timer, Counter, etc.)
    if isinstance(num, int) and num > 0:
        if short == "InputBlock":
            return f"I{num}"
        if short == "OutputBlock":
            return f"Q{num}"
        if short == "MarkerBlock":
            return f"M{num}"
        if short == "VirtualOutputBlock":
            return f"X{num}"
        if short == "AnalogInputBlock":
            return f"AI{num}"
        if short == "AnalogOutputBlock":
            return f"AQ{num}"
        if isinstance(prefix, str) and prefix and prefix != "?":
            return f"{prefix}{num:03d}" if prefix == "B" and num < 1000 else f"{prefix}{num}"
    return ""


def _format_block_id(block_obj: JSerObject) -> str:
    prefix = block_obj.fields.get("fBlockNumberPrefix")
    num = block_obj.fields.get("fBlockNumber")
    if isinstance(prefix, str) and prefix and prefix != "?" and isinstance(num, int):
        if prefix == "B" and 0 <= num < 1000:
            return f"B{num:03d}"
        return f"{prefix}{num}"
    if isinstance(num, int):
        return f"B{num:03d}" if num < 1000 else f"B{num}"
    if num is not None:
        return _as_str(num)
    return ""


def _extract_position(obj: JSerObject) -> Position | None:
    for key in ("fDisplayBox", "fBounds", "displayBox", "bounds"):
        val = obj.fields.get(key)
        if isinstance(val, JSerObject):
            x = val.fields.get("x")
            y = val.fields.get("y")
            if isinstance(x, int) and isinstance(y, int):
                return Position(x=x, y=y)
    for xk, yk in (("fOriginX", "fOriginY"), ("fOriginX100", "fOriginY100"), ("x", "y")):
        x = obj.fields.get(xk)
        y = obj.fields.get(yk)
        if isinstance(x, int) and isinstance(y, int):
            return Position(x=x, y=y)
    return None


def _as_str(val: Any) -> str:
    if val is None:
        return ""
    if isinstance(val, str):
        return val
    if isinstance(val, (int, float, bool)):
        return str(val)
    if isinstance(val, JSerObject):
        for key in ("iso", "fText", "fWholeText", "fLineText"):
            inner = val.fields.get(key)
            if isinstance(inner, str):
                return inner
        return ""
    return ""


def _extract_comment_from_figure(fig: JSerObject) -> str:
    cf = fig.fields.get("fCommentFigure")
    if isinstance(cf, JSerObject):
        for k in ("fWholeText", "fLineText"):
            txt = cf.fields.get(k)
            if isinstance(txt, str) and txt.strip():
                return txt.strip()
        cp = cf.fields.get("fCommentParameter")
        if isinstance(cp, JSerObject):
            txt = cp.fields.get("fText")
            if isinstance(txt, str) and txt.strip():
                return txt.strip()
    cp = fig.fields.get("fCommentParameter")
    if isinstance(cp, JSerObject):
        txt = cp.fields.get("fText")
        if isinstance(txt, str) and txt.strip():
            return txt.strip()
    for k in ("fComment", "fWholeText", "fLineText", "fText"):
        txt = fig.fields.get(k)
        if isinstance(txt, str) and txt.strip():
            return txt.strip()
    return ""


def _walk_objects(roots: list[Any]) -> list[JSerObject]:
    """Depth-first cycle-safe collector of all ``JSerObject`` instances in ``roots``."""
    found: list[JSerObject] = []
    seen: set[int] = set()
    stack: list[Any] = list(reversed(roots))
    while stack:
        cur = stack.pop()
        if isinstance(cur, JSerObject):
            oid = id(cur)
            if oid in seen:
                continue
            seen.add(oid)
            found.append(cur)
            for v in cur.fields.values():
                if isinstance(v, (JSerObject, dict, list)):
                    stack.append(v)
            for a in cur.annotations:
                if isinstance(a, (JSerObject, dict, list)):
                    stack.append(a)
        elif isinstance(cur, dict):
            oid = id(cur)
            if oid in seen:
                continue
            seen.add(oid)
            for k, v in cur.items():
                if isinstance(k, (JSerObject, dict, list)):
                    stack.append(k)
                if isinstance(v, (JSerObject, dict, list)):
                    stack.append(v)
        elif isinstance(cur, list):
            oid = id(cur)
            if oid in seen:
                continue
            seen.add(oid)
            for item in cur:
                if isinstance(item, (JSerObject, dict, list)):
                    stack.append(item)
    return found


def _extract_encrypted_version(data: bytes) -> tuple[int | None, int | None]:
    if len(data) >= 10:
        major, minor = struct.unpack_from(">2i", data, 2)
        if 0 <= major <= 100 and 0 <= minor <= 100:
            return major, minor
    return None, None


def _connector_owner_id(conn_obj: Any, block_id_by_obj: dict[int, str]) -> str:
    if not isinstance(conn_obj, JSerObject):
        return _as_str(conn_obj)
    owner = conn_obj.fields.get("fOwner")
    if isinstance(owner, JSerObject):
        if id(owner) in block_id_by_obj:
            return block_id_by_obj[id(owner)]
        # InputIfcFigure / OutputIfcFigure -> fBlockConnector -> fOwner
        bc = owner.fields.get("fBlockConnector")
        if isinstance(bc, JSerObject):
            bowner = bc.fields.get("fOwner")
            if isinstance(bowner, JSerObject):
                if id(bowner) in block_id_by_obj:
                    return block_id_by_obj[id(bowner)]
                bid = _format_block_id(bowner)
                if bid:
                    return bid
        # Fallback if owner itself is a block object
        bid = _format_block_id(owner)
        if bid:
            return bid
        return _as_str(owner.fields.get("fID") or owner.fields.get("fName") or "")
    return _as_str(owner)


def format_timer_preset(param_time: Any, *, _depth: int = 0) -> str:
    """Format a LOGO! ``Timer.fParamTime`` object or scalar into a readable preset."""
    if param_time is None or _depth > 4:
        return ""
    if isinstance(param_time, str):
        cleaned = param_time.strip()
        return "" if "JSerObject(" in cleaned else cleaned
    if isinstance(param_time, bool):
        return ""
    if isinstance(param_time, (int, float)):
        return f"{param_time:g}s"
    if isinstance(param_time, JSerObject):
        cls = _short_class(param_time.class_name)
        if cls == "Reference":
            inner_unit = param_time.fields.get("fTimeUnit")
            if isinstance(inner_unit, JSerObject):
                inner_fmt = format_timer_preset(inner_unit, _depth=_depth + 1)
                if inner_fmt:
                    return inner_fmt
            raw_ms = param_time.fields.get("fTime")
            if isinstance(raw_ms, (int, float)) and not isinstance(raw_ms, bool):
                total_secs = max(0.0, float(raw_ms) / 1000.0)
                return f"{total_secs:.1f}s" if abs(total_secs - round(total_secs)) < 1e-6 else f"{total_secs:.2f}s"
            return ""
        raw_ms = param_time.fields.get("fTime")
        if not isinstance(raw_ms, (int, float)) or isinstance(raw_ms, bool):
            return ""
        total_secs = max(0.0, float(raw_ms) / 1000.0)
        if cls in ("Hours", "UnlimitedHours", "Minutes"):
            total_min = round(total_secs / 60.0)
            hrs, mins = divmod(total_min, 60)
            return f"{hrs:02d}:{mins:02d}"
        if abs(total_secs - round(total_secs)) < 1e-6:
            return f"{total_secs:.1f}s"
        return f"{total_secs:.2f}s"
    return ""


def _record_param(param: Any, block_id: str, diagram: Diagram) -> None:
    if not isinstance(param, JSerObject):
        return
    sname = _short_class(param.class_name)
    if sname == "Timer":
        raw_pt = param.fields.get("fParamTime")
        formatted_pt = format_timer_preset(raw_pt)
        diagram.timers.append(
            TimerParam(
                block_id=block_id or _as_str(param.fields.get("fBlockNumber") or param.fields.get("fID") or ""),
                param_time=formatted_pt,
                passed_time=param.fields.get("fPassedTime"),
                available_time_units=param.fields.get("fAvailableTimeUnits"),
            )
        )
    elif sname == "CounterParameter":
        diagram.counters.append(
            CounterParam(
                block_id=block_id or _as_str(param.fields.get("fBlockNumber") or param.fields.get("fID") or ""),
                count=param.fields.get("fCount"),
                min_value=param.fields.get("fMin"),
                max_value=param.fields.get("fMax"),
                start_value=param.fields.get("fStartValue"),
                on_threshold=param.fields.get("fOn"),
                off_threshold=param.fields.get("fOff"),
                mode=param.fields.get("fMode"),
                long_counter=param.fields.get("fLongCounter"),
            )
        )
    elif sname == "PIDParameter":
        diagram.pids.append(
            PidParam(
                block_id=block_id or _as_str(param.fields.get("fBlockNumber") or param.fields.get("fID") or ""),
                loop_gain=param.fields.get("fLoopGain"),
                integral_timer=param.fields.get("fIntegralTimer"),
                sample_timer=param.fields.get("fSampleTimer"),
                setpoint=param.fields.get("fSetpoint"),
                manual_output=param.fields.get("fManualOutput"),
                direction=param.fields.get("fDirection"),
                decimal_place=param.fields.get("fDecimalPlace"),
            )
        )
    elif sname == "MessageParameter$MessageText":
        diagram.messages.append(
            MessageText(
                block_id=block_id or _as_str(param.fields.get("fBlockNumber") or param.fields.get("fID") or ""),
                text_id=param.fields.get("fTextID"),
                char_set=param.fields.get("fCharSet"),
                show_dest=param.fields.get("fShowDest"),
                show_on_web_server=param.fields.get("fShowOnWebServer"),
                ticker_type=param.fields.get("fTickerType"),
                message_line_rtf=param.fields.get("fMessageLineRTF"),
            )
        )


def parse_lsc_bytes(data: bytes, *, path: str = "") -> ProjectDossier:
    """Parse a cleartext ``0x77 0x10`` or encrypted ``0x77 0x71`` LOGO! file."""
    ext = Path(path).suffix.lower() if path else ""
    body = data[4:] if data.startswith(b"\xac\xed\x00\x05") else data

    if body.startswith(MAGIC_ENCRYPTED_LSC):
        major, minor = _extract_encrypted_version(body)
        diag = make_oa004(OA004_PROTECTED_MESSAGE, location=path)
        ext_hdr = extract_extended_header(body) or {}
        return ProjectDossier(
            path=path,
            format_id="lsc",
            metadata_only=True,
            version=VersionInfo(
                major=major,
                minor=minor,
                zoom_percent=ext_hdr.get("zoom_percent"),
                figure_count=ext_hdr.get("figure_count"),
            ),
            diagnostics=[diag],
            settings={"encrypted": True, **ext_hdr},
        )

    reader = JavaSerReader(data)
    roots = reader.read_all_roots()

    version = VersionInfo()
    if reader.header is not None:
        version.major = reader.header.major
        version.minor = reader.header.minor
        version.zoom_percent = reader.header.zoom_percent
        version.figure_count = reader.header.figure_count
    elif roots and isinstance(roots[0], bytes) and len(roots[0]) >= 16:
        hdr = parse_lsc_header_block(roots[0])
        if hdr is not None:
            version.major = hdr.major
            version.minor = hdr.minor
            version.zoom_percent = hdr.zoom_percent
            version.figure_count = hdr.figure_count

    kind = "kop" if ext == ".lld" else "fbd"
    format_id = "lld" if ext == ".lld" else "lsc"
    if roots and isinstance(roots[-1], JSerObject):
        root_name = _short_class(roots[-1].class_name)
        if root_name == "LogoDrawingKOP":
            kind = "kop"
            format_id = "lld"
        elif root_name == "LogoDrawing":
            kind = "fbd"
            format_id = "lsc"

    diagram = Diagram(kind=kind, name=Path(path).stem if path else "")
    dossier = ProjectDossier(
        path=path,
        format_id=format_id,
        metadata_only=False,
        version=version,
        diagrams=[diagram],
    )

    comment_map: dict[str, str] = {}
    input_name_map: dict[str, str] = {}
    all_objects = _walk_objects(roots)

    # First pass: collect lookup maps, hardware, version, settings, history
    for obj in all_objects:
        sname = _short_class(obj.class_name)
        if sname == "LogoDrawingKOP":
            diagram.kind = "kop"
            dossier.format_id = "lld"
        if sname in ("LogoDrawing", "LogoDrawingKOP", "WiringDiagram"):
            hw = obj.fields.get("fHardware")
            if hw is not None and not dossier.hardware:
                dossier.hardware = _short_class(hw.class_name) if isinstance(hw, JSerObject) else _as_str(hw)
        elif sname == "Version":
            if obj.fields.get("fBuild") is not None:
                dossier.version.build = _as_str(obj.fields.get("fBuild"))
            if obj.fields.get("fRevision") is not None:
                dossier.version.revision = _as_str(obj.fields.get("fRevision"))
            if obj.fields.get("fBuildTime") is not None:
                dossier.version.build_time = _as_str(obj.fields.get("fBuildTime"))
        elif sname == "CommentManager":
            ht = obj.fields.get("fHashtable")
            if isinstance(ht, dict):
                for k, v in ht.items():
                    key = _as_str(k)
                    txt = _as_str(v).strip()
                    if key and txt:
                        comment_map[key] = txt
        elif sname == "InputNamesManager":
            ht = obj.fields.get("fHashtable")
            if isinstance(ht, dict):
                for k, v in ht.items():
                    key = _as_str(k)
                    txt = _as_str(v).strip()
                    if key and txt:
                        input_name_map[key] = txt

    # Second pass: extract real BlockFigure -> fBlock nodes and build lookup table
    block_id_by_obj: dict[int, str] = {}
    seen_param_ids: set[int] = set()
    block_objs: list[tuple[str, JSerObject]] = []
    attached_comment_ids: set[int] = set()
    attached_comment_texts: set[str] = set()

    for obj in all_objects:
        sname = _short_class(obj.class_name)
        if sname != "BlockFigure":
            continue
        cfig = obj.fields.get("fCommentFigure")
        if isinstance(cfig, JSerObject):
            attached_comment_ids.add(id(cfig))
        fblock = obj.fields.get("fBlock")
        if isinstance(fblock, JSerObject):
            opcode = _opcode_for_block_class(fblock.class_name)
            kop_op = (
                _resolve_kop_operand(fblock)
                if opcode in ("COIL", "CONTACT", "NC_CONTACT")
                else ""
            )
            bid = _format_block_id(fblock) or str(len(diagram.blocks) + 1)
            if opcode == "COIL" and bid in ("?0", "B000", ""):
                bid = kop_op or f"COIL{len(diagram.blocks) + 1}"
            user_name = _as_str(fblock.fields.get("fUserDefinedName"))
            name = user_name or kop_op or input_name_map.get(bid, "")
            comment = _extract_comment_from_figure(obj) or comment_map.get(bid, "")
            if comment:
                attached_comment_texts.add(comment.strip().lower())
            # Ensure duplicate KOP CoilBlock / ContactBlock instances get unique diagram IDs
            existing_ids = {b.id for b in diagram.blocks}
            if opcode in ("COIL", "CONTACT", "NC_CONTACT", "POWER_RAIL") and bid in existing_ids:
                seq = 2
                base_bid = kop_op if (opcode == "COIL" and kop_op) else bid
                while f"{base_bid}_{seq}" in existing_ids:
                    seq += 1
                bid = f"{base_bid}_{seq}"
            block_id_by_obj[id(fblock)] = bid
            block_id_by_obj[id(obj)] = bid
            block_objs.append((bid, fblock))
            if not dossier.hardware:
                hw = fblock.fields.get("fHardware")
                if isinstance(hw, JSerObject):
                    dossier.hardware = _short_class(hw.class_name)
        else:
            bid = _as_str(
                obj.fields.get("fID")
                or obj.fields.get("fBlockNumber")
                or obj.fields.get("fName")
                or len(diagram.blocks) + 1
            )
            opcode = _as_str(obj.fields.get("fOpcode") or obj.fields.get("fType") or "")
            name = _as_str(obj.fields.get("fName") or input_name_map.get(bid, ""))
            comment = _extract_comment_from_figure(obj) or comment_map.get(bid, "")
            if comment:
                attached_comment_texts.add(comment.strip().lower())
            block_id_by_obj[id(obj)] = bid

        diagram.blocks.append(
            BlockNode(
                id=bid,
                opcode=opcode,
                name=name,
                comment=comment,
                position=_extract_position(obj),
            )
        )

    # Third pass: extract logical wires directly from fBlock.fInConnectors
    seen_edges: set[tuple[str, str, str, bool]] = set()
    seen_pairs: set[tuple[str, str]] = set()
    for dst_id, fblock in block_objs:
        in_conns = fblock.fields.get("fInConnectors")
        if not isinstance(in_conns, list):
            continue
        for conn in in_conns:
            if not isinstance(conn, JSerObject):
                continue
            dst_pin = _as_str(conn.fields.get("fConnectorName"))
            negate = bool(conn.fields.get("fNegated", False))
            param = conn.fields.get("fParameter")
            if isinstance(param, JSerObject) and id(param) not in seen_param_ids:
                seen_param_ids.add(id(param))
                _record_param(param, dst_id, diagram)
            prev_list: list[JSerObject] = []
            prev_ids: set[int] = set()
            prev = conn.fields.get("fPreviousConnector")
            if isinstance(prev, JSerObject):
                prev_list.append(prev)
                prev_ids.add(id(prev))
            prevs = conn.fields.get("fPreviousConnectors")
            if isinstance(prevs, list):
                for p in prevs:
                    if isinstance(p, JSerObject) and id(p) not in prev_ids:
                        prev_list.append(p)
                        prev_ids.add(id(p))
            for pconn in prev_list:
                src_owner = pconn.fields.get("fOwner")
                src_id = (
                    block_id_by_obj.get(id(src_owner), _format_block_id(src_owner))
                    if isinstance(src_owner, JSerObject)
                    else ""
                )
                src_pin = _as_str(pconn.fields.get("fConnectorName"))
                if src_id and dst_id and src_id != dst_id:
                    edge_key = (src_id, dst_id, dst_pin, negate)
                    if edge_key not in seen_edges:
                        seen_edges.add(edge_key)
                        seen_pairs.add((src_id, dst_id))
                        diagram.connections.append(
                            ConnectionEdge(
                                source_block=src_id,
                                source_pin=src_pin,
                                target_block=dst_id,
                                target_pin=dst_pin,
                                negate=negate,
                                kind="elbow",
                            )
                        )

    # Fourth pass: FixedElbowConnection fallback, comments, cut connectors, rails, remaining params, settings
    for obj in all_objects:
        sname = _short_class(obj.class_name)
        if sname == "FixedElbowConnection":
            src = obj.fields.get("fStart") or obj.fields.get("fStartConnector") or obj.fields.get("fSource")
            dst = obj.fields.get("fEnd") or obj.fields.get("fEndConnector") or obj.fields.get("fTarget")
            src_id = _connector_owner_id(src, block_id_by_obj)
            dst_id = _connector_owner_id(dst, block_id_by_obj)
            src_pin = _as_str(src.fields.get("fIndex") if isinstance(src, JSerObject) else "")
            dst_pin = _as_str(dst.fields.get("fIndex") if isinstance(dst, JSerObject) else "")
            negate = bool(obj.fields.get("fNegate", False))
            if src_id and dst_id and src_id != dst_id and (src_id, dst_id) not in seen_pairs:
                edge_key = (src_id, dst_id, dst_pin, negate)
                if edge_key not in seen_edges:
                    seen_edges.add(edge_key)
                    seen_pairs.add((src_id, dst_id))
                    diagram.connections.append(
                        ConnectionEdge(
                            source_block=src_id,
                            source_pin=src_pin,
                            target_block=dst_id,
                            target_pin=dst_pin,
                            negate=negate,
                            kind="elbow",
                        )
                    )
        elif sname == "CommentTextFigure":
            if id(obj) in attached_comment_ids:
                continue
            text = _extract_comment_from_figure(obj)
            if text and text.strip().lower() not in attached_comment_texts:
                diagram.comments.append(CommentNote(text=text, position=_extract_position(obj)))
        elif sname in ("InputCutConnectFigure", "OutputCutConnectFigure"):
            pos = _extract_position(obj)
            tf = obj.fields.get("fCCTextFigure")
            label_txt = ""
            if isinstance(tf, JSerObject):
                label_txt = _as_str(tf.fields.get("fWholeText") or tf.fields.get("fLineText") or "").strip()
            diagram.cut_connectors.append(
                {
                    "kind": sname,
                    "label": label_txt,
                    "position": pos.to_dict() if pos else None,
                }
            )
        elif sname == "LeftPowerRailFigure":
            pos = _extract_position(obj)
            diagram.power_rails.append(
                {
                    "kind": sname,
                    "position": pos.to_dict() if pos else None,
                }
            )
        elif sname in ("Timer", "CounterParameter", "PIDParameter", "MessageParameter$MessageText"):
            if id(obj) not in seen_param_ids:
                seen_param_ids.add(id(obj))
                _record_param(obj, "", diagram)
        elif sname == "BlockVMMappingInfo$Param2VMInfo":
            dossier.vm_mappings.append(
                VmMapping(
                    address=obj.fields.get("address"),
                    length=obj.fields.get("length"),
                    param_item=obj.fields.get("paramItem"),
                )
            )
        elif sname == "EmailSetting":
            dossier.settings["EmailSetting.password"] = redact_secret(obj.fields.get("password"))
        elif sname == "DrawingProperties":
            props: dict[str, Any] = {}
            for k, v in obj.fields.items():
                if k == "fPassword":
                    props["DrawingProperties.fPassword"] = redact_secret(v)
                else:
                    props[k] = _as_str(v)
            dossier.settings["DrawingProperties"] = props
            dossier.settings["DrawingProperties.fPassword"] = redact_secret(
                obj.fields.get("fPassword")
            )
        elif sname == "WiringDiagram" and "fPassword" in obj.fields:
            dossier.settings["WiringDiagram.fPassword"] = redact_secret(
                obj.fields.get("fPassword")
            )
        elif sname == "Modular0" and "uploadPsw" in obj.fields:
            dossier.settings["Modular0.uploadPsw"] = redact_secret(obj.fields.get("uploadPsw"))
        elif sname == "DrawingHistoryEntry":
            dossier.history.append(
                DrawingHistoryEntry(
                    author=_as_str(obj.fields.get("fAuthor") or obj.fields.get("author") or ""),
                    date=_as_str(obj.fields.get("fDate") or obj.fields.get("date") or ""),
                    comment=_as_str(obj.fields.get("fComment") or obj.fields.get("comment") or ""),
                )
            )

    # Mark ConnectionEdge.is_cut from extracted cut-connector labels (e.g. "B029/2")
    if diagram.cut_connectors and diagram.connections:
        cut_src_ids: set[str] = set()
        cut_dst_ids: set[str] = set()
        for cc in diagram.cut_connectors:
            lbl = str(cc.get("label") or "").strip()
            if not lbl:
                continue
            blk_ref = lbl.split("/", 1)[0].strip()
            if cc.get("kind") == "InputCutConnectFigure":
                cut_src_ids.add(blk_ref)
            elif cc.get("kind") == "OutputCutConnectFigure":
                cut_dst_ids.add(blk_ref)
        for conn in diagram.connections:
            if conn.source_block in cut_src_ids or conn.target_block in cut_dst_ids:
                conn.is_cut = True

    return dossier


def parse_lsc_file(path: str | Path) -> ProjectDossier:
    """Read and parse a ``.lsc`` or ``.lld`` file from disk."""
    file_path = Path(path)
    return parse_lsc_bytes(file_path.read_bytes(), path=str(file_path))