"""Synthetic clean-room tests for open_zba.limits and JavaSer bounds."""

from __future__ import annotations

import io
import struct
import zipfile
import zlib

import pytest

from open_zba.javaser import STREAM_MAGIC, STREAM_VERSION, TC_ARRAY, TC_STRING, JavaSerReader
from open_zba.limits import (
    MAX_ZIP_DEPTH,
    LimitExceededError,
    check_zip_limits,
    decompress_zlib_bounded,
    read_zip_member_bounded,
)


def _make_zip_bytes(members: list[tuple[str, bytes]]) -> bytes:
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        for name, payload in members:
            zf.writestr(name, payload)
    return buf.getvalue()


def test_read_zip_member_bounded_rejects_oversized_member() -> None:
    raw = _make_zip_bytes([("big.bin", b"A" * 2048)])
    with (
        zipfile.ZipFile(io.BytesIO(raw), "r") as zf,
        pytest.raises(LimitExceededError, match="exceeds maximum decompressed size"),
    ):
        read_zip_member_bounded(zf, "big.bin", max_bytes=1024)


def test_check_zip_limits_rejects_member_count() -> None:
    raw = _make_zip_bytes([(f"f{i}.txt", b"x") for i in range(5)])
    with (
        zipfile.ZipFile(io.BytesIO(raw), "r") as zf,
        pytest.raises(LimitExceededError, match="exceeding limit"),
    ):
        check_zip_limits(zf, max_members=4)


def test_check_zip_limits_rejects_declared_total_size() -> None:
    raw = _make_zip_bytes([("a.bin", b"A" * 600), ("b.bin", b"B" * 600)])
    with (
        zipfile.ZipFile(io.BytesIO(raw), "r") as zf,
        pytest.raises(LimitExceededError, match="declared uncompressed size"),
    ):
        check_zip_limits(zf, max_total_bytes=1000)


def test_check_zip_limits_rejects_nested_depth() -> None:
    raw = _make_zip_bytes([("a.txt", b"ok")])
    with (
        zipfile.ZipFile(io.BytesIO(raw), "r") as zf,
        pytest.raises(LimitExceededError, match="nesting depth"),
    ):
        check_zip_limits(zf, depth=MAX_ZIP_DEPTH + 1)


def test_decompress_zlib_bounded_rejects_bomb() -> None:
    payload = zlib.compress(b"Z" * 10_000)
    with pytest.raises(LimitExceededError, match="zlib stream exceeds"):
        decompress_zlib_bounded(payload, max_bytes=1024)


def test_javaser_rejects_oversized_string() -> None:
    stream = struct.pack(">HHBH", STREAM_MAGIC, STREAM_VERSION, TC_STRING, 100) + b"A" * 100
    reader = JavaSerReader(stream, max_string_bytes=16)
    reader.read_stream_header()
    with pytest.raises(LimitExceededError, match="string length"):
        reader.read_object()


def test_javaser_rejects_oversized_array() -> None:
    # Minimal stream: TC_ARRAY with TC_NULL class desc is invalid; test directly with TC_CLASSDESC
    desc = (
        struct.pack(">B", 0x72)  # TC_CLASSDESC
        + struct.pack(">H", 2)
        + b"[I"
        + struct.pack(">qB", 1, 0x02)  # uid, SC_SERIALIZABLE
        + struct.pack(">H", 0)  # field count
        + struct.pack(">BB", 0x78, 0x70)  # TC_ENDBLOCKDATA, TC_NULL super
    )
    stream = (
        struct.pack(">HHB", STREAM_MAGIC, STREAM_VERSION, TC_ARRAY)
        + desc
        + struct.pack(">i", 500)
    )
    reader = JavaSerReader(stream, max_array_len=10)
    reader.read_stream_header()
    with pytest.raises(LimitExceededError, match="array length"):
        reader.read_object()


def test_javaser_rejects_excessive_depth() -> None:
    reader = JavaSerReader(b"\x70", max_depth=0)
    with pytest.raises(LimitExceededError, match="recursion depth"):
        reader.read_object()


def test_javaser_char_filters_surrogates_and_xml_nonchars() -> None:
    from open_zba.javaser import _xml_safe_char, _xml_safe_text

    assert _xml_safe_char(65) == "A"
    assert _xml_safe_char(0xD800) == ""
    assert _xml_safe_char(0xDFFF) == ""
    assert _xml_safe_char(0xFFFE) == ""
    assert _xml_safe_char(0xFFFF) == ""
    assert _xml_safe_text("A\uffff\ud800B") == "AB"
