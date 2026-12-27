"""Safe stdlib XML parsing helpers for .lma and .lnp/.mnp project metadata."""

from __future__ import annotations

import re
import xml.etree.ElementTree as ET

_DTD_OR_ENTITY_RE = re.compile(rb"<!(?:DOCTYPE|ENTITY)\b", re.IGNORECASE)


def parse_xml_bytes_safe(data: bytes) -> ET.Element:
    """Parse XML bytes using stdlib ElementTree while rejecting DTD/ENTITY declarations."""
    if _DTD_OR_ENTITY_RE.search(data):
        raise ValueError("Refusing to parse XML containing DTD or ENTITY declarations")
    return ET.fromstring(data)


def local_name(tag: str) -> str:
    """Strip an XML namespace prefix ``{ns}local`` if present."""
    if tag.startswith("{"):
        end = tag.find("}")
        if end != -1:
            return tag[end + 1 :]
    return tag
