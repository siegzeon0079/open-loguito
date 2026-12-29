"""Safe stdlib XML parsing helpers for .lma and .lnp/.mnp project metadata."""

from __future__ import annotations

import codecs
import re
import xml.etree.ElementTree as ET
from xml.parsers import expat

_DTD_OR_ENTITY_RE = re.compile(r"<!\s*(?:DOCTYPE|ENTITY)\b", re.IGNORECASE)


def _decode_xml_for_scan(data: bytes) -> str:
    """Decode XML bytes to text for DTD/ENTITY scanning, honoring UTF-16/UTF-32 BOMs."""
    if data.startswith((codecs.BOM_UTF32_LE, codecs.BOM_UTF32_BE)):
        encoding = "utf-32"
    elif data.startswith((codecs.BOM_UTF16_LE, codecs.BOM_UTF16_BE)):
        encoding = "utf-16"
    elif data.startswith(codecs.BOM_UTF8):
        encoding = "utf-8-sig"
    elif data.startswith(b"\x00\x00\x00<"):
        encoding = "utf-32-be"
    elif data.startswith(b"<\x00\x00\x00"):
        encoding = "utf-32-le"
    elif data.startswith(b"\x00<"):
        encoding = "utf-16-be"
    elif data.startswith(b"<\x00"):
        encoding = "utf-16-le"
    else:
        encoding = "utf-8"
    text = data.decode(encoding, errors="replace")
    # Also handle NUL-interleaved payloads where BOM/encoding inference was ambiguous.
    return text.replace("\x00", "")


def _reject_dtd_or_entity(*_args: object) -> None:
    raise ValueError("Refusing to parse XML containing DTD or ENTITY declarations")


def _guard_expat_parse(data: bytes) -> None:
    """Parse with an expat parser whose DTD/ENTITY declaration handlers reject input."""
    parser = expat.ParserCreate()
    parser.StartDoctypeDeclHandler = _reject_dtd_or_entity
    parser.EntityDeclHandler = _reject_dtd_or_entity
    try:
        parser.Parse(data, True)
    except ValueError:
        raise
    except expat.ExpatError:
        # Let ElementTree surface the canonical XML syntax error below.
        return


def parse_xml_bytes_safe(data: bytes) -> ET.Element:
    """Parse XML bytes using stdlib ElementTree while rejecting DTD/ENTITY declarations."""
    scanned = _decode_xml_for_scan(data)
    if _DTD_OR_ENTITY_RE.search(scanned):
        raise ValueError("Refusing to parse XML containing DTD or ENTITY declarations")

    _guard_expat_parse(data)

    parser = ET.XMLParser()
    underlying = getattr(parser, "parser", None) or getattr(parser, "_parser", None)
    if underlying is not None:
        underlying.StartDoctypeDeclHandler = _reject_dtd_or_entity
        underlying.EntityDeclHandler = _reject_dtd_or_entity
    parser.feed(data)
    return parser.close()


def local_name(tag: str) -> str:
    """Strip an XML namespace prefix ``{ns}local`` if present."""
    if tag.startswith("{"):
        end = tag.find("}")
        if end != -1:
            return tag[end + 1 :]
    return tag
