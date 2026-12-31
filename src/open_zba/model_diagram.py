"""Diagram-level domain model types."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from open_zba.model_helpers import _json_safe, rtf_to_plain_text
from open_zba.redact import redact_mapping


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
