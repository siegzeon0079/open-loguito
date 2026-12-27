"""Clean-room parser for Siemens LOGO!Soft Comfort ``.lma`` UDF XML files."""

from __future__ import annotations

from pathlib import Path

from open_zba.model import BlockNode, ProjectDossier, UdfBlock, VersionInfo
from open_zba.xml_io import local_name, parse_xml_bytes_safe


def parse_lma_bytes(data: bytes, *, path: str = "") -> ProjectDossier:
    """Parse a ``.lma`` XML payload into a ``ProjectDossier``."""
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
        udf = UdfBlock(
            guid_value=elem.attrib.get("guidValue", ""),
            identifier=elem.attrib.get("identifier", ""),
            comments=elem.attrib.get("comments", ""),
            version=elem.attrib.get("version", ""),
            block_number=elem.attrib.get("blockNumber", ""),
            in_counter=elem.attrib.get("inCounter", ""),
            out_counter=elem.attrib.get("outCounter", ""),
            validity=elem.attrib.get("validity", ""),
        )
        for child in elem.iter():
            tag = local_name(child.tag)
            if tag == "Block":
                udf.blocks.append(
                    BlockNode(
                        id=child.attrib.get("blockNumber", ""),
                        opcode=child.attrib.get("opcode", ""),
                        name=child.attrib.get("name", ""),
                    )
                )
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
            elif tag == "InConnector":
                udf.in_connectors.append(
                    {
                        "negate": child.attrib.get("negate", ""),
                        "opcode": child.attrib.get("opcode", ""),
                        "block_number": child.attrib.get("blockNumber", ""),
                        "index": child.attrib.get("index", ""),
                    }
                )
        dossier.udfs.append(udf)

    return dossier


def parse_lma_file(path: str | Path) -> ProjectDossier:
    """Read and parse a ``.lma`` UDF XML file from disk."""
    file_path = Path(path)
    return parse_lma_bytes(file_path.read_bytes(), path=str(file_path))
