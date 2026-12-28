"""Clean-room static lint advisories for Siemens LOGO! diagrams."""

from __future__ import annotations

import re

from open_zba.diagnostics import Diagnostic
from open_zba.model import Diagram, ProjectDossier

OA010_AI_DI_PIN_OVERLAP = "OA010"

_ADDR_RE = re.compile(r"^(AI|I)(\d+)$", re.IGNORECASE)


def _used_io_pins(diagram: Diagram) -> tuple[set[int], set[int]]:
    ai_pins: set[int] = set()
    di_pins: set[int] = set()
    for block in diagram.blocks:
        op = (block.opcode or "").upper()
        if op not in {"AI", "I"}:
            continue
        m = _ADDR_RE.match((block.id or "").strip())
        if m:
            kind, num_s = m.group(1).upper(), m.group(2)
            num = int(num_s)
            if kind == "AI":
                ai_pins.add(num)
            else:
                di_pins.add(num)
    return ai_pins, di_pins


def check_ai_di_pin_overlap(diagram: Diagram) -> list[Diagnostic]:
    """Emit OA010 when a diagram uses both on-board AI and shared DI terminals.

    On 12/24RCE and 24CE base modules:
    - AI1–AI2 share terminals with I7–I8.
    - AI3–AI4 share terminals with I1–I2.
    """
    ai_pins, di_pins = _used_io_pins(diagram)
    findings: list[Diagnostic] = []
    location = diagram.name or ""

    ai_12 = sorted(ai_pins & {1, 2})
    di_78 = sorted(di_pins & {7, 8})
    if ai_12 and di_78:
        ai_txt = ", ".join(f"AI{n}" for n in ai_12)
        di_txt = ", ".join(f"I{n}" for n in di_78)
        findings.append(
            Diagnostic(
                code=OA010_AI_DI_PIN_OVERLAP,
                severity="WARNING",
                message=(
                    f"On-board pin overlap: diagram uses {ai_txt} and {di_txt}. "
                    "On 12/24RCE and 24CE base modules, AI1–AI2 share terminals I7–I8."
                ),
                location=location,
            )
        )

    ai_34 = sorted(ai_pins & {3, 4})
    di_12 = sorted(di_pins & {1, 2})
    if ai_34 and di_12:
        ai_txt = ", ".join(f"AI{n}" for n in ai_34)
        di_txt = ", ".join(f"I{n}" for n in di_12)
        findings.append(
            Diagnostic(
                code=OA010_AI_DI_PIN_OVERLAP,
                severity="WARNING",
                message=(
                    f"On-board pin overlap: diagram uses {ai_txt} and {di_txt}. "
                    "On 12/24RCE and 24CE base modules, AI3–AI4 share terminals I1–I2."
                ),
                location=location,
            )
        )

    return findings


def lint_dossier(dossier: ProjectDossier) -> list[Diagnostic]:
    """Run all static lint rules across every diagram in a dossier."""
    findings: list[Diagnostic] = []
    for diagram in dossier.diagrams:
        findings.extend(check_ai_di_pin_overlap(diagram))
    return findings
