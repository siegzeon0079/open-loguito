"""ST symbol registration mixin."""

from __future__ import annotations

from open_zba.fbd_st_common import (
    _ANALOG_OPCODES,
    _BOOL_ANALOG_OPCODES,
    _FALSE_CONST_OPCODES,
    _FB_OPCODES,
    _GATE_OPCODES,
    _INPUT_BOOL_OPCODES,
    _INPUT_INT_OPCODES,
    _KOP_COIL_OPCODES,
    _KOP_CONTACT_OPCODES,
    _MARKER_BOOL_OPCODES,
    _MARKER_INT_OPCODES,
    _OUTPUT_BOOL_OPCODES,
    _OUTPUT_INT_OPCODES,
    _TRUE_CONST_OPCODES,
    _Symbol,
)
from open_zba.fbd_st_helpers import (
    _block_annotations,
    _compound_operand,
    _fb_type_name,
    _opcode,
    _operand_section_type,
    _sanitize_ident,
)
from open_zba.model import BlockNode


class _StRegistrationMixin:
    def _ensure_symbol(
        self,
        raw_name: str,
        section: str,
        type_name: str,
        fallback: str = "V",
    ) -> _Symbol:
        base = _sanitize_ident(raw_name, fallback=fallback)
        existing = self.symbol_by_lower.get(base.lower())
        if existing is not None and existing.section == section and existing.type_name == type_name:
            return existing
        name = base
        suffix = 2
        while name.lower() in self.symbol_by_lower:
            name = f"{base}_{suffix}"
            suffix += 1
        sym = _Symbol(name=name, section=section, type_name=type_name)
        self.symbols[name] = sym
        self.symbol_by_lower[name.lower()] = sym
        return sym

    def _register(self, block: BlockNode, raw_name: str, section: str, type_name: str) -> _Symbol:
        sym = self._ensure_symbol(raw_name, section, type_name, fallback="V")
        for ann in _block_annotations(self.diagram, block, sym.name):
            sym.add_annotation(ann)
        return sym

    def _infer_udf_io_type(self, block: BlockNode, *, is_output: bool) -> str:
        analog_partners = (
            _INPUT_INT_OPCODES
            | _OUTPUT_INT_OPCODES
            | {"AMPLIFIER", "AMATH", "AMUX", "PI"}
        )
        for edge in self.edges:
            other_id = edge.source_block if is_output else edge.target_block
            if (edge.target_block if is_output else edge.source_block) != block.id:
                continue
            other = self.by_id.get(other_id)
            if other is not None and _opcode(other) in analog_partners:
                return "INT"
        return "BOOL"

    def _contact_instance_ref(self, raw_operand: str) -> str:
        base = _sanitize_ident(raw_operand, fallback="V").lower()
        for block_id, inst_name in self.block_instance.items():
            if inst_name.lower() != base:
                continue
            block = self.by_id.get(block_id)
            if block is None:
                return f"{inst_name}.Q"
            return f"{inst_name}.{self._output_pin(block, '')}"
        return ""

    def _register_block(self, block: BlockNode) -> None:
        op = _opcode(block)
        if not op and block.id not in self.by_id:
            return
        if op in ("POWER_RAIL",) or op in _TRUE_CONST_OPCODES or op in _FALSE_CONST_OPCODES:
            return

        if op in _KOP_CONTACT_OPCODES:
            raw = _compound_operand(block)
            instance_ref = self._contact_instance_ref(raw)
            if instance_ref:
                self.kop_operand[block.id] = instance_ref
                return
            base_name = _sanitize_ident(raw, fallback="V")
            existing = self.symbol_by_lower.get(base_name.lower())
            if existing is not None:
                for ann in _block_annotations(self.diagram, block, existing.name):
                    existing.add_annotation(ann)
                self.kop_operand[block.id] = existing.name
                return
            section, typ = _operand_section_type(
                raw, default_output=False, analog=op == "ANALOG_CONTACT"
            )
            sym = self._register(block, raw, section, typ)
            self.kop_operand[block.id] = sym.name
            return

        if op in _KOP_COIL_OPCODES:
            raw = _compound_operand(block)
            section, typ = _operand_section_type(
                raw, default_output=True, analog=op == "ANALOG_COIL"
            )
            sym = self._register(block, raw, section, typ)
            self.kop_operand[block.id] = sym.name
            self.block_symbol[block.id] = sym.name
            return

        if op in _INPUT_BOOL_OPCODES or op in _INPUT_INT_OPCODES:
            if op == "UDF_IN":
                typ = self._infer_udf_io_type(block, is_output=False)
            else:
                typ = "INT" if op in _INPUT_INT_OPCODES else "BOOL"
            sym = self._register(block, block.id, "VAR_INPUT", typ)
            self.block_symbol[block.id] = sym.name
            return

        if op in _OUTPUT_BOOL_OPCODES or op in _OUTPUT_INT_OPCODES:
            if op == "UDF_OUT":
                typ = self._infer_udf_io_type(block, is_output=True)
            else:
                typ = "INT" if op in _OUTPUT_INT_OPCODES else "BOOL"
            sym = self._register(block, block.id, "VAR_OUTPUT", typ)
            self.block_symbol[block.id] = sym.name
            return

        if op in _MARKER_BOOL_OPCODES or op in _MARKER_INT_OPCODES:
            typ = "INT" if op in _MARKER_INT_OPCODES else "BOOL"
            sym = self._register(block, block.id, "VAR", typ)
            self.block_symbol[block.id] = sym.name
            return

        if op == "CLOCK":
            sym = self._register(block, block.id, "VAR", "BOOL")
            self.block_symbol[block.id] = sym.name
            return

        if op in _FB_OPCODES or (op not in _GATE_OPCODES and op not in _ANALOG_OPCODES):
            sym = self._register(block, block.id, "VAR", _fb_type_name(op))
            self.block_instance[block.id] = sym.name
            return

        # Pure boolean gates and Tier 2 analog/math assignment results.
        if op in _ANALOG_OPCODES and op not in _BOOL_ANALOG_OPCODES:
            typ = "INT"
        else:
            typ = "BOOL"
        sym = self._register(block, block.id, "VAR", typ)
        self.block_symbol[block.id] = sym.name

    def register_declarations(self) -> None:
        ordered = sorted(self.by_id.values(), key=lambda b: b.id)
        for block in ordered:
            if _opcode(block) not in _KOP_CONTACT_OPCODES:
                self._register_block(block)
        for block in ordered:
            if _opcode(block) in _KOP_CONTACT_OPCODES:
                self._register_block(block)
