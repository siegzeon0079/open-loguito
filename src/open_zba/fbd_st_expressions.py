"""ST signal and expression-building mixin."""

from __future__ import annotations

from open_zba.fbd_st_common import (
    _FALSE_CONST_OPCODES,
    _KOP_CONTACT_OPCODES,
    _OUTPUT_PINS,
    _PIN_ALIASES,
    _PIN_DEFAULTS,
    _TRUE_CONST_OPCODES,
    _scalar_text,
)
from open_zba.fbd_st_helpers import _compound_operand, _opcode, _sanitize_ident
from open_zba.model import BlockNode, ConnectionEdge


class _StExpressionMixin:
    def _source_ref(self, block_id: str, source_pin: str = "", visiting: frozenset[str] = frozenset()) -> str:
        block = self.by_id.get(block_id)
        if block is None:
            return _sanitize_ident(block_id, fallback="UNKNOWN")
        op = _opcode(block)
        if op in _TRUE_CONST_OPCODES or op == "POWER_RAIL":
            return "TRUE"
        if op in _FALSE_CONST_OPCODES:
            return "FALSE"
        if op in _KOP_CONTACT_OPCODES:
            return self._contact_expr(block, visiting)
        if block_id in self.kop_operand:
            return self.kop_operand[block_id]
        if block_id in self.block_symbol:
            return self.block_symbol[block_id]
        if block_id in self.block_instance:
            return f"{self.block_instance[block_id]}.{self._output_pin(block, source_pin)}"
        return _sanitize_ident(block_id, fallback="UNKNOWN")

    def _output_pin(self, block: BlockNode, source_pin: str) -> str:
        op = _opcode(block)
        raw_pin = _scalar_text(source_pin)
        if raw_pin:
            pin = _sanitize_ident(raw_pin, fallback="")
            if pin:
                return pin.upper()
        return _OUTPUT_PINS.get(op, "Q")

    def _edge_expr(self, edge: ConnectionEdge, visiting: frozenset[str] = frozenset()) -> str:
        expr = self._source_ref(edge.source_block, _scalar_text(edge.source_pin), visiting)
        if edge.negate:
            return f"NOT ({expr})"
        return expr

    def _combine(self, op: str, exprs: list[str]) -> str:
        flat: list[str] = []
        seen: set[str] = set()
        for expr in exprs:
            if not expr or expr in seen:
                continue
            seen.add(expr)
            flat.append(expr)
        if not flat:
            return "TRUE" if op == "AND" else "FALSE"
        if len(flat) == 1:
            return flat[0]
        wrapped: list[str] = []
        for expr in flat:
            if " AND " in expr or " OR " in expr or " XOR " in expr:
                wrapped.append(f"({expr})")
            else:
                wrapped.append(expr)
        return f" {op} ".join(wrapped)

    def _and_expr(self, exprs: list[str]) -> str:
        return self._combine("AND", exprs)

    def _or_expr(self, exprs: list[str]) -> str:
        return self._combine("OR", exprs)

    def _xor_expr(self, exprs: list[str]) -> str:
        return self._combine("XOR", exprs)

    def _contact_expr(self, block: BlockNode, visiting: frozenset[str]) -> str:
        operand = self.kop_operand.get(block.id) or _sanitize_ident(
            _compound_operand(block), fallback="V"
        )
        term = f"NOT ({operand})" if _opcode(block) == "NC_CONTACT" else operand
        if block.id in visiting:
            return term
        ins = self.incoming.get(block.id, [])
        if not ins:
            return term
        next_visiting = visiting | {block.id}
        in_exprs = [self._edge_expr(edge, next_visiting) for edge in ins]
        base = self._or_expr(in_exprs)
        if base == "TRUE":
            return term
        if term == "TRUE":
            return base
        return self._and_expr([base, term])

    def _gate_expr(self, block: BlockNode) -> str:
        ins = self.incoming.get(block.id, [])
        in_exprs = [self._edge_expr(edge) for edge in ins]
        op = _opcode(block)
        if op in ("AND", "AND&"):
            return self._and_expr(in_exprs)
        if op == "OR":
            return self._or_expr(in_exprs)
        if op == "XOR":
            return self._xor_expr(in_exprs)
        if op == "NOT":
            inner = in_exprs[0] if in_exprs else "FALSE"
            return f"NOT ({inner})"
        if op in ("NAND", "NAND&"):
            return f"NOT ({self._and_expr(in_exprs)})"
        if op == "NOR":
            return f"NOT ({self._or_expr(in_exprs)})"
        return in_exprs[0] if in_exprs else "FALSE"

    def _input_exprs(self, block: BlockNode) -> list[str]:
        return [self._edge_expr(edge) for edge in self.incoming.get(block.id, [])]

    def _analog_expr(self, block: BlockNode, params: dict[str, str]) -> str:
        op = _opcode(block)
        ins = self._input_exprs(block)
        x = ins[0] if ins else "0"
        if op == "AMPLIFIER":
            gain = params.get("gain", "1")
            offset = params.get("offset", "0")
            return f"({x} * {gain}) + {offset}"
        if op == "ACMP":
            on_v = params.get("on", "0")
            return f"({x} >= {on_v})"
        if op == "ATHR":
            on_v = params.get("on", "0")
            return f"({x} >= {on_v})"
        if op == "AMUX":
            return params.get("v1", x)
        if op == "AMATH":
            return params.get("formula", params.get("v1", x))
        if op == "PI":
            kc = params.get("kc", "1")
            sp = params.get("sp", "0")
            return f"({x} * {kc}) + {sp}"
        return x

    def _pin_for_edge(self, op: str, edge: ConnectionEdge, idx: int) -> str:
        raw_pin = _scalar_text(edge.target_pin)
        mapping = _PIN_ALIASES.get(op, {})
        defaults = _PIN_DEFAULTS.get(op, ())
        if raw_pin.strip().isdigit():
            pin_idx = int(raw_pin.strip())
            if pin_idx < len(defaults):
                return defaults[pin_idx]
            return f"IN{pin_idx + 1}"
        if raw_pin:
            cleaned = _sanitize_ident(raw_pin, fallback="").upper()
            if cleaned:
                if cleaned in mapping:
                    return mapping[cleaned]
                return cleaned
        if idx < len(defaults):
            return defaults[idx]
        return f"IN{idx + 1}"
