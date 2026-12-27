"""Minimal bounded clean-room Java Serialization (v5) reader skeleton."""

from __future__ import annotations

import struct
from dataclasses import dataclass, field
from datetime import UTC, datetime
from typing import Any

from open_zba.limits import (
    MAX_JSER_ARRAY_LEN,
    MAX_JSER_DEPTH,
    MAX_JSER_OBJECTS,
    MAX_JSER_STRING_BYTES,
    LimitExceededError,
)

# Java Object Serialization Stream Protocol constants (v5)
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

BASE_WIRE_HANDLE = 0x007E0000


@dataclass(slots=True)
class JSerHeader:
    """Decoded 16-byte LOGO!Soft Comfort header block ``>4i``."""

    major: int
    minor: int
    zoom_percent: int
    figure_count: int


@dataclass(slots=True)
class JSerClassDesc:
    """Minimal Java class descriptor metadata."""

    name: str
    serial_version_uid: int
    flags: int
    fields: list[tuple[str, str]] = field(default_factory=list)
    super_desc: JSerClassDesc | None = None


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


class JavaSerReader:
    """Bounded JavaSer v5 stream reader supporting core JDK types used by LOGO! files."""

    def __init__(
        self,
        data: bytes,
        *,
        offset: int = 0,
        max_objects: int = MAX_JSER_OBJECTS,
        max_array_len: int = MAX_JSER_ARRAY_LEN,
        max_depth: int = MAX_JSER_DEPTH,
        max_string_bytes: int = MAX_JSER_STRING_BYTES,
    ) -> None:
        self._data = data
        self._pos = offset
        self._max_objects = max_objects
        self._max_array_len = max_array_len
        self._max_depth = max_depth
        self._max_string_bytes = max_string_bytes
        self._handles: list[Any] = []
        self._object_count = 0
        self._depth = 0
        self.header: JSerHeader | None = None

    def _ensure(self, n: int) -> None:
        if self._pos + n > len(self._data):
            raise ValueError(
                f"Unexpected end of JavaSer stream at offset {self._pos} (need {n} bytes)"
            )

    def _read_bytes(self, n: int) -> bytes:
        self._ensure(n)
        out = self._data[self._pos : self._pos + n]
        self._pos += n
        return out

    def _read_u8(self) -> int:
        return self._read_bytes(1)[0]

    def _read_u16(self) -> int:
        return struct.unpack(">H", self._read_bytes(2))[0]

    def _read_i32(self) -> int:
        return struct.unpack(">i", self._read_bytes(4))[0]

    def _read_i64(self) -> int:
        return struct.unpack(">q", self._read_bytes(8))[0]

    def _read_utf(self, *, long_str: bool = False) -> str:
        length = self._read_i64() if long_str else self._read_u16()
        if length < 0 or length > self._max_string_bytes:
            raise LimitExceededError(
                f"JavaSer string length ({length}) exceeds maximum ({self._max_string_bytes})"
            )
        raw = self._read_bytes(length)
        return raw.decode("utf-8", errors="replace")

    def _new_handle(self, value: Any) -> Any:
        self._object_count += 1
        if self._object_count > self._max_objects:
            raise LimitExceededError(
                f"JavaSer object count exceeds maximum ({self._max_objects})"
            )
        self._handles.append(value)
        return value

    def read_stream_header(self) -> tuple[int, int]:
        """Validate and consume the 4-byte ``0xACED 0x0005`` stream header."""
        magic = self._read_u16()
        version = self._read_u16()
        if magic != STREAM_MAGIC or version != STREAM_VERSION:
            raise ValueError(
                f"Invalid JavaSer header: magic=0x{magic:04X}, version=0x{version:04X}"
            )
        return magic, version

    def read_object(self) -> Any:
        """Read the next object or block from the JavaSer stream."""
        self._depth += 1
        if self._depth > self._max_depth:
            raise LimitExceededError(
                f"JavaSer recursion depth ({self._depth}) exceeds maximum ({self._max_depth})"
            )
        try:
            return self._read_content()
        finally:
            self._depth -= 1

    def _read_content(self) -> Any:
        tc = self._read_u8()
        if tc == TC_NULL:
            return None
        if tc == TC_REFERENCE:
            handle = self._read_i32()
            idx = handle - BASE_WIRE_HANDLE
            if idx < 0 or idx >= len(self._handles):
                raise ValueError(f"Invalid JavaSer reference handle: 0x{handle:08X}")
            return self._handles[idx]
        if tc == TC_STRING:
            return self._new_handle(self._read_utf(long_str=False))
        if tc == TC_LONGSTRING:
            return self._new_handle(self._read_utf(long_str=True))
        if tc == TC_BLOCKDATA:
            size = self._read_u8()
            payload = self._read_bytes(size)
            if size == 16 and self.header is None:
                self.header = parse_lsc_header_block(payload)
            return payload
        if tc == TC_BLOCKDATALONG:
            size = self._read_i32()
            if size < 0 or size > self._max_string_bytes:
                raise LimitExceededError(
                    f"JavaSer blockdata length ({size}) exceeds maximum ({self._max_string_bytes})"
                )
            return self._read_bytes(size)
        if tc == TC_ENDBLOCKDATA:
            return None
        if tc == TC_RESET:
            self._handles.clear()
            return None
        if tc == TC_CLASSDESC:
            return self._read_class_desc()
        if tc == TC_ARRAY:
            return self._read_array()
        if tc == TC_OBJECT:
            return self._read_ordinary_object()
        raise ValueError(f"Unsupported JavaSer typecode: 0x{tc:02X} at offset {self._pos - 1}")

    def _read_class_desc(self) -> JSerClassDesc:
        name = self._read_utf()
        uid = self._read_i64()
        flags = self._read_u8()
        desc = JSerClassDesc(name=name, serial_version_uid=uid, flags=flags)
        self._new_handle(desc)
        field_count = self._read_u16()
        if field_count > self._max_array_len:
            raise LimitExceededError(
                f"JavaSer field count ({field_count}) exceeds maximum ({self._max_array_len})"
            )
        for _ in range(field_count):
            tc = chr(self._read_u8())
            fname = self._read_utf()
            desc.fields.append((tc, fname))
            if tc in ("L", "["):
                _ = self.read_object()
        # Consume classAnnotation block until TC_ENDBLOCKDATA
        while self._pos < len(self._data):
            peek = self._data[self._pos]
            if peek == TC_ENDBLOCKDATA:
                self._pos += 1
                break
            self.read_object()
        super_desc = self.read_object()
        if isinstance(super_desc, JSerClassDesc):
            desc.super_desc = super_desc
        return desc

    def _read_array(self) -> list[Any]:
        desc = self.read_object()
        length = self._read_i32()
        if length < 0 or length > self._max_array_len:
            raise LimitExceededError(
                f"JavaSer array length ({length}) exceeds maximum ({self._max_array_len})"
            )
        items: list[Any] = []
        self._new_handle(items)
        comp = desc.name[1:] if isinstance(desc, JSerClassDesc) and desc.name.startswith("[") else ""
        for _ in range(length):
            if comp == "I":
                items.append(self._read_i32())
            elif comp == "J":
                items.append(self._read_i64())
            elif comp == "B":
                items.append(self._read_u8())
            else:
                items.append(self.read_object())
        return items

    def _read_ordinary_object(self) -> Any:
        desc = self.read_object()
        if not isinstance(desc, JSerClassDesc):
            raise TypeError("Expected class descriptor for TC_OBJECT")
        cname = desc.name
        if cname == "java.util.Date":
            obj = self._new_handle(JSerObject(class_name=cname))
            # JDK Date writes TC_BLOCKDATA(8) containing i64 epoch ms
            block = self.read_object()
            if isinstance(block, bytes) and len(block) == 8:
                epoch_ms = struct.unpack(">q", block)[0]
                dt = datetime.fromtimestamp(epoch_ms / 1000.0, tz=UTC)
                obj.fields["epoch_ms"] = epoch_ms
                obj.fields["iso"] = dt.isoformat()
            self._consume_end_block()
            return obj
        if cname == "java.util.Hashtable":
            table: dict[Any, Any] = {}
            self._new_handle(table)
            # Standard defaultWriteObject fields (loadFactor, threshold)
            self._read_fields_into(desc, {})
            # Followed by TC_BLOCKDATA(8): (buckets: i32, count: i32)
            block = self.read_object()
            if isinstance(block, bytes) and len(block) >= 8:
                _buckets, count = struct.unpack_from(">2i", block, 0)
                if count < 0 or count > self._max_array_len:
                    raise LimitExceededError(
                        f"Hashtable entry count ({count}) exceeds maximum ({self._max_array_len})"
                    )
                for _ in range(count):
                    key = self.read_object()
                    val = self.read_object()
                    table[key] = val
            self._consume_end_block()
            return table
        if cname in ("java.util.ArrayList", "java.util.Vector"):
            items: list[Any] = []
            self._new_handle(items)
            fields: dict[str, Any] = {}
            self._read_fields_into(desc, fields)
            if cname == "java.util.Vector" and isinstance(fields.get("elementData"), list):
                items.extend(fields["elementData"])
            elif cname == "java.util.ArrayList":
                size = fields.get("size", 0)
                if isinstance(size, int) and size > self._max_array_len:
                    raise LimitExceededError(
                        f"ArrayList size ({size}) exceeds maximum ({self._max_array_len})"
                    )
                while self._pos < len(self._data) and self._data[self._pos] != TC_ENDBLOCKDATA:
                    val = self.read_object()
                    if not isinstance(val, bytes):
                        items.append(val)
            self._consume_end_block()
            return items

        obj = JSerObject(class_name=cname)
        self._new_handle(obj)
        self._read_fields_into(desc, obj.fields)
        if desc.flags & SC_WRITE_METHOD:
            while self._pos < len(self._data) and self._data[self._pos] != TC_ENDBLOCKDATA:
                obj.annotations.append(self.read_object())
            self._consume_end_block()
        return obj

    def _consume_end_block(self) -> None:
        if self._pos < len(self._data) and self._data[self._pos] == TC_ENDBLOCKDATA:
            self._pos += 1

    def _read_fields_into(self, desc: JSerClassDesc, target: dict[str, Any]) -> None:
        chain: list[JSerClassDesc] = []
        cur: JSerClassDesc | None = desc
        while cur is not None:
            chain.append(cur)
            cur = cur.super_desc
        for cdesc in reversed(chain):
            for tc, fname in cdesc.fields:
                target[fname] = self._read_primitive_or_object(tc)

    def _read_primitive_or_object(self, tc: str) -> Any:
        if tc == "I":
            return self._read_i32()
        if tc == "J":
            return self._read_i64()
        if tc == "S":
            return struct.unpack(">h", self._read_bytes(2))[0]
        if tc == "B":
            return struct.unpack(">b", self._read_bytes(1))[0]
        if tc == "Z":
            return self._read_u8() != 0
        if tc == "C":
            return chr(self._read_u16())
        if tc == "F":
            return struct.unpack(">f", self._read_bytes(4))[0]
        if tc == "D":
            return struct.unpack(">d", self._read_bytes(8))[0]
        if tc in ("L", "["):
            return self.read_object()
        raise ValueError(f"Unknown JavaSer field typecode: {tc!r}")
