"""Bounded clean-room Java Serialization (v5) stream reader for LOGO!Soft Comfort."""

from __future__ import annotations

import struct
from collections.abc import Generator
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
SC_EXTERNALIZABLE = 0x04
SC_BLOCK_DATA = 0x08

BASE_WIRE_HANDLE = 0x007E0000

_END_BLOCK_SENTINEL = object()

_StepGen = Generator[Any, Any, Any]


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


class JavaSerReader:
    """Bounded stackless JavaSer v5 stream reader supporting full ``.lsc``/``.lld`` streams."""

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
        self.header: JSerHeader | None = None

    @property
    def pos(self) -> int:
        return self._pos

    @property
    def eof(self) -> bool:
        return self._pos >= len(self._data)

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
        return _xml_safe_text(raw.decode("utf-8", errors="replace"))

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

    def read_all_roots(self) -> list[Any]:
        """Read all top-level root items until EOF (handles optional ``0xACED 0x0005``)."""
        if len(self._data) - self._pos >= 4:
            magic, version = struct.unpack_from(">HH", self._data, self._pos)
            if magic == STREAM_MAGIC and version == STREAM_VERSION:
                self._pos += 4
        roots: list[Any] = []
        while not self.eof:
            item = self.read_object()
            if item is _END_BLOCK_SENTINEL:
                continue
            roots.append(item)
        return roots

    def read_object(self) -> Any:
        """Read the next object or block using an explicit heap stack (O(1) Python stack)."""
        stack: list[_StepGen] = [self._read_content_gen()]
        send_val: Any = None
        while stack:
            if len(stack) > self._max_depth:
                raise LimitExceededError(
                    f"JavaSer recursion depth ({len(stack)}) exceeds maximum ({self._max_depth})"
                )
            try:
                child = stack[-1].send(send_val)
            except StopIteration as stop:
                stack.pop()
                send_val = stop.value
            else:
                stack.append(child)
                send_val = None
        return send_val

    def _read_content_gen(self) -> _StepGen:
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
            return _END_BLOCK_SENTINEL
        if tc == TC_RESET:
            self._handles.clear()
            return None
        if tc == TC_CLASSDESC:
            return (yield from self._read_class_desc_gen())
        if tc == TC_PROXYCLASSDESC:
            return (yield from self._read_proxy_class_desc_gen())
        if tc == TC_CLASS:
            desc = yield self._read_content_gen()
            return self._new_handle(desc)
        if tc == TC_ENUM:
            return (yield from self._read_enum_gen())
        if tc == TC_ARRAY:
            return (yield from self._read_array_gen())
        if tc == TC_OBJECT:
            return (yield from self._read_ordinary_object_gen())
        raise ValueError(f"Unsupported JavaSer typecode: 0x{tc:02X} at offset {self._pos - 1}")

    def _read_proxy_class_desc_gen(self) -> _StepGen:
        iface_count = self._read_i32()
        if iface_count < 0 or iface_count > self._max_array_len:
            raise LimitExceededError(
                f"JavaSer proxy interface count ({iface_count}) exceeds maximum"
            )
        desc = JSerClassDesc(name="$Proxy", is_proxy=True)
        self._new_handle(desc)
        for _ in range(iface_count):
            desc.interfaces.append(self._read_utf())
        yield from self._skip_annotations_gen()
        super_desc = yield self._read_content_gen()
        if isinstance(super_desc, JSerClassDesc):
            desc.super_desc = super_desc
        return desc

    def _read_class_desc_gen(self) -> _StepGen:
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
                _ = yield self._read_content_gen()
        yield from self._skip_annotations_gen()
        super_desc = yield self._read_content_gen()
        if isinstance(super_desc, JSerClassDesc):
            desc.super_desc = super_desc
        return desc

    def _skip_annotations_gen(self) -> _StepGen:
        out: list[Any] = []
        while not self.eof:
            if self._data[self._pos] == TC_ENDBLOCKDATA:
                self._pos += 1
                break
            item = yield self._read_content_gen()
            if item is _END_BLOCK_SENTINEL:
                break
            out.append(item)
        return out

    def _read_enum_gen(self) -> _StepGen:
        desc = yield self._read_content_gen()
        cname = desc.name if isinstance(desc, JSerClassDesc) else "java.lang.Enum"
        enum_obj = JSerEnum(class_name=cname, name="")
        self._new_handle(enum_obj)
        const_name = yield self._read_content_gen()
        if isinstance(const_name, str):
            enum_obj.name = const_name
        return enum_obj

    def _read_array_gen(self) -> _StepGen:
        desc = yield self._read_content_gen()
        length = self._read_i32()
        if length < 0 or length > self._max_array_len:
            raise LimitExceededError(
                f"JavaSer array length ({length}) exceeds maximum ({self._max_array_len})"
            )
        items: list[Any] = []
        self._new_handle(items)
        comp = desc.name[1:] if isinstance(desc, JSerClassDesc) and desc.name.startswith("[") else ""
        if comp == "I":
            raw = self._read_bytes(length * 4)
            if length:
                items.extend(struct.unpack(f">{length}i", raw))
        elif comp == "J":
            raw = self._read_bytes(length * 8)
            if length:
                items.extend(struct.unpack(f">{length}q", raw))
        elif comp == "B":
            items.extend(self._read_bytes(length))
        elif comp == "S":
            raw = self._read_bytes(length * 2)
            if length:
                items.extend(struct.unpack(f">{length}h", raw))
        elif comp == "Z":
            items.extend(b != 0 for b in self._read_bytes(length))
        elif comp == "C":
            raw = self._read_bytes(length * 2)
            if length:
                items.extend(_xml_safe_char(v) for v in struct.unpack(f">{length}H", raw))
        elif comp == "F":
            raw = self._read_bytes(length * 4)
            if length:
                items.extend(struct.unpack(f">{length}f", raw))
        elif comp == "D":
            raw = self._read_bytes(length * 8)
            if length:
                items.extend(struct.unpack(f">{length}d", raw))
        else:
            for _ in range(length):
                items.append((yield self._read_content_gen()))
        return items

    def _read_ordinary_object_gen(self) -> _StepGen:
        desc = yield self._read_content_gen()
        if not isinstance(desc, JSerClassDesc):
            raise TypeError("Expected class descriptor for TC_OBJECT")
        cname = desc.name

        if cname == "java.util.Date":
            obj = self._new_handle(JSerObject(class_name=cname))
            anns = yield from self._skip_annotations_gen()
            for ann in anns:
                if isinstance(ann, bytes) and len(ann) >= 8:
                    epoch_ms = struct.unpack_from(">q", ann, 0)[0]
                    obj.fields["epoch_ms"] = epoch_ms
                    try:
                        obj.fields["iso"] = datetime.fromtimestamp(
                            epoch_ms / 1000.0, tz=UTC
                        ).isoformat()
                    except (OverflowError, OSError, ValueError):
                        obj.fields["iso"] = str(epoch_ms)
                    break
            return obj

        if cname == "java.util.Hashtable":
            table: dict[Any, Any] = {}
            self._new_handle(table)
            fields: dict[str, Any] = {}
            yield from self._read_fields_into_gen(desc, fields)
            block = yield self._read_content_gen()
            if isinstance(block, bytes) and len(block) >= 8:
                _buckets, count = struct.unpack_from(">2i", block, 0)
                if count < 0 or count > self._max_array_len:
                    raise LimitExceededError(
                        f"Hashtable entry count ({count}) exceeds maximum ({self._max_array_len})"
                    )
                for _ in range(count):
                    key = yield self._read_content_gen()
                    val = yield self._read_content_gen()
                    try:
                        table[key] = val
                    except TypeError:
                        table[str(id(key))] = val
            self._consume_end_block()
            return table

        if cname == "java.util.ArrayList":
            items: list[Any] = []
            self._new_handle(items)
            fields = {}
            yield from self._read_fields_into_gen(desc, fields)
            size = fields.get("size", 0)
            if isinstance(size, int) and (size < 0 or size > self._max_array_len):
                raise LimitExceededError(
                    f"ArrayList size ({size}) exceeds maximum ({self._max_array_len})"
                )
            anns = yield from self._skip_annotations_gen()
            for ann in anns:
                if isinstance(ann, bytes) and len(ann) == 4:
                    continue
                items.append(ann)
            return items

        if cname == "java.util.Vector":
            items = []
            self._new_handle(items)
            fields = {}
            yield from self._read_fields_into_gen(desc, fields)
            elem_data = fields.get("elementData")
            elem_count = fields.get("elementCount")
            if isinstance(elem_data, list):
                if isinstance(elem_count, int) and 0 <= elem_count <= len(elem_data):
                    items.extend(elem_data[:elem_count])
                else:
                    items.extend(elem_data)
            if desc.flags & SC_WRITE_METHOD:
                yield from self._skip_annotations_gen()
            return items

        obj = JSerObject(class_name=cname)
        self._new_handle(obj)
        chain: list[JSerClassDesc] = []
        cur: JSerClassDesc | None = desc
        while cur is not None:
            chain.append(cur)
            cur = cur.super_desc
        for cdesc in reversed(chain):
            if cdesc.flags & SC_SERIALIZABLE:
                for tc, fname in cdesc.fields:
                    obj.fields[fname] = yield from self._read_primitive_or_object_gen(tc)
                if cdesc.flags & SC_WRITE_METHOD:
                    anns = yield from self._skip_annotations_gen()
                    obj.annotations.extend(anns)
            elif cdesc.flags & SC_EXTERNALIZABLE and cdesc.flags & SC_BLOCK_DATA:
                anns = yield from self._skip_annotations_gen()
                obj.annotations.extend(anns)
        return obj

    def _consume_end_block(self) -> None:
        if not self.eof and self._data[self._pos] == TC_ENDBLOCKDATA:
            self._pos += 1

    def _read_fields_into_gen(self, desc: JSerClassDesc, target: dict[str, Any]) -> _StepGen:
        chain: list[JSerClassDesc] = []
        cur: JSerClassDesc | None = desc
        while cur is not None:
            chain.append(cur)
            cur = cur.super_desc
        for cdesc in reversed(chain):
            for tc, fname in cdesc.fields:
                target[fname] = yield from self._read_primitive_or_object_gen(tc)

    def _read_primitive_or_object_gen(self, tc: str) -> _StepGen:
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
            return _xml_safe_char(self._read_u16())
        if tc == "F":
            return struct.unpack(">f", self._read_bytes(4))[0]
        if tc == "D":
            return struct.unpack(">d", self._read_bytes(8))[0]
        if tc in ("L", "["):
            return (yield self._read_content_gen())
        raise ValueError(f"Unknown JavaSer field typecode: {tc!r}")
