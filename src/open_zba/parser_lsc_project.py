"""Top-level cleartext/encrypted LOGO! LSC parser."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from open_zba.javaser import JavaSerReader, JSerObject, parse_lsc_header_block
from open_zba.model import (
    BlockNode,
    CommentNote,
    ConnectionEdge,
    Diagram,
    DrawingHistoryEntry,
    ProjectDossier,
    VersionInfo,
    VmMapping,
)
from open_zba.parser_lsc_constants import (
    MAGIC_ENCRYPTED_LSC,
)
from open_zba.parser_lsc_finalize import _finish_lsc_dossier
from open_zba.parser_lsc_network import _extract_ethernet_connection
from open_zba.parser_lsc_objects import (
    _connector_owner_id,
    _extract_comment_from_figure,
    _parse_encrypted_lsc,
    _walk_objects,
)
from open_zba.parser_lsc_params import _decode_block_params, _resolve_kop_operand
from open_zba.parser_lsc_records import _mark_nested_timers_seen, _record_param
from open_zba.parser_lsc_values import (
    _as_str,
    _extract_position,
    _format_block_id,
    _opcode_for_block_class,
    _short_class,
)
from open_zba.redact import is_sensitive_field, redact_secret


def parse_lsc_bytes(data: bytes, *, path: str = "") -> ProjectDossier:
    """Parse a cleartext ``0x77 0x10`` or encrypted ``0x77 0x71`` LOGO! file."""
    ext = Path(path).suffix.lower() if path else ""
    body = data[4:] if data.startswith(b"\xac\xed\x00\x05") else data

    if body.startswith(MAGIC_ENCRYPTED_LSC):
        return _parse_encrypted_lsc(body, path)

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
        if sname not in ("BlockFigure", "UDFBlockFigure"):
            continue
        cfig = obj.fields.get("fCommentFigure")
        if isinstance(cfig, JSerObject):
            attached_comment_ids.add(id(cfig))
        fblock = obj.fields.get("fBlock")
        if isinstance(fblock, JSerObject):
            opcode = _opcode_for_block_class(fblock.class_name)
            kop_op = (
                _resolve_kop_operand(fblock)
                if opcode in ("COIL", "CONTACT", "NC_CONTACT", "ANALOG_COIL", "ANALOG_CONTACT")
                else ""
            )
            bid = _format_block_id(fblock) or str(len(diagram.blocks) + 1)
            if opcode in ("COIL", "ANALOG_COIL") and bid in ("?0", "B000", ""):
                bid = kop_op or f"{opcode}{len(diagram.blocks) + 1}"
            if opcode == "ANALOG_CONTACT" and bid in ("?0", "B000", "") and kop_op:
                bid = kop_op
            user_name = _as_str(fblock.fields.get("fUserDefinedName"))
            udf_name = _as_str(fblock.fields.get("identifier") or fblock.fields.get("realHWType"))
            name = user_name or udf_name or kop_op or input_name_map.get(bid, "")
            comment = _extract_comment_from_figure(obj) or comment_map.get(bid, "")
            if comment:
                attached_comment_texts.add(comment.strip().lower())
            # Ensure duplicate KOP CoilBlock / ContactBlock instances get unique diagram IDs
            existing_ids = {b.id for b in diagram.blocks}
            if (
                opcode in ("COIL", "CONTACT", "NC_CONTACT", "POWER_RAIL", "ANALOG_COIL", "ANALOG_CONTACT")
                and bid in existing_ids
            ):
                seq = 2
                base_bid = kop_op if (opcode in ("COIL", "ANALOG_COIL") and kop_op) else bid
                while f"{base_bid}_{seq}" in existing_ids:
                    seq += 1
                bid = f"{base_bid}_{seq}"
            blk_params, raw_param = _decode_block_params(fblock)
            if raw_param is not None and id(raw_param) not in seen_param_ids:
                seen_param_ids.add(id(raw_param))
                _record_param(raw_param, bid, diagram)
                t_inner = raw_param.fields.get("fTimer")
                if isinstance(t_inner, JSerObject) and id(t_inner) not in seen_param_ids:
                    seen_param_ids.add(id(t_inner))
                    _record_param(t_inner, bid, diagram)
                # Nested child/UDF/APULSE/WIPE/PI and warning sub-timers are
                # exposed via block.params or their parent block; never emit them
                # again as orphaned top-level TimerParam entries with empty block IDs.
                _mark_nested_timers_seen(raw_param, seen_param_ids)
            _mark_nested_timers_seen(fblock, seen_param_ids)
            block_id_by_obj[id(fblock)] = bid
            block_id_by_obj[id(obj)] = bid
            block_objs.append((bid, fblock))
            if not dossier.hardware:
                hw = fblock.fields.get("fHardware")
                if isinstance(hw, JSerObject):
                    dossier.hardware = _short_class(hw.class_name)
        else:
            blk_params = {}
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
                params=blk_params,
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
        elif sname in ("Timer", "CounterParameter", "PIDParameter", "MessageParameter", "MessageParameter$MessageText"):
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
                elif is_sensitive_field(str(k)):
                    props[k] = redact_secret(v)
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
        elif sname == "NetworkConfiguration":
            hw_cfg = _as_str(obj.fields.get("fHardware") or "") or dossier.hardware
            if hw_cfg and not dossier.hardware:
                dossier.hardware = hw_cfg
            dossier.settings["NetworkConfiguration"] = {
                "hardware": hw_cfg,
                "ip": _as_str(obj.fields.get("fIPAddress") or ""),
                "subnet": _as_str(obj.fields.get("fSubnetMask") or ""),
                "gateway": _as_str(obj.fields.get("fGateWay") or obj.fields.get("fGateway") or ""),
            }
            raw_conns = obj.fields.get("fEthernetConnections")
            if isinstance(raw_conns, list):
                for c_idx, conn_obj in enumerate(raw_conns, start=1):
                    if isinstance(conn_obj, JSerObject):
                        dossier.ethernet_connections.append(
                            _extract_ethernet_connection(conn_obj, c_idx)
                        )
        elif sname == "CloudTransferSetting":
            cloud_info: dict[str, Any] = {
                "enableSyncTime": bool(obj.fields.get("enableSyncTime", False)),
                "formatStyle": obj.fields.get("formatStyle") if isinstance(obj.fields.get("formatStyle"), int) else 0,
                "syncInterval": obj.fields.get("syncInterval") if isinstance(obj.fields.get("syncInterval"), int) else 0,
                "dataRecordCount": len(obj.fields.get("dataRecords")) if isinstance(obj.fields.get("dataRecords"), list) else 0,
            }
            for secret_key in ("password", "fPassword", "token", "secret", "accessKey"):
                if secret_key in obj.fields:
                    cloud_info[secret_key] = redact_secret(obj.fields.get(secret_key))
            dossier.settings["CloudTransferSetting"] = cloud_info

    return _finish_lsc_dossier(dossier, diagram, block_objs)

def parse_lsc_file(path: str | Path) -> ProjectDossier:
    """Read and parse a ``.lsc`` or ``.lld`` file from disk."""
    file_path = Path(path)
    return parse_lsc_bytes(file_path.read_bytes(), path=str(file_path))
