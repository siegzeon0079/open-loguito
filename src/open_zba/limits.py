"""Bounded archive decompression and JavaSer v5 safety limits (pure stdlib)."""

from __future__ import annotations

import gzip
import io
import zipfile
import zlib

# 4-sibling archive parity constants (open-ab / open-awl / open-zap / open-smc2)
MAX_DECOMPRESSED_BYTES = 128 * 1024 * 1024
MAX_ZIP_TOTAL_BYTES = 256 * 1024 * 1024
MAX_ZIP_MEMBERS = 10_000
MAX_ZIP_DEPTH = 3

# JavaSer v5 stream safety bounds
MAX_JSER_OBJECTS = 200_000
MAX_JSER_ARRAY_LEN = 100_000
MAX_JSER_DEPTH = 128
MAX_JSER_STRING_BYTES = 16 * 1024 * 1024


class LimitExceededError(ValueError):
    """Raised when an archive, compressed stream, or JavaSer stream exceeds a safety bound."""


def read_gzip_bounded(raw: bytes, *, max_bytes: int = MAX_DECOMPRESSED_BYTES) -> bytes:
    """Decompress a gzip payload with a strict upper bound on output bytes."""
    with gzip.GzipFile(fileobj=io.BytesIO(raw), mode="rb") as gz:
        out = gz.read(max_bytes + 1)
    if len(out) > max_bytes:
        raise LimitExceededError(
            f"Gzip payload exceeds maximum decompressed size ({max_bytes} bytes)"
        )
    return out


def read_zip_member_bounded(
    zf: zipfile.ZipFile,
    info: zipfile.ZipInfo | str,
    *,
    max_bytes: int = MAX_DECOMPRESSED_BYTES,
) -> bytes:
    """Read a single ZIP member with a strict upper bound on output bytes."""
    with zf.open(info, "r") as fh:
        out = fh.read(max_bytes + 1)
    if len(out) > max_bytes:
        name = info.filename if isinstance(info, zipfile.ZipInfo) else info
        raise LimitExceededError(
            f"ZIP member {name!r} exceeds maximum decompressed size ({max_bytes} bytes)"
        )
    return out


def read_all_zip_members_bounded(
    zf: zipfile.ZipFile,
    *,
    max_member_bytes: int = MAX_DECOMPRESSED_BYTES,
    max_total_bytes: int = MAX_ZIP_TOTAL_BYTES,
    max_members: int = MAX_ZIP_MEMBERS,
) -> dict[str, bytes]:
    """Read all non-directory ZIP members with per-member, total-size, and count caps."""
    infos = [i for i in zf.infolist() if not i.is_dir()]
    if len(infos) > max_members:
        raise LimitExceededError(
            f"ZIP archive contains {len(infos)} members, exceeding limit ({max_members})"
        )
    files: dict[str, bytes] = {}
    total = 0
    for info in infos:
        remaining = max_total_bytes - total
        if remaining < 0:
            raise LimitExceededError(
                f"ZIP archive exceeds maximum total decompressed size ({max_total_bytes} bytes)"
            )
        limit = min(max_member_bytes, remaining)
        data = read_zip_member_bounded(zf, info, max_bytes=limit)
        total += len(data)
        files[info.filename] = data
    return files


def check_zip_limits(
    zf: zipfile.ZipFile,
    *,
    max_members: int = MAX_ZIP_MEMBERS,
    max_total_bytes: int = MAX_ZIP_TOTAL_BYTES,
    depth: int = 0,
    max_depth: int = MAX_ZIP_DEPTH,
) -> None:
    """Validate ZIP nesting depth, member count, and declared cumulative uncompressed size."""
    if depth > max_depth:
        raise LimitExceededError(
            f"ZIP nesting depth ({depth}) exceeds maximum allowed depth ({max_depth})"
        )
    infos = [info for info in zf.infolist() if not info.is_dir()]
    if len(infos) > max_members:
        raise LimitExceededError(
            f"ZIP archive contains {len(infos)} members, exceeding limit ({max_members})"
        )
    total_declared = sum(info.file_size for info in infos)
    if total_declared > max_total_bytes:
        raise LimitExceededError(
            f"ZIP archive declared uncompressed size ({total_declared} bytes) "
            f"exceeds maximum ({max_total_bytes} bytes)"
        )


def decompress_zlib_bounded(
    data: bytes,
    *,
    max_bytes: int = MAX_DECOMPRESSED_BYTES,
) -> bytes:
    """Decompress a zlib stream with a strict upper bound on output bytes."""
    decomp = zlib.decompressobj()
    out = decomp.decompress(data, max_length=max_bytes + 1)
    if len(out) > max_bytes or decomp.unconsumed_tail:
        raise LimitExceededError(
            f"zlib stream exceeds maximum decompressed size ({max_bytes} bytes)"
        )
    return out
