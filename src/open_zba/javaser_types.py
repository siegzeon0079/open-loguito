"""Java serialization stream constants and decoded record types."""

from __future__ import annotations

import struct
from collections.abc import Generator
from dataclasses import dataclass, field
from typing import Any

STREAM_MAGIC = 0xACED

STREAM_VERSION = 0x0005

TC_NULL = 0x70

TC_REFERENCE = 0x71

TC_CLASSDESC = 0x72

TC_OBJECT = 0x73

TC_STRING = 0x74

TC_ARRAY = 0x75

TC_CLASS = 0x76

TC_BLOCKDATA = 0x77

TC_ENDBLOCKDATA = 0x78

TC_RESET = 0x79

TC_BLOCKDATALONG = 0x7A

TC_EXCEPTION = 0x7B

TC_LONGSTRING = 0x7C

TC_PROXYCLASSDESC = 0x7D

TC_ENUM = 0x7E

SC_WRITE_METHOD = 0x01

SC_SERIALIZABLE = 0x02

SC_EXTERNALIZABLE = 0x04

SC_BLOCK_DATA = 0x08

BASE_WIRE_HANDLE = 0x007E0000

_END_BLOCK_SENTINEL = object()

_StepGen = Generator[Any, Any, Any]

def _xml_safe_char(code: int) -> str:
    """Return a string character, filtering surrogates and XML 1.0 non-characters."""
    if not isinstance(code, int) or code < 0 or code > 0x10FFFF:
        return ""
    if 0xD800 <= code <= 0xDFFF or code in (0xFFFE, 0xFFFF):
        return ""
    return chr(code)

def _xml_safe_text(text: str) -> str:
    return "".join(
        ch
        for ch in text
        if not (0xD800 <= ord(ch) <= 0xDFFF or ord(ch) in (0xFFFE, 0xFFFF))
    )

@dataclass(slots=True)
class JSerHeader:
    """Decoded 16-byte LOGO!Soft Comfort header block ``>4i``."""

    major: int
    minor: int
    zoom_percent: int
    figure_count: int

@dataclass(slots=True)
class JSerClassDesc:
    """Java class descriptor metadata."""

    name: str
    serial_version_uid: int = 0
    flags: int = 0
    fields: list[tuple[str, str]] = field(default_factory=list)
    super_desc: JSerClassDesc | None = None
    is_proxy: bool = False
    interfaces: list[str] = field(default_factory=list)

@dataclass(slots=True)
class JSerEnum:
    """Decoded Java enum constant."""

    class_name: str
    name: str

@dataclass(slots=True)
class JSerObject:
    """Generic container for a decoded Java serialized object."""

    class_name: str
    fields: dict[str, Any] = field(default_factory=dict)
    annotations: list[Any] = field(default_factory=list)

def parse_lsc_header_block(payload: bytes) -> JSerHeader | None:
    """Decode a 16-byte ``TC_BLOCKDATA`` payload as ``>4i`` header tuple."""
    if len(payload) < 16:
        return None
    major, minor, zoom_percent, figure_count = struct.unpack_from(">4i", payload, 0)
    return JSerHeader(
        major=major,
        minor=minor,
        zoom_percent=zoom_percent,
        figure_count=figure_count,
    )
