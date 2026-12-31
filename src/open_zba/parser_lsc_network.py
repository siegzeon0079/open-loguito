"""Hardware I/O, Ethernet, and embedded-UDF extraction helpers."""

from __future__ import annotations

from typing import Any

from open_zba.javaser import JSerObject
from open_zba.model import (
    BlockNode,
    ConnectionEdge,
    Diagram,
    EthernetConnection,
    ProjectDossier,
)
from open_zba.parser_lsc_constants import _IO_OPCODE_TO_KEY, _SERIES_IO_LIMITS
from open_zba.parser_lsc_params import _decode_block_params
from open_zba.parser_lsc_values import (
    _as_str,
    _format_block_id,
    _opcode_for_block_class,
    _short_class,
    _unwrap_int_or_ref,
)


def _classify_logo_family(hw: str) -> str:
    low = (hw or "").lower()
    if "9.1" in low or "9.0" in low or "0ba3" in low:
        return "LOGO! 9.0 / 9.1 (0BA3)"
    if "logo8" in low or "0ba8" in low or "8." in low:
        return "LOGO! 8 (0BA8)"
    if "logo7" in low or "0ba7" in low or "7." in low:
        return "LOGO! 7 (0BA7)"
    if "logo6" in low or "0ba6" in low or "6." in low:
        return "LOGO! 6 (0BA6)"
    if "logo5" in low or "0ba5" in low or "5." in low or "logo4" in low or "0ba4" in low or "4." in low:
        return "LOGO! 4/5 (0BA4/0BA5)"
    return "LOGO! 8 (0BA8)"

def compute_io_summary(diagrams: list[Diagram], hardware: str = "") -> dict[str, dict[str, Any]]:
    """Compute used vs. base/max I/O capacity across diagrams."""
    family = _classify_logo_family(hardware)
    limits = _SERIES_IO_LIMITS.get(family, _SERIES_IO_LIMITS["LOGO! 8 (0BA8)"])
    used_ids: dict[str, set[str]] = {k: set() for k in limits}
    for diag in diagrams:
        for blk in diag.blocks:
            key = _IO_OPCODE_TO_KEY.get((blk.opcode or "").upper())
            if key is not None:
                used_ids.setdefault(key, set()).add(blk.id)
    summary: dict[str, dict[str, Any]] = {}
    all_keys = list(limits.keys()) + [k for k in used_ids if k not in limits]
    for key in all_keys:
        base_cap, max_cap = limits.get(key, (0, 0))
        used = len(used_ids.get(key, ()))
        summary[key] = {
            "used": used,
            "base": base_cap,
            "max": max_cap,
            "expansion_required": key in ("DI", "DQ", "AI", "AQ") and used > base_cap,
        }
    return summary

def _extract_transfer_list(raw: Any, direction: str) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    if not isinstance(raw, list):
        return out
    for item in raw:
        if not isinstance(item, JSerObject):
            continue
        f = item.fields
        local_addr = _as_str(f.get("fLocalAddress") or f.get("localAddress") or "")
        remote_addr = _as_str(f.get("fRemoteAddress") or f.get("remoteAddress") or "")
        length = _unwrap_int_or_ref(f.get("fLength") if "fLength" in f else f.get("length"))
        out.append(
            {
                "direction": direction,
                "local_address": local_addr,
                "remote_address": remote_addr,
                "length": int(length) if length is not None else 0,
            }
        )
    return out

def _extract_ethernet_connection(obj: JSerObject, idx: int) -> EthernetConnection:
    f = obj.fields
    is_client = bool(f.get("fClient", False))
    role = "Client" if is_client else "Server"
    local_tsap = _as_str(f.get("fLocalTsap") or f.get("fLocalTSAP") or "")
    remote_tsap = _as_str(f.get("fRemoteTsap") or f.get("fRemoteTSAP") or "")
    remote_ip = _as_str(f.get("fRemoteIP") or f.get("fRemoteIp") or f.get("fIPAddress") or "")
    protocol = _as_str(f.get("fProtocol") or "") or "S7"
    name = _as_str(f.get("fName") or f.get("name") or "") or f"Conn {idx}"
    transfers = _extract_transfer_list(f.get("fVMReadTransactions"), "Read")
    transfers.extend(_extract_transfer_list(f.get("fVMWriteTransactions"), "Write"))
    return EthernetConnection(
        name=name,
        role=role,
        local_tsap=local_tsap,
        remote_tsap=remote_tsap,
        remote_ip=remote_ip,
        protocol=protocol,
        transfers=transfers,
    )

def _extract_embedded_udf_diagrams(
    block_objs: list[tuple[str, JSerObject]],
    parent_diagram: Diagram,
    dossier: ProjectDossier,
) -> None:
    """Extract unique embedded UDF sub-diagrams from ``UDFBlock`` objects in ``.lsc`` files.

    Deduplicates identical UDF definitions by ``(name, topology_signature)`` so multiple
    instances share one sub-diagram, and links each parent ``UDF`` block via
    ``params["udf_diagram"]``. Gracefully skips black-box UDFs with no internal children.
    Never exposes ``password``, ``encryptedPassword``, or ``udfFilePath``.
    """
    parent_by_id = {b.id: b for b in parent_diagram.blocks}
    seen_defs: dict[tuple[str, tuple[Any, ...]], str] = {}
    used_names: set[str] = {d.name for d in dossier.diagrams if d.name}

    for parent_bid, fblock in block_objs:
        if _short_class(fblock.class_name) not in ("UDFBlock", "UdfBlock"):
            continue
        raw_children = fblock.fields.get("children")
        children = [c for c in raw_children if isinstance(c, JSerObject)] if isinstance(raw_children, list) else []
        if not children:
            # Missing or protected internal payload — keep black-box UDF node intact.
            continue

        raw_in_deps = fblock.fields.get("fInDeputies")
        in_deps = [d for d in raw_in_deps if isinstance(d, JSerObject)] if isinstance(raw_in_deps, list) else []
        raw_out_deps = fblock.fields.get("fOutDeputies")
        out_deps = [d for d in raw_out_deps if isinstance(d, JSerObject)] if isinstance(raw_out_deps, list) else []

        udf_label = (
            _as_str(fblock.fields.get("identifier"))
            or _as_str(fblock.fields.get("fUserDefinedName"))
            or _as_str(fblock.fields.get("realHWType"))
            or parent_bid
        ).strip()
        if not udf_label or "JSerObject(" in udf_label or "DE.siemens.ad." in udf_label:
            udf_label = f"UDF_{parent_bid}"

        child_ops = tuple(_opcode_for_block_class(c.class_name) for c in children)
        sig = (udf_label, (child_ops, len(in_deps), len(out_deps)))
        parent_node = parent_by_id.get(parent_bid)
        if sig in seen_defs:
            if parent_node is not None:
                parent_node.params["udf_diagram"] = seen_defs[sig]
            continue

        diag_name = udf_label
        if diag_name in used_names:
            seq = 2
            while f"{udf_label}_{seq}" in used_names:
                seq += 1
            diag_name = f"{udf_label}_{seq}"
        used_names.add(diag_name)
        seen_defs[sig] = diag_name

        udf_diag = Diagram(kind="udf", name=diag_name)
        member_id_by_obj: dict[int, str] = {}
        used_block_ids: set[str] = set()
        edge_sources: list[tuple[str, JSerObject]] = []

        for idx, dep in enumerate(in_deps, start=1):
            if id(dep) in member_id_by_obj:
                continue
            bid = f"IN{idx}"
            used_block_ids.add(bid)
            member_id_by_obj[id(dep)] = bid
            dname = _as_str(dep.fields.get("fUserDefinedName")) or bid
            udf_diag.blocks.append(BlockNode(id=bid, opcode="UDF_IN", name=dname))

        for idx, child in enumerate(children, start=1):
            if id(child) in member_id_by_obj:
                continue
            op = _opcode_for_block_class(child.class_name)
            base_id = _format_block_id(child) or f"B{idx:03d}"
            bid = base_id
            seq = 2
            while bid in used_block_ids:
                bid = f"{base_id}_{seq}"
                seq += 1
            used_block_ids.add(bid)
            member_id_by_obj[id(child)] = bid
            cname = _as_str(child.fields.get("fUserDefinedName"))
            cparams, _ = _decode_block_params(child)
            # Strip any accidental repr leaks
            clean_params = {
                k: v
                for k, v in cparams.items()
                if isinstance(v, (str, int, float, bool))
                and "JSerObject(" not in str(v)
                and "DE.siemens.ad." not in str(v)
            }
            udf_diag.blocks.append(BlockNode(id=bid, opcode=op, name=cname, params=clean_params))
            edge_sources.append((bid, child))

        for idx, dep in enumerate(out_deps, start=1):
            if id(dep) in member_id_by_obj:
                continue
            bid = f"OUT{idx}"
            used_block_ids.add(bid)
            member_id_by_obj[id(dep)] = bid
            dname = _as_str(dep.fields.get("fUserDefinedName")) or bid
            udf_diag.blocks.append(BlockNode(id=bid, opcode="UDF_OUT", name=dname))
            edge_sources.append((bid, dep))

        seen_edges: set[tuple[str, str, str, bool]] = set()
        for dst_id, jobj in edge_sources:
            in_conns = jobj.fields.get("fInConnectors")
            if not isinstance(in_conns, list):
                continue
            for conn in in_conns:
                if not isinstance(conn, JSerObject):
                    continue
                dst_pin = _as_str(conn.fields.get("fConnectorName"))
                negate = bool(conn.fields.get("fNegated", False))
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
                    owner = pconn.fields.get("fOwner")
                    if not isinstance(owner, JSerObject):
                        continue
                    src_id = member_id_by_obj.get(id(owner))
                    if not src_id or src_id == dst_id:
                        continue
                    src_pin = _as_str(pconn.fields.get("fConnectorName"))
                    ekey = (src_id, dst_id, dst_pin, negate)
                    if ekey not in seen_edges:
                        seen_edges.add(ekey)
                        udf_diag.connections.append(
                            ConnectionEdge(
                                source_block=src_id,
                                source_pin=src_pin,
                                target_block=dst_id,
                                target_pin=dst_pin,
                                negate=negate,
                            )
                        )

        dossier.diagrams.append(udf_diag)
        if parent_node is not None:
            parent_node.params["udf_diagram"] = diag_name
