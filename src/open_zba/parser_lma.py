"""Clean-room parser for Siemens LOGO!Soft Comfort ``.lma`` UDF XML files."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from open_zba.model import (
    BlockNode,
    ConnectionEdge,
    Diagram,
    Position,
    ProjectDossier,
    UdfBlock,
    VersionInfo,
)
from open_zba.xml_io import local_name, parse_xml_bytes_safe

_LMA_OPCODE_MAP: dict[str, str] = {
    "1": "AND",
    "2": "NAND",
    "3": "OR",
    "4": "NOR",
    "5": "XOR",
    "6": "NOT",
    "33": "TON",
    "34": "TOF",
    "35": "TON/TOF",
    "36": "TONR",
    "37": "RS",
    "38": "PULSE",
    "43": "CTUD",
    "44": "FREQ",
    "16777216": "UDF_IN",
    "16777280": "UDF_OUT",
    "16777344": "M",
    "16777664": "X",
}


def _lma_opcode(raw_opcode: str) -> str:
    if raw_opcode in _LMA_OPCODE_MAP:
        return _LMA_OPCODE_MAP[raw_opcode]
    if raw_opcode.isdigit():
        return f"OP{raw_opcode}"
    return raw_opcode or "BLK"


def _lma_block_id(raw_opcode: str, block_number: str) -> str:
    if raw_opcode == "16777216":
        return f"IN{block_number}"
    if raw_opcode == "16777280":
        return f"OUT{block_number}"
    if raw_opcode == "16777344":
        return f"M{block_number}"
    if raw_opcode == "16777664":
        return f"X{block_number}"
    if block_number.isdigit():
        num = int(block_number)
        return f"B{num:03d}" if num < 1000 else f"B{num}"
    return block_number or "BLK"


def _parse_pos_attr(pos_str: str) -> Position | None:
    if not pos_str or "," not in pos_str:
        return None
    parts = pos_str.split(",", 1)
    try:
        return Position(x=int(float(parts[0].strip())), y=int(float(parts[1].strip())))
    except ValueError:
        return None


def _decode_lma_params(block_elem: Any, opcode: str) -> dict[str, Any]:
    out: dict[str, Any] = {}
    for child in block_elem:
        if local_name(child.tag) != "Parameter":
            continue
        for p in child:
            ptag = local_name(p.tag)
            txt = (p.text or "").strip()
            if not txt:
                continue
            if ptag == "On" and txt.lstrip("-").isdigit():
                out["on"] = int(txt)
            elif ptag == "Off" and txt.lstrip("-").isdigit():
                out["off"] = int(txt)
            elif ptag == "SV" and txt.lstrip("-").isdigit():
                out["start"] = int(txt)
            elif ptag == "T":
                if txt.isdigit():
                    secs = int(txt) / 1000.0 if int(txt) >= 100 else float(txt)
                    out["time"] = f"{secs:.1f}s" if abs(secs - round(secs)) < 1e-6 else f"{secs:.2f}s"
                else:
                    out["time"] = txt
    if opcode in ("CTUD", "CTU") and "on" not in out and "start" in out:
        out["on"] = out["start"]
    return out


def parse_lma_bytes(data: bytes, *, path: str = "") -> ProjectDossier:
    """Parse a ``.lma`` XML payload into a ``ProjectDossier`` with a wired FBD ``Diagram``."""
    root = parse_xml_bytes_safe(data)
    if local_name(root.tag) != "LOGO":
        raise ValueError(f"Expected <LOGO> root element in .lma file, got <{root.tag}>")

    dossier = ProjectDossier(
        path=path,
        format_id="lma",
        hardware=root.attrib.get("hardware", ""),
    )
    ver_str = root.attrib.get("version", "")
    parts = ver_str.split(".")
    if len(parts) >= 2 and parts[0].isdigit() and parts[1].isdigit():
        dossier.version = VersionInfo(major=int(parts[0]), minor=int(parts[1]))

    for elem in root.iter():
        if local_name(elem.tag) != "UDFBlock":
            continue
        ident = elem.attrib.get("identifier", "")
        udf = UdfBlock(
            guid_value=elem.attrib.get("guidValue", ""),
            identifier=ident,
            comments=elem.attrib.get("comments", ""),
            version=elem.attrib.get("version", ""),
            block_number=elem.attrib.get("blockNumber", ""),
            in_counter=elem.attrib.get("inCounter", ""),
            out_counter=elem.attrib.get("outCounter", ""),
            validity=elem.attrib.get("validity", ""),
        )
        if udf.version and dossier.version.major is None:
            vp = udf.version.split(".")
            if len(vp) >= 2 and vp[0].isdigit() and vp[1].isdigit():
                dossier.version = VersionInfo(major=int(vp[0]), minor=int(vp[1]))

        # Collect positions and block comments from <Figures>
        pos_by_key: dict[tuple[str, str], Position] = {}
        comment_by_key: dict[tuple[str, str], str] = {}
        for fig in elem.iter():
            if local_name(fig.tag) != "Figure":
                continue
            ftype = fig.attrib.get("type", "")
            raw_op = fig.attrib.get("opcode", "")
            bnum = fig.attrib.get("blockNumber", "")
            if ftype == "1" and raw_op and bnum:
                pos = _parse_pos_attr(fig.attrib.get("position", ""))
                if pos is not None:
                    pos_by_key[(raw_op, bnum)] = pos
            elif ftype == "3" and fig.attrib.get("isBlockComment") == "true" and raw_op and bnum:
                for ch in fig:
                    if local_name(ch.tag) == "Content":
                        ctext = (ch.text or "").strip()
                        if ctext:
                            comment_by_key[(raw_op, bnum)] = ctext

        diag_blocks: list[BlockNode] = []
        seen_ids: set[str] = set()
        raw_edges: list[tuple[str, str, str, bool]] = []

        seen_in_conn_ids: set[int] = set()
        for child in elem.iter():
            tag = local_name(child.tag)
            if tag == "Block":
                raw_op = child.attrib.get("opcode", "")
                bnum = child.attrib.get("blockNumber", "")
                op = _lma_opcode(raw_op)
                bid = _lma_block_id(raw_op, bnum)
                bname = child.attrib.get("name", "") or bid
                bparams = _decode_lma_params(child, op)
                bnode = BlockNode(
                    id=bid,
                    opcode=op,
                    name=bname,
                    comment=comment_by_key.get((raw_op, bnum), ""),
                    position=pos_by_key.get((raw_op, bnum)),
                    params=bparams,
                )
                udf.blocks.append(bnode)
                if bid not in seen_ids:
                    seen_ids.add(bid)
                    diag_blocks.append(bnode)
                for sub in child:
                    if local_name(sub.tag) != "InConnector":
                        continue
                    seen_in_conn_ids.add(id(sub))
                    src_op = sub.attrib.get("opcode", "")
                    src_num = sub.attrib.get("blockNumber", "")
                    pin_idx = sub.attrib.get("index", "")
                    neg = sub.attrib.get("negate", "").lower() == "true"
                    udf.in_connectors.append(
                        {
                            "negate": sub.attrib.get("negate", ""),
                            "opcode": src_op,
                            "block_number": src_num,
                            "index": pin_idx,
                        }
                    )
                    if src_op in ("", "255") or src_num in ("", "-1"):
                        continue
                    src_id = _lma_block_id(src_op, src_num)
                    raw_edges.append((src_id, bid, pin_idx, neg))
            elif tag == "Connector":
                udf.connectors.append(
                    {
                        "index": child.attrib.get("index", ""),
                        "opcode": child.attrib.get("opcode", ""),
                        "block_number": child.attrib.get("blockNumber", ""),
                        "direction": child.attrib.get("direction", ""),
                        "type": child.attrib.get("type", ""),
                    }
                )
            elif tag == "InConnector" and id(child) not in seen_in_conn_ids:
                seen_in_conn_ids.add(id(child))
                udf.in_connectors.append(
                    {
                        "negate": child.attrib.get("negate", ""),
                        "opcode": child.attrib.get("opcode", ""),
                        "block_number": child.attrib.get("blockNumber", ""),
                        "index": child.attrib.get("index", ""),
                    }
                )

        # Synthesize UDF_IN / UDF_OUT blocks referenced by figures/edges if omitted from <Blocks>
        for (raw_op, bnum), pos in pos_by_key.items():
            if raw_op in ("16777216", "16777280"):
                bid = _lma_block_id(raw_op, bnum)
                if bid not in seen_ids:
                    seen_ids.add(bid)
                    op = _lma_opcode(raw_op)
                    diag_blocks.append(
                        BlockNode(
                            id=bid,
                            opcode=op,
                            name=bid,
                            comment=comment_by_key.get((raw_op, bnum), ""),
                            position=pos,
                        )
                    )

        diag_edges: list[ConnectionEdge] = [
            ConnectionEdge(
                source_block=src_id,
                target_block=dst_id,
                target_pin=pin_idx,
                negate=neg,
                kind="wire",
            )
            for src_id, dst_id, pin_idx, neg in raw_edges
            if src_id in seen_ids and dst_id in seen_ids and src_id != dst_id
        ]

        dossier.udfs.append(udf)
        if diag_blocks:
            title_parts = [ident or Path(path).stem or "UDF"]
            meta = []
            if udf.version:
                meta.append(f"v{udf.version}")
            if udf.in_counter or udf.out_counter:
                meta.append(f"IN:{udf.in_counter or 0} OUT:{udf.out_counter or 0}")
            if meta:
                title_parts.append(f"({' '.join(meta)})")
            dossier.diagrams.append(
                Diagram(
                    kind="fbd",
                    name=" ".join(title_parts),
                    blocks=diag_blocks,
                    connections=diag_edges,
                )
            )

    return dossier


def parse_lma_file(path: str | Path) -> ProjectDossier:
    """Read and parse a ``.lma`` UDF XML file from disk."""
    file_path = Path(path)
    return parse_lma_bytes(file_path.read_bytes(), path=str(file_path))
