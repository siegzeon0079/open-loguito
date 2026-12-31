"""Internal stackless Java serialization token decoding methods."""

from __future__ import annotations

import struct
from datetime import UTC, datetime
from typing import Any

from open_zba.javaser_types import (
    _END_BLOCK_SENTINEL,
    BASE_WIRE_HANDLE,
    SC_BLOCK_DATA,
    SC_EXTERNALIZABLE,
    SC_SERIALIZABLE,
    SC_WRITE_METHOD,
    TC_ARRAY,
    TC_BLOCKDATA,
    TC_BLOCKDATALONG,
    TC_CLASS,
    TC_CLASSDESC,
    TC_ENDBLOCKDATA,
    TC_ENUM,
    TC_LONGSTRING,
    TC_NULL,
    TC_OBJECT,
    TC_PROXYCLASSDESC,
    TC_REFERENCE,
    TC_RESET,
    TC_STRING,
    JSerClassDesc,
    JSerEnum,
    JSerObject,
    _StepGen,
    _xml_safe_char,
    _xml_safe_text,
    parse_lsc_header_block,
)
from open_zba.limits import (
    LimitExceededError,
)


class _JavaSerReaderInternals:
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
