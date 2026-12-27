"""Clean-room parser for Siemens LOGO!Soft Comfort ``.lsc`` / ``.lld`` binary files."""

from __future__ import annotations

import struct
from pathlib import Path
from typing import Any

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


def _short_class(cname: str) -> str:
    return cname.rsplit(".", 1)[-1]


def _extract_position(obj: JSerObject) -> Position | None:
    for key in ("fDisplayBox", "fBounds", "displayBox", "bounds"):
        val = obj.fields.get(key)
        if isinstance(val, JSerObject):
            x = val.fields.get("x")
            y = val.fields.get("y")
            if isinstance(x, int) and isinstance(y, int):
                return Position(x=x, y=y)
    x = obj.fields.get("x")
    y = obj.fields.get("y")
    if isinstance(x, int) and isinstance(y, int):
        return Position(x=x, y=y)
    return None


def _as_str(val: Any) -> str:
    if val is None:
        return ""
    if isinstance(val, str):
        return val
    if isinstance(val, JSerObject):
        iso = val.fields.get("iso")
        if isinstance(iso, str):
            return iso
    return str(val)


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


def parse_lsc_bytes(data: bytes, *, path: str = "") -> ProjectDossier:
    """Parse a cleartext ``0x77 0x10`` or encrypted ``0x77 0x71`` LOGO! file."""
    ext = Path(path).suffix.lower() if path else ""
    body = data[4:] if data.startswith(b"\xac\xed\x00\x05") else data

    if body.startswith(MAGIC_ENCRYPTED_LSC):
        major, minor = _extract_encrypted_version(body)
        diag = make_oa004(
            "Encrypted extended LOGO!Soft Comfort archive (0x77 0x71) detected; "
            f"bytes past offset {ENCRYPTED_HEADER_OFFSET} are not decrypted offline.",
            location=path,
        )
        return ProjectDossier(
            path=path,
            format_id="lsc",
            metadata_only=True,
            version=VersionInfo(major=major, minor=minor),
            diagnostics=[diag],
            settings={"encrypted": True},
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

    for obj in all_objects:
        sname = _short_class(obj.class_name)
        if sname == "LogoDrawingKOP":
            diagram.kind = "kop"
            dossier.format_id = "lld"
        if sname in ("LogoDrawing", "LogoDrawingKOP"):
            hw = obj.fields.get("fHardware")
            if hw is not None and not dossier.hardware:
                dossier.hardware = _as_str(hw)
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
                    comment_map[_as_str(k)] = _as_str(v)
        elif sname == "InputNamesManager":
            ht = obj.fields.get("fHashtable")
            if isinstance(ht, dict):
                for k, v in ht.items():
                    input_name_map[_as_str(k)] = _as_str(v)
        elif sname == "BlockFigure":
            bid = _as_str(
                obj.fields.get("fID")
                or obj.fields.get("fBlockNumber")
                or obj.fields.get("fName")
                or len(diagram.blocks) + 1
            )
            opcode = _as_str(obj.fields.get("fOpcode") or obj.fields.get("fType") or "")
            name = _as_str(obj.fields.get("fName") or input_name_map.get(bid, ""))
            comment = _as_str(obj.fields.get("fComment") or comment_map.get(bid, ""))
            diagram.blocks.append(
                BlockNode(
                    id=bid,
                    opcode=opcode,
                    name=name,
                    comment=comment,
                    position=_extract_position(obj),
                )
            )
        elif sname == "FixedElbowConnection":
            src = obj.fields.get("fStartConnector") or obj.fields.get("fSource")
            dst = obj.fields.get("fEndConnector") or obj.fields.get("fTarget")
            diagram.connections.append(
                ConnectionEdge(
                    source_block=_as_str(src.fields.get("fOwner") if isinstance(src, JSerObject) else src),
                    source_pin=_as_str(src.fields.get("fIndex") if isinstance(src, JSerObject) else ""),
                    target_block=_as_str(dst.fields.get("fOwner") if isinstance(dst, JSerObject) else dst),
                    target_pin=_as_str(dst.fields.get("fIndex") if isinstance(dst, JSerObject) else ""),
                    negate=bool(obj.fields.get("fNegate", False)),
                    kind="elbow",
                )
            )
        elif sname == "CommentTextFigure":
            text = _as_str(obj.fields.get("fText") or obj.fields.get("fComment") or "")
            diagram.comments.append(CommentNote(text=text, position=_extract_position(obj)))
        elif sname in ("InputCutConnectFigure", "OutputCutConnectFigure"):
            pos = _extract_position(obj)
            diagram.cut_connectors.append(
                {
                    "kind": sname,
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
        elif sname == "Timer":
            diagram.timers.append(
                TimerParam(
                    block_id=_as_str(obj.fields.get("fBlockNumber") or obj.fields.get("fID") or ""),
                    param_time=obj.fields.get("fParamTime"),
                    passed_time=obj.fields.get("fPassedTime"),
                    available_time_units=obj.fields.get("fAvailableTimeUnits"),
                )
            )
        elif sname == "CounterParameter":
            diagram.counters.append(
                CounterParam(
                    block_id=_as_str(obj.fields.get("fBlockNumber") or obj.fields.get("fID") or ""),
                    count=obj.fields.get("fCount"),
                    min_value=obj.fields.get("fMin"),
                    max_value=obj.fields.get("fMax"),
                    start_value=obj.fields.get("fStartValue"),
                    on_threshold=obj.fields.get("fOn"),
                    off_threshold=obj.fields.get("fOff"),
                    mode=obj.fields.get("fMode"),
                    long_counter=obj.fields.get("fLongCounter"),
                )
            )
        elif sname == "PIDParameter":
            diagram.pids.append(
                PidParam(
                    block_id=_as_str(obj.fields.get("fBlockNumber") or obj.fields.get("fID") or ""),
                    loop_gain=obj.fields.get("fLoopGain"),
                    integral_timer=obj.fields.get("fIntegralTimer"),
                    sample_timer=obj.fields.get("fSampleTimer"),
                    setpoint=obj.fields.get("fSetpoint"),
                    manual_output=obj.fields.get("fManualOutput"),
                    direction=obj.fields.get("fDirection"),
                    decimal_place=obj.fields.get("fDecimalPlace"),
                )
            )
        elif sname == "MessageParameter$MessageText":
            diagram.messages.append(
                MessageText(
                    block_id=_as_str(obj.fields.get("fBlockNumber") or obj.fields.get("fID") or ""),
                    text_id=obj.fields.get("fTextID"),
                    char_set=obj.fields.get("fCharSet"),
                    show_dest=obj.fields.get("fShowDest"),
                    show_on_web_server=obj.fields.get("fShowOnWebServer"),
                    ticker_type=obj.fields.get("fTickerType"),
                    message_line_rtf=obj.fields.get("fMessageLineRTF"),
                )
            )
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

    return dossier


def parse_lsc_file(path: str | Path) -> ProjectDossier:
    """Read and parse a ``.lsc`` or ``.lld`` file from disk."""
    file_path = Path(path)
    return parse_lsc_bytes(file_path.read_bytes(), path=str(file_path))
