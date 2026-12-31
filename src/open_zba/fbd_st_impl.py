"""ST lowering entry points and composed lowering implementation."""

from __future__ import annotations

from pathlib import Path

from open_zba.fbd_st_common import Project, _safe_comment, _Symbol
from open_zba.fbd_st_expressions import _StExpressionMixin
from open_zba.fbd_st_helpers import _dedupe_edges
from open_zba.fbd_st_register import _StRegistrationMixin
from open_zba.fbd_st_render import _StRenderMixin
from open_zba.fbd_st_statements import _StStatementMixin
from open_zba.model import BlockNode, ConnectionEdge, Diagram


class _StLowerer(
    _StRegistrationMixin, _StExpressionMixin, _StStatementMixin, _StRenderMixin
):
    def __init__(self, diagram: Diagram) -> None:
        self.diagram = diagram
        self.by_id: dict[str, BlockNode] = {b.id: b for b in diagram.blocks}
        self.edges = _dedupe_edges(diagram.connections, self.by_id)
        self.incoming: dict[str, list[ConnectionEdge]] = {}
        for edge in self.edges:
            self.incoming.setdefault(edge.target_block, []).append(edge)

        self.symbols: dict[str, _Symbol] = {}
        self.symbol_by_lower: dict[str, _Symbol] = {}
        self.block_symbol: dict[str, str] = {}
        self.block_instance: dict[str, str] = {}
        self.kop_operand: dict[str, str] = {}

def lower_diagram_to_st(diagram: Diagram) -> str:
    """Lower a single LOGO! ``Diagram`` into deterministic IEC 61131-3 ST text."""
    return _StLowerer(diagram).render(include_header=True)

def export_project_st(project: Project) -> str:
    """Lower all diagrams in a ``ProjectDossier`` into one deterministic ST export."""
    file_name = _safe_comment(Path(project.path).name if project.path else "project")
    version = project.version
    if version.major is not None and version.minor is not None:
        ver_text = f"{version.major}.{version.minor}"
    else:
        ver_text = "unknown"
    hardware = _safe_comment(project.hardware) or "unknown"
    format_id = _safe_comment(project.format_id) or "unknown"

    lines = [
        "(* open-loguito IEC 61131-3 Structured Text export *)",
        f"(* File: {file_name} *)",
        f"(* Format: {format_id}; Version: {ver_text}; Hardware: {hardware} *)",
        "",
    ]
    diagrams = project.diagrams or []
    if not diagrams:
        lines.append("(* No diagrams found in project *)")
        return "\n".join(lines).rstrip() + "\n"

    total = len(diagrams)
    for idx, diagram in enumerate(diagrams, start=1):
        banner_name = _safe_comment(diagram.name) or f"Diagram {idx}"
        lines.append("(* ============================================================ *)")
        lines.append(f"(* Diagram {idx} of {total}: {banner_name} *)")
        lines.append("(* ============================================================ *)")
        rendered = _StLowerer(diagram).render(include_header=False).rstrip()
        lines.extend(rendered.splitlines())
        lines.append("")
    return "\n".join(lines).rstrip() + "\n"
