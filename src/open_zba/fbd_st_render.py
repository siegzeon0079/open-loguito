"""ST declaration and program rendering mixin."""

from __future__ import annotations

from open_zba.fbd_st_common import _safe_comment
from open_zba.fbd_st_helpers import (
    _diagram_name,
    _is_udf_diagram,
    _natural_ident_key,
    _topo_order,
)


class _StRenderMixin:
    def _var_section_lines(self, section: str) -> list[str]:
        syms = [s for s in self.symbols.values() if s.section == section]
        if not syms:
            return []
        lines = [section]
        for sym in sorted(syms, key=lambda s: _natural_ident_key(s.name)):
            ann = f" (* {'; '.join(sym.annotations)} *)" if sym.annotations else ""
            lines.append(f"    {sym.name} : {sym.type_name};{ann}")
        lines.append("END_VAR")
        return lines

    def render(self, *, include_header: bool = True) -> str:
        self.register_declarations()
        empty = not self.diagram.blocks
        name = _diagram_name(self.diagram, empty=empty)
        is_fb = _is_udf_diagram(self.diagram)
        body_lines: list[str] = []
        if not empty:
            ordered = _topo_order(self.diagram.blocks, self.edges)
            for block in ordered:
                body_lines.extend(self._statement_for(block))

        has_decls = any(
            s.section in ("VAR_INPUT", "VAR_OUTPUT", "VAR") for s in self.symbols.values()
        )
        lines: list[str] = []
        if include_header:
            lines.append("(* open-loguito IEC 61131-3 Structured Text *)")
            disp_name = _safe_comment(self.diagram.name) or name
            kind = _safe_comment(self.diagram.kind) or "fbd"
            lines.append(f"(* Diagram: {disp_name} (kind={kind}) *)")
        if empty:
            lines.append("(* Empty diagram: no blocks *)")
        if is_fb:
            lines.append(f"FUNCTION_BLOCK {name}")
        else:
            lines.append(f"PROGRAM {name}")

        if has_decls:
            lines.append("")
            for section in ("VAR_INPUT", "VAR_OUTPUT", "VAR"):
                section_lines = self._var_section_lines(section)
                if section_lines:
                    lines.extend(section_lines)

        lines.append("")
        if body_lines:
            lines.extend(f"    {line}" for line in body_lines)
        elif empty:
            lines.append("    (* No logic to lower *)")

        if is_fb:
            lines.append("END_FUNCTION_BLOCK")
        else:
            lines.append("END_PROGRAM")
        return "\n".join(lines).rstrip() + "\n"
