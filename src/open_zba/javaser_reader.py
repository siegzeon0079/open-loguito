"""Public Java serialization reader class."""

from __future__ import annotations

import struct
from typing import Any

from open_zba.javaser_reader_core import _JavaSerReaderInternals
from open_zba.javaser_types import (
    _END_BLOCK_SENTINEL,
    STREAM_MAGIC,
    STREAM_VERSION,
    JSerHeader,
    _StepGen,
)
from open_zba.limits import (
    MAX_JSER_ARRAY_LEN,
    MAX_JSER_DEPTH,
    MAX_JSER_OBJECTS,
    MAX_JSER_STRING_BYTES,
    LimitExceededError,
)


class JavaSerReader(_JavaSerReaderInternals):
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
