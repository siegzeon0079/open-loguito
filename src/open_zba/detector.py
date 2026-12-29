"""Magic-byte and container detector for Siemens LOGO!Soft Comfort files."""

from __future__ import annotations

import io
import struct
import xml.etree.ElementTree as ET
import zipfile
from dataclasses import dataclass, field
from pathlib import Path

from open_zba.diagnostics import Diagnostic, make_oa004
from open_zba.limits import check_zip_limits, read_zip_member_bounded
from open_zba.redact import redact_mapping
from open_zba.xml_io import local_name, parse_xml_bytes_safe

MAGIC_CLEARTEXT_LSC = b"\x77\x10"
MAGIC_ENCRYPTED_LSC = b"\x77\x71"
MAGIC_JSER_STREAM = b"\xac\xed\x00\x05"
MAGIC_ZIP = b"PK\x03\x04"

ENCRYPTED_HEADER_OFFSET = 119

OA004_PROTECTED_MESSAGE = (
    "Protected LOGO!Soft Comfort file (0x77 0x71) detected: written when the target "
    "hardware is LOGO! 8.3, 8.4 or 9.0+ (LOGO! 8.2 or earlier writes cleartext 0x77 0x10). "
    f"Bytes past offset {ENCRYPTED_HEADER_OFFSET} are not decrypted offline; only the header "
    "is read. Tip: open the file in LOGO!Soft Comfort, switch the target hardware to "
    "LOGO! 8.2 or earlier and save a copy to inspect it offline."
)


def _strip_jser_prefix(data: bytes) -> bytes:
    """Return payload positioned after optional 4-byte ``0xACED 0x0005`` stream header."""
    if data.startswith(MAGIC_JSER_STREAM):
        return data[4:]
    return data


@dataclass(slots=True)
class DetectionResult:
    """Result of classifying a LOGO!Soft Comfort input file."""

    path: str
    format_id: str
    metadata_only: bool = False
    version: tuple[int, int] | None = None
    diagnostics: list[Diagnostic] = field(default_factory=list)
    metadata: dict[str, object] = field(default_factory=dict)

    def to_dict(self) -> dict[str, object]:
        """Serialize this detection result to a JSON-friendly dictionary."""
        return {
            "path": self.path,
            "format_id": self.format_id,
            "metadata_only": self.metadata_only,
            "version": list(self.version) if self.version is not None else None,
            "diagnostics": [d.to_dict() for d in self.diagnostics],
            "metadata": dict(self.metadata),
        }


def _extract_version_from_header(data: bytes) -> tuple[int, int] | None:
    """Extract ``(major, minor)`` from a ``0x77 0x10`` or ``0x77 0x71`` prefix if present."""
    if len(data) >= 10:
        major, minor = struct.unpack_from(">2i", data, 2)
        if 0 <= major <= 100 and 0 <= minor <= 100:
            return (major, minor)
    return None


def extract_extended_header(data: bytes) -> dict[str, int] | None:
    """Unpack ``(major, minor, zoom_percent, figure_count)`` from ``body[2:18]`` if present."""
    if len(data) < 18:
        return None
    major, minor, zoom, figures = struct.unpack_from(">4i", data, 2)
    if not (0 <= major <= 100 and 0 <= minor <= 100):
        return None
    return {"zoom_percent": zoom, "figure_count": figures}


def _classify_cleartext_jser(data: bytes, ext: str) -> str:
    """Distinguish ``lsc`` (FBD) vs ``lld`` (LAD) from root class name or extension."""
    if b"LogoDrawingKOP" in data[:4096]:
        return "lld"
    if b"LogoDrawing" in data[:4096]:
        return "lsc"
    if ext == ".lld":
        return "lld"
    return "lsc"


def _detect_zip_network_project(data: bytes, path_str: str, ext: str) -> DetectionResult:
    """Inspect a ZIP archive for ``.lnp`` / ``.mnp`` network project markers."""
    with zipfile.ZipFile(io.BytesIO(data), "r") as zf:
        check_zip_limits(zf)
        names = [info.filename for info in zf.infolist() if not info.is_dir()]
        has_lsc = any(name.lower().endswith(".lsc") for name in names)
        xml_names = [name for name in names if name.lower().endswith(".xml")]
        lsc_version: str | None = None
        for xml_name in xml_names:
            raw_xml = read_zip_member_bounded(zf, xml_name)
            try:
                root = parse_xml_bytes_safe(raw_xml)
            except (ValueError, ET.ParseError):
                root = None
            if root is None:
                continue
            if local_name(root.tag) == "Project" and "lscVersion" in root.attrib:
                lsc_version = root.attrib["lscVersion"]
                break

    if has_lsc and lsc_version is not None:
        fmt = "mnp" if ext == ".mnp" else "lnp"
        version: tuple[int, int] | None = None
        parts = lsc_version.split(".")
        if len(parts) >= 2 and parts[0].isdigit() and parts[1].isdigit():
            version = (int(parts[0]), int(parts[1]))
        return DetectionResult(
            path=path_str,
            format_id=fmt,
            version=version,
            metadata={"lscVersion": lsc_version, "member_count": len(names)},
        )

    logo_exts = (".lsc", ".lld", ".lma", ".lnp", ".mnp", ".zip")
    if any(name.lower().endswith(logo_exts) for name in names):
        return DetectionResult(
            path=path_str,
            format_id="wrapper_zip",
            metadata={"member_count": len(names)},
        )

    return DetectionResult(
        path=path_str,
        format_id="unknown",
        metadata={"member_count": len(names)},
    )


def detect_bytes(data: bytes, *, path: str = "") -> DetectionResult:
    """Classify a LOGO!Soft Comfort file from raw bytes and optional path hint."""
    ext = Path(path).suffix.lower() if path else ""
    body = _strip_jser_prefix(data)

    if body.startswith(MAGIC_CLEARTEXT_LSC):
        fmt = _classify_cleartext_jser(body, ext)
        return DetectionResult(
            path=path,
            format_id=fmt,
            metadata_only=False,
            version=_extract_version_from_header(body),
        )

    if body.startswith(MAGIC_ENCRYPTED_LSC):
        version = _extract_version_from_header(body)
        ext_hdr = extract_extended_header(body)
        diag = make_oa004(OA004_PROTECTED_MESSAGE, location=path)
        return DetectionResult(
            path=path,
            format_id="lsc",
            metadata_only=True,
            version=version,
            diagnostics=[diag],
            metadata={
                "encrypted": True,
                "header_prefix_bytes": min(len(data), ENCRYPTED_HEADER_OFFSET),
                **(ext_hdr or {}),
            },
        )

    if data.startswith(MAGIC_ZIP):
        return _detect_zip_network_project(data, path, ext)

    stripped = data.lstrip()
    if stripped.startswith(b"<") and b"LOGO" in stripped[:512]:
        try:
            root = parse_xml_bytes_safe(data)
        except (ValueError, ET.ParseError):
            return DetectionResult(path=path, format_id="unknown")
        if local_name(root.tag) == "LOGO":
            return DetectionResult(
                path=path,
                format_id="lma",
                metadata={"root_tag": root.tag, "attrib": redact_mapping(dict(root.attrib))},
            )

    return DetectionResult(path=path, format_id="unknown")


def detect_file(path: str | Path) -> DetectionResult:
    """Read and classify a LOGO!Soft Comfort file from disk."""
    file_path = Path(path)
    data = file_path.read_bytes()
    return detect_bytes(data, path=str(file_path))
