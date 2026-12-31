"""Project-level domain model types."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from open_zba.diagnostics import Diagnostic
from open_zba.model_diagram import BlockNode, Diagram, Position, VersionInfo, VmMapping
from open_zba.model_helpers import _json_safe
from open_zba.redact import REDACTED_NONE, REDACTED_SET, redact_mapping, redact_secret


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
