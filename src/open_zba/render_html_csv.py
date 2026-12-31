"""Hardware inventory CSV generation for HTML dossiers."""

from __future__ import annotations

import csv
import io

from open_zba.model import ProjectDossier
from open_zba.render_hardware import csv_safe_cell


def build_hardware_csv(dossier: ProjectDossier) -> str:
    """Build an ISA-101.01 Section 3g ``hardware.csv`` string for ``dossier``."""
    buf = io.StringIO()
    writer = csv.writer(buf)

    def safe_row(row: list[object]) -> list[object]:
        return [csv_safe_cell(cell) for cell in row]

    writer.writerow(["Name", "Model", "Category", "Address", "Details"])
    if dossier.hardware:
        writer.writerow(
            safe_row(
                [
                    dossier.path.rsplit("/", 1)[-1] or "LOGO",
                    dossier.hardware,
                    "CPU",
                    "-",
                    f"Format: {dossier.format_id.upper()}",
                ]
            )
        )
    for dev in dossier.network_devices:
        writer.writerow(
            safe_row(
                [
                    dev.name or dev.id,
                    dev.type or "LOGO",
                    "DEVICE",
                    dev.ip or "-",
                    f"Subnet: {dev.subnet or '-'} Gateway: {dev.gateway or '-'}",
                ]
            )
        )
    for ec in dossier.ethernet_connections:
        writer.writerow(
            safe_row(
                [
                    ec.name or "Conn",
                    ec.protocol or "S7",
                    f"ETH_{ec.role.upper() or 'PEER'}",
                    ec.remote_ip or "-",
                    f"Local TSAP: {ec.local_tsap or '-'} Remote TSAP: {ec.remote_tsap or '-'} Transfers: {len(ec.transfers)}",
                ]
            )
        )
    return buf.getvalue()
