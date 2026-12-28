"""Clean-room parser for Siemens LOGO!Soft Comfort ``.lnp`` / ``.mnp`` network ZIP projects."""

from __future__ import annotations

import io
import xml.etree.ElementTree as ET
import zipfile
from pathlib import Path

from open_zba.limits import (
    MAX_ZIP_TOTAL_BYTES,
    LimitExceededError,
    check_zip_limits,
    read_zip_member_bounded,
)
from open_zba.model import NetworkDevice, Position, ProjectDossier, VersionInfo
from open_zba.parser_lsc import compute_io_summary, parse_lsc_bytes
from open_zba.xml_io import local_name, parse_xml_bytes_safe


def _parse_int(val: str | None, default: int = 0) -> int:
    if val is None:
        return default
    try:
        return int(float(val))
    except ValueError:
        return default


def parse_network_bytes(
    data: bytes,
    *,
    path: str = "",
    depth: int = 0,
) -> ProjectDossier:
    """Parse a ``.lnp`` / ``.mnp`` network project ZIP archive into a ``ProjectDossier``."""
    ext = Path(path).suffix.lower() if path else ""
    fmt = "mnp" if ext == ".mnp" else "lnp"

    dossier = ProjectDossier(path=path, format_id=fmt)
    total_read = 0

    with zipfile.ZipFile(io.BytesIO(data), "r") as zf:
        check_zip_limits(zf, depth=depth)
        infos = [info for info in zf.infolist() if not info.is_dir()]

        manifest_root: ET.Element | None = None
        lsc_entries: list[str] = []

        for info in infos:
            lower = info.filename.lower()
            if lower.endswith(".lsc"):
                lsc_entries.append(info.filename)
                continue
            if not lower.endswith(".xml"):
                # Cleanly skip companion files (.pdf, .txt, images, etc.)
                continue
            raw_xml = read_zip_member_bounded(zf, info)
            total_read += len(raw_xml)
            if total_read > MAX_ZIP_TOTAL_BYTES:
                raise LimitExceededError(
                    f"ZIP archive exceeds maximum total decompressed size ({MAX_ZIP_TOTAL_BYTES} bytes)"
                )
            try:
                root = parse_xml_bytes_safe(raw_xml)
            except (ValueError, ET.ParseError):
                root = None
            if root is not None and local_name(root.tag) == "Project" and "lscVersion" in root.attrib:
                manifest_root = root

        if manifest_root is None:
            raise ValueError("Archive does not contain a <Project lscVersion=\"...\"> XML manifest")

        lsc_version = manifest_root.attrib.get("lscVersion", "")
        parts = lsc_version.split(".")
        if len(parts) >= 2 and parts[0].isdigit() and parts[1].isdigit():
            dossier.version = VersionInfo(major=int(parts[0]), minor=int(parts[1]))
        dossier.settings["lscVersion"] = lsc_version

        for elem in manifest_root.iter():
            tag = local_name(elem.tag)
            if tag == "Device":
                net_info: dict[str, str] = {}
                pos: Position | None = None
                for child in elem:
                    ctag = local_name(child.tag)
                    if ctag == "NetworkInfo":
                        net_info = {
                            "ip": child.attrib.get("IP", "") or child.attrib.get("ip", ""),
                            "subnet": child.attrib.get("Subnet", "") or child.attrib.get("subnet", ""),
                            "gateway": child.attrib.get("Gateway", "") or child.attrib.get("gateway", ""),
                        }
                        for sub in child:
                            stag = local_name(sub.tag)
                            if stag.upper() == "IP" and sub.text:
                                net_info["ip"] = sub.text.strip()
                            elif stag.lower() == "subnet" and sub.text:
                                net_info["subnet"] = sub.text.strip()
                            elif stag.lower() == "gateway" and sub.text:
                                net_info["gateway"] = sub.text.strip()
                    elif ctag == "Figure":
                        pos = Position(
                            x=_parse_int(child.attrib.get("x")),
                            y=_parse_int(child.attrib.get("y")),
                        )
                dossier.network_devices.append(
                    NetworkDevice(
                        id=elem.attrib.get("id", ""),
                        name=elem.attrib.get("name", ""),
                        type=elem.attrib.get("type", ""),
                        dynamic_connection_number=elem.attrib.get("dynamicConnectionNumber", ""),
                        diagram=elem.attrib.get("diagram", ""),
                        ip=net_info.get("ip", ""),
                        subnet=net_info.get("subnet", ""),
                        gateway=net_info.get("gateway", ""),
                        position=pos,
                    )
                )
            elif tag == "Connector":
                conn_data: dict[str, object] = dict(elem.attrib)
                points: list[dict[str, int]] = []
                for child in elem:
                    ctag = local_name(child.tag)
                    if ctag == "Points":
                        for pt in child:
                            if local_name(pt.tag) == "Point":
                                points.append(
                                    {"x": _parse_int(pt.attrib.get("x")), "y": _parse_int(pt.attrib.get("y"))}
                                )
                    elif ctag == "Point":
                        points.append(
                            {"x": _parse_int(child.attrib.get("x")), "y": _parse_int(child.attrib.get("y"))}
                        )
                if points:
                    conn_data["points"] = points
                dossier.network_connectors.append(conn_data)

        for lsc_name in lsc_entries:
            raw_lsc = read_zip_member_bounded(zf, lsc_name)
            total_read += len(raw_lsc)
            if total_read > MAX_ZIP_TOTAL_BYTES:
                raise LimitExceededError(
                    f"ZIP archive exceeds maximum total decompressed size ({MAX_ZIP_TOTAL_BYTES} bytes)"
                )
            sub_dossier = parse_lsc_bytes(raw_lsc, path=lsc_name)
            dossier.diagnostics.extend(sub_dossier.diagnostics)
            dossier.diagrams.extend(sub_dossier.diagrams)
            dossier.vm_mappings.extend(sub_dossier.vm_mappings)
            dossier.history.extend(sub_dossier.history)
            dossier.ethernet_connections.extend(sub_dossier.ethernet_connections)
            if dossier.hardware_profile is None and sub_dossier.hardware_profile is not None:
                dossier.hardware_profile = sub_dossier.hardware_profile
                if not dossier.hardware and sub_dossier.hardware:
                    dossier.hardware = sub_dossier.hardware

        if dossier.hardware_profile is not None:
            dossier.hardware_profile.io_summary = compute_io_summary(
                dossier.diagrams, dossier.hardware_profile.model
            )

    return dossier


def parse_network_file(path: str | Path) -> ProjectDossier:
    """Read and parse a ``.lnp`` or ``.mnp`` network project ZIP from disk."""
    file_path = Path(path)
    return parse_network_bytes(file_path.read_bytes(), path=str(file_path))
