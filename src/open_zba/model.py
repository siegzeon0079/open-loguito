"""Unified pure-stdlib domain model for Siemens LOGO!Soft Comfort projects."""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Any

from open_zba.diagnostics import Diagnostic
from open_zba.redact import REDACTED_NONE, REDACTED_SET, redact_mapping, redact_secret

_MAX_JSON_SAFE_DEPTH = 32
_RTF_DEST_RE = re.compile(r"\{\\\*(?:[^{}]|\{[^{}]*\})*\}")
_RTF_HEX_RE = re.compile(r"\\'([0-9a-fA-F]{2})")
_RTF_CTRL_RE = re.compile(r"\\[a-zA-Z]+-?\d* ?")


def rtf_to_plain_text(value: Any) -> str:
    """Safely convert an RTF string (or fallback value) into readable plain text.

    Pure stdlib, never raises on malformed RTF, and preserves ASCII/Latin text.
    """
    if value is None:
        return ""
    if not isinstance(value, str):
        text = str(_json_safe(value))
    else:
        text = value
    if not text:
        return ""
    if not text.lstrip().startswith("{\\rtf"):
        return text.replace("\x00", "").strip()
    # Iteratively drop destination groups {\*\...}
    cleaned = text
    for _ in range(4):
        updated = _RTF_DEST_RE.sub("", cleaned)
        if updated == cleaned:
            break
        cleaned = updated
    # Drop font/color/stylesheet headers when well-formed
    cleaned = re.sub(r"\{\\(?:fonttbl|colortbl|stylesheet|info)(?:[^{}]|\{[^{}]*\})*\}", "", cleaned)
    # Convert line breaks & common escapes before stripping generic control words
    cleaned = cleaned.replace("\\par", "\n").replace("\\line", "\n").replace("\\tab", "\t")
    cleaned = cleaned.replace("\\{", "{").replace("\\}", "}").replace("\\\\", "\\")
    cleaned = _RTF_HEX_RE.sub(lambda m: bytes.fromhex(m.group(1)).decode("cp1252", errors="replace"), cleaned)
    cleaned = _RTF_CTRL_RE.sub("", cleaned)
    cleaned = cleaned.replace("{", "").replace("}", "").replace("\x00", "")
    return "\n".join(line.strip() for line in cleaned.splitlines() if line.strip())


def _json_safe(val: Any, *, _depth: int = 0, _seen: set[int] | None = None) -> Any:
    """Convert non-JSON-native values to depth-bounded, cycle-safe JSON primitives."""
    if val is None or isinstance(val, (str, int, float, bool)):
        return val
    if isinstance(val, (bytes, bytearray)):
        return val.hex()
    cname = getattr(val, "class_name", None)
    if cname:
        name = getattr(val, "name", None)
        if isinstance(name, str) and name:
            return f"<{cname}.{name}>"
        return f"<{cname}>"
    if _depth >= _MAX_JSON_SAFE_DEPTH:
        return "<max-depth>"
    seen = set() if _seen is None else _seen
    oid = id(val)
    if oid in seen:
        return "<cycle>"
    if isinstance(val, dict):
        seen.add(oid)
        try:
            return {
                str(k): _json_safe(v, _depth=_depth + 1, _seen=seen)
                for k, v in val.items()
            }
        finally:
            seen.discard(oid)
    if isinstance(val, (list, tuple)):
        seen.add(oid)
        try:
            return [_json_safe(v, _depth=_depth + 1, _seen=seen) for v in val]
        finally:
            seen.discard(oid)
    return str(val)


@dataclass(slots=True)
class VersionInfo:
    """LOGO!Soft Comfort project version metadata."""

    major: int | None = None
    minor: int | None = None
    build: str = ""
    revision: str = ""
    build_time: str = ""
    zoom_percent: int | None = None
    figure_count: int | None = None

    def to_dict(self) -> dict[str, Any]:
        return {
            "major": self.major,
            "minor": self.minor,
            "build": self.build,
            "revision": self.revision,
            "build_time": self.build_time,
            "zoom_percent": self.zoom_percent,
            "figure_count": self.figure_count,
        }


@dataclass(slots=True)
class Position:
    """2D diagram coordinate."""

    x: int = 0
    y: int = 0

    def to_dict(self) -> dict[str, int]:
        return {"x": self.x, "y": self.y}


@dataclass(slots=True)
class TimerParam:
    """Extracted timer block parameter metadata."""

    block_id: str = ""
    param_time: Any = None
    passed_time: Any = None
    available_time_units: Any = None

    def to_dict(self) -> dict[str, Any]:
        return {
            "block_id": self.block_id,
            "param_time": _json_safe(self.param_time),
            "passed_time": _json_safe(self.passed_time),
            "available_time_units": _json_safe(self.available_time_units),
        }


@dataclass(slots=True)
class CounterParam:
    """Extracted counter block parameter metadata."""

    block_id: str = ""
    count: Any = None
    min_value: Any = None
    max_value: Any = None
    start_value: Any = None
    on_threshold: Any = None
    off_threshold: Any = None
    mode: Any = None
    long_counter: Any = None

    def to_dict(self) -> dict[str, Any]:
        return {
            "block_id": self.block_id,
            "count": _json_safe(self.count),
            "min_value": _json_safe(self.min_value),
            "max_value": _json_safe(self.max_value),
            "start_value": _json_safe(self.start_value),
            "on_threshold": _json_safe(self.on_threshold),
            "off_threshold": _json_safe(self.off_threshold),
            "mode": _json_safe(self.mode),
            "long_counter": _json_safe(self.long_counter),
        }


@dataclass(slots=True)
class PidParam:
    """Extracted PID controller block parameter metadata."""

    block_id: str = ""
    loop_gain: Any = None
    integral_timer: Any = None
    sample_timer: Any = None
    setpoint: Any = None
    manual_output: Any = None
    direction: Any = None
    decimal_place: Any = None

    def to_dict(self) -> dict[str, Any]:
        return {
            "block_id": self.block_id,
            "loop_gain": _json_safe(self.loop_gain),
            "integral_timer": _json_safe(self.integral_timer),
            "sample_timer": _json_safe(self.sample_timer),
            "setpoint": _json_safe(self.setpoint),
            "manual_output": _json_safe(self.manual_output),
            "direction": _json_safe(self.direction),
            "decimal_place": _json_safe(self.decimal_place),
        }


@dataclass(slots=True)
class MessageText:
    """Extracted Message Text block metadata."""

    block_id: str = ""
    text_id: Any = None
    char_set: Any = None
    show_dest: Any = None
    show_on_web_server: Any = None
    ticker_type: Any = None
    message_line_rtf: Any = None
    priority: Any = None
    ack: Any = None
    lines: list[str] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return {
            "block_id": self.block_id,
            "text_id": _json_safe(self.text_id),
            "char_set": _json_safe(self.char_set),
            "show_dest": _json_safe(self.show_dest),
            "show_on_web_server": _json_safe(self.show_on_web_server),
            "ticker_type": _json_safe(self.ticker_type),
            "message_line_rtf": _json_safe(self.message_line_rtf),
            "priority": _json_safe(self.priority),
            "ack": _json_safe(self.ack),
            "lines": list(self.lines),
            "plain_text": rtf_to_plain_text(self.message_line_rtf),
        }


@dataclass(slots=True)
class VmMapping:
    """Parameter-to-VM mapping entry."""

    address: Any = None
    length: Any = None
    param_item: Any = None

    def to_dict(self) -> dict[str, Any]:
        return {
            "address": _json_safe(self.address),
            "length": _json_safe(self.length),
            "param_item": _json_safe(self.param_item),
        }


@dataclass(slots=True)
class BlockNode:
    """A single FBD/KOP/UDF function block."""

    id: str
    opcode: str = ""
    name: str = ""
    comment: str = ""
    position: Position | None = None
    params: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "opcode": self.opcode,
            "name": self.name,
            "comment": self.comment,
            "position": self.position.to_dict() if self.position else None,
            "params": redact_mapping(self.params),
        }


@dataclass(slots=True)
class ConnectionEdge:
    """Directed connection between two blocks/pins."""

    source_block: str = ""
    source_pin: str = ""
    target_block: str = ""
    target_pin: str = ""
    negate: bool = False
    kind: str = "wire"
    is_cut: bool = False

    def to_dict(self) -> dict[str, Any]:
        return {
            "source_block": self.source_block,
            "source_pin": self.source_pin,
            "target_block": self.target_block,
            "target_pin": self.target_pin,
            "negate": self.negate,
            "kind": self.kind,
            "is_cut": self.is_cut,
        }


@dataclass(slots=True)
class CommentNote:
    """Free-text diagram comment figure."""

    text: str
    position: Position | None = None

    def to_dict(self) -> dict[str, Any]:
        return {
            "text": self.text,
            "position": self.position.to_dict() if self.position else None,
        }


@dataclass(slots=True)
class Diagram:
    """A single FBD, KOP (LAD), or UDF diagram."""

    kind: str = "fbd"
    name: str = ""
    blocks: list[BlockNode] = field(default_factory=list)
    connections: list[ConnectionEdge] = field(default_factory=list)
    comments: list[CommentNote] = field(default_factory=list)
    cut_connectors: list[dict[str, Any]] = field(default_factory=list)
    power_rails: list[dict[str, Any]] = field(default_factory=list)
    timers: list[TimerParam] = field(default_factory=list)
    counters: list[CounterParam] = field(default_factory=list)
    pids: list[PidParam] = field(default_factory=list)
    messages: list[MessageText] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return {
            "kind": self.kind,
            "name": self.name,
            "blocks": [b.to_dict() for b in self.blocks],
            "connections": [c.to_dict() for c in self.connections],
            "comments": [c.to_dict() for c in self.comments],
            "cut_connectors": list(self.cut_connectors),
            "power_rails": list(self.power_rails),
            "timers": [t.to_dict() for t in self.timers],
            "counters": [c.to_dict() for c in self.counters],
            "pids": [p.to_dict() for p in self.pids],
            "messages": [m.to_dict() for m in self.messages],
        }


@dataclass(slots=True)
class UdfBlock:
    """User-defined function block parsed from ``.lma`` XML."""

    guid_value: str = ""
    identifier: str = ""
    comments: str = ""
    version: str = ""
    block_number: str = ""
    in_counter: str = ""
    out_counter: str = ""
    validity: str = ""
    blocks: list[BlockNode] = field(default_factory=list)
    connectors: list[dict[str, Any]] = field(default_factory=list)
    in_connectors: list[dict[str, Any]] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return {
            "guid_value": self.guid_value,
            "identifier": self.identifier,
            "comments": self.comments,
            "version": self.version,
            "block_number": self.block_number,
            "in_counter": self.in_counter,
            "out_counter": self.out_counter,
            "validity": self.validity,
            "blocks": [b.to_dict() for b in self.blocks],
            "connectors": list(self.connectors),
            "in_connectors": list(self.in_connectors),
        }


@dataclass(slots=True)
class NetworkDevice:
    """A single device node inside a ``.lnp`` / ``.mnp`` network project."""

    id: str = ""
    name: str = ""
    type: str = ""
    dynamic_connection_number: str = ""
    diagram: str = ""
    ip: str = ""
    subnet: str = ""
    gateway: str = ""
    position: Position | None = None

    def to_dict(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "name": self.name,
            "type": self.type,
            "dynamic_connection_number": self.dynamic_connection_number,
            "diagram": self.diagram,
            "ip": self.ip,
            "subnet": self.subnet,
            "gateway": self.gateway,
            "position": self.position.to_dict() if self.position else None,
        }


@dataclass(slots=True)
class HardwareProfile:
    """Controller hardware profile, IP configuration, and I/O utilization summary."""

    model: str = ""
    family: str = ""
    ip: str = ""
    subnet: str = ""
    gateway: str = ""
    mac: str = ""
    cloud_enabled: bool = False
    io_summary: dict[str, dict[str, Any]] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return {
            "model": self.model,
            "family": self.family,
            "ip": self.ip,
            "subnet": self.subnet,
            "gateway": self.gateway,
            "mac": self.mac,
            "cloud_enabled": bool(self.cloud_enabled),
            "io_summary": _json_safe(self.io_summary),
        }


@dataclass(slots=True)
class EthernetConnection:
    """Configured Ethernet / S7 / Modbus TCP connection and VM transfers."""

    name: str = ""
    role: str = ""  # "Client" | "Server"
    local_tsap: str = ""
    remote_tsap: str = ""
    remote_ip: str = ""
    protocol: str = "S7"
    transfers: list[dict[str, Any]] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return {
            "name": self.name,
            "role": self.role,
            "local_tsap": self.local_tsap,
            "remote_tsap": self.remote_tsap,
            "remote_ip": self.remote_ip,
            "protocol": self.protocol,
            "transfers": _json_safe(self.transfers),
        }


@dataclass(slots=True)
class DrawingHistoryEntry:
    """A single drawing revision history record."""

    author: str = ""
    date: str = ""
    comment: str = ""
    raw: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return {
            "author": self.author,
            "date": self.date,
            "comment": self.comment,
            "raw": redact_mapping(self.raw),
        }


@dataclass(slots=True)
class ProjectDossier:
    """Top-level unified inspection result for any LOGO!Soft Comfort file."""

    path: str
    format_id: str
    metadata_only: bool = False
    version: VersionInfo = field(default_factory=VersionInfo)
    hardware: str = ""
    diagnostics: list[Diagnostic] = field(default_factory=list)
    diagrams: list[Diagram] = field(default_factory=list)
    udfs: list[UdfBlock] = field(default_factory=list)
    network_devices: list[NetworkDevice] = field(default_factory=list)
    network_connectors: list[dict[str, Any]] = field(default_factory=list)
    settings: dict[str, Any] = field(default_factory=dict)
    vm_mappings: list[VmMapping] = field(default_factory=list)
    history: list[DrawingHistoryEntry] = field(default_factory=list)
    hardware_profile: HardwareProfile | None = None
    ethernet_connections: list[EthernetConnection] = field(default_factory=list)

    def summary_counts(self) -> dict[str, int]:
        """Compute summary entity counts across diagrams, UDFs, and network devices."""
        blocks = sum(len(d.blocks) for d in self.diagrams) + sum(len(u.blocks) for u in self.udfs)
        connections = sum(len(d.connections) for d in self.diagrams)
        comments = sum(len(d.comments) for d in self.diagrams)
        return {
            "diagrams": len(self.diagrams),
            "blocks": blocks,
            "connections": connections,
            "comments": comments,
            "vm_mappings": len(self.vm_mappings),
            "udfs": len(self.udfs),
            "network_devices": len(self.network_devices),
            "ethernet_connections": len(self.ethernet_connections),
            "diagnostics": len(self.diagnostics),
        }

    def to_dict(self) -> dict[str, Any]:
        """Serialize dossier to a JSON-safe dictionary with mandatory secret redaction."""
        safe_settings: dict[str, Any] = {}
        for k, v in self.settings.items():
            if isinstance(v, dict):
                safe_settings[k] = redact_mapping(v)
            elif any(s in k.lower() for s in ("password", "uploadpsw")):
                safe_settings[k] = v if v in (REDACTED_SET, REDACTED_NONE) else redact_secret(v)
            else:
                safe_settings[k] = v

        return {
            "path": self.path,
            "format_id": self.format_id,
            "metadata_only": self.metadata_only,
            "version": self.version.to_dict(),
            "hardware": self.hardware,
            "counts": self.summary_counts(),
            "diagnostics": [d.to_dict() for d in self.diagnostics],
            "diagrams": [d.to_dict() for d in self.diagrams],
            "udfs": [u.to_dict() for u in self.udfs],
            "network_devices": [n.to_dict() for n in self.network_devices],
            "network_connectors": list(self.network_connectors),
            "settings": safe_settings,
            "vm_mappings": [v.to_dict() for v in self.vm_mappings],
            "history": [h.to_dict() for h in self.history],
            "hardware_profile": self.hardware_profile.to_dict() if self.hardware_profile else None,
            "ethernet_connections": [e.to_dict() for e in self.ethernet_connections],
        }
