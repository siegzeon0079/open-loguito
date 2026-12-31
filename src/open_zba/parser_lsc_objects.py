"""Object graph traversal and figure metadata helpers."""

from __future__ import annotations

import struct
from typing import Any

from open_zba.detector import OA004_PROTECTED_MESSAGE, extract_extended_header
from open_zba.diagnostics import make_oa004
from open_zba.javaser import JSerObject
from open_zba.model import ProjectDossier, VersionInfo
from open_zba.parser_lsc_values import _as_str, _format_block_id


def _extract_comment_from_figure(fig: JSerObject) -> str:
    cf = fig.fields.get("fCommentFigure")
    if isinstance(cf, JSerObject):
        for k in ("fWholeText", "fLineText"):
            txt = cf.fields.get(k)
            if isinstance(txt, str) and txt.strip():
                return txt.strip()
        cp = cf.fields.get("fCommentParameter")
        if isinstance(cp, JSerObject):
            txt = cp.fields.get("fText")
            if isinstance(txt, str) and txt.strip():
                return txt.strip()
    cp = fig.fields.get("fCommentParameter")
    if isinstance(cp, JSerObject):
        txt = cp.fields.get("fText")
        if isinstance(txt, str) and txt.strip():
            return txt.strip()
    for k in ("fComment", "fWholeText", "fLineText", "fText"):
        txt = fig.fields.get(k)
        if isinstance(txt, str) and txt.strip():
            return txt.strip()
    return ""


def _parse_encrypted_lsc(body: bytes, path: str) -> ProjectDossier:
    major, minor = _extract_encrypted_version(body)
    diag = make_oa004(OA004_PROTECTED_MESSAGE, location=path)
    ext_hdr = extract_extended_header(body) or {}
    return ProjectDossier(
        path=path,
        format_id="lsc",
        metadata_only=True,
        version=VersionInfo(
            major=major,
            minor=minor,
            zoom_percent=ext_hdr.get("zoom_percent"),
            figure_count=ext_hdr.get("figure_count"),
        ),
        diagnostics=[diag],
        settings={"encrypted": True, **ext_hdr},
    )

def _walk_objects(roots: list[Any]) -> list[JSerObject]:
    """Depth-first cycle-safe collector of all ``JSerObject`` instances in ``roots``."""
    found: list[JSerObject] = []
    seen: set[int] = set()
    stack: list[Any] = list(reversed(roots))
    while stack:
        cur = stack.pop()
        if isinstance(cur, JSerObject):
            oid = id(cur)
            if oid in seen:
                continue
            seen.add(oid)
            found.append(cur)
            for v in cur.fields.values():
                if isinstance(v, (JSerObject, dict, list)):
                    stack.append(v)
            for a in cur.annotations:
                if isinstance(a, (JSerObject, dict, list)):
                    stack.append(a)
        elif isinstance(cur, dict):
            oid = id(cur)
            if oid in seen:
                continue
            seen.add(oid)
            for k, v in cur.items():
                if isinstance(k, (JSerObject, dict, list)):
                    stack.append(k)
                if isinstance(v, (JSerObject, dict, list)):
                    stack.append(v)
        elif isinstance(cur, list):
            oid = id(cur)
            if oid in seen:
                continue
            seen.add(oid)
            for item in cur:
                if isinstance(item, (JSerObject, dict, list)):
                    stack.append(item)
    return found

def _extract_encrypted_version(data: bytes) -> tuple[int | None, int | None]:
    if len(data) >= 10:
        major, minor = struct.unpack_from(">2i", data, 2)
        if 0 <= major <= 100 and 0 <= minor <= 100:
            return major, minor
    return None, None

def _connector_owner_id(conn_obj: Any, block_id_by_obj: dict[int, str]) -> str:
    if not isinstance(conn_obj, JSerObject):
        return _as_str(conn_obj)
    owner = conn_obj.fields.get("fOwner")
    if isinstance(owner, JSerObject):
        if id(owner) in block_id_by_obj:
            return block_id_by_obj[id(owner)]
        # InputIfcFigure / OutputIfcFigure -> fBlockConnector -> fOwner
        bc = owner.fields.get("fBlockConnector")
        if isinstance(bc, JSerObject):
            bowner = bc.fields.get("fOwner")
            if isinstance(bowner, JSerObject):
                if id(bowner) in block_id_by_obj:
                    return block_id_by_obj[id(bowner)]
                bid = _format_block_id(bowner)
                if bid:
                    return bid
        # Fallback if owner itself is a block object
        bid = _format_block_id(owner)
        if bid:
            return bid
        return _as_str(owner.fields.get("fID") or owner.fields.get("fName") or "")
    return _as_str(owner)
