"""ST function-block invocation and statement rendering mixin."""

from __future__ import annotations

from open_zba.fbd_st_common import (
    _ANALOG_OPCODES,
    _COUNTER_OPCODES,
    _FALSE_CONST_OPCODES,
    _GATE_OPCODES,
    _KOP_COIL_OPCODES,
    _KOP_CONTACT_OPCODES,
    _SOURCE_ONLY_OPCODES,
    _TIMER_OPCODES,
    _TRUE_CONST_OPCODES,
)
from open_zba.fbd_st_helpers import (
    _effective_params,
    _opcode,
    _param_comment,
    _sanitize_ident,
    _timer_literal,
)
from open_zba.model import BlockNode


class _StStatementMixin:
    def _call_statement(self, block: BlockNode, inst: str, params: dict[str, str]) -> str:
        op = _opcode(block)
        ins = self.incoming.get(block.id, [])
        args: list[tuple[str, str]] = []
        if op == "AND_EDGE":
            clk_expr = self._and_expr([self._edge_expr(e) for e in ins]) if ins else "FALSE"
            args.append(("CLK", clk_expr))
        elif op == "NAND_EDGE":
            clk_expr = f"NOT ({self._and_expr([self._edge_expr(e) for e in ins])})" if ins else "TRUE"
            args.append(("CLK", clk_expr))
        else:
            used: set[str] = set()
            for idx, edge in enumerate(ins):
                pin = self._pin_for_edge(op, edge, idx)
                if pin in used:
                    continue
                used.add(pin)
                args.append((pin, self._edge_expr(edge)))

        if op in _TIMER_OPCODES:
            if "IN" not in used:
                args.insert(0, ("IN", "FALSE"))
            if "PT" not in used:
                args.append(("PT", _timer_literal(params.get("time", "0s"))))
        elif op in _COUNTER_OPCODES and "PV" not in used:
            pv = params.get("on", params.get("start"))
            if pv:
                args.append(("PV", pv))

        if args:
            rendered = ", ".join(f"{name} := {expr}" for name, expr in args)
            call = f"{inst}({rendered});"
        else:
            call = f"{inst}();"
        comment = _param_comment(params)
        if comment:
            call = f"{call} (* {comment} *)"
        return call

    def _statement_for(self, block: BlockNode) -> list[str]:
        op = _opcode(block)
        params = _effective_params(self.diagram, block)
        if op in _TRUE_CONST_OPCODES or op in _FALSE_CONST_OPCODES or op == "POWER_RAIL":
            return []
        if op in _KOP_CONTACT_OPCODES or op in _SOURCE_ONLY_OPCODES:
            return []
        if op in ("M", "AM") and not self.incoming.get(block.id):
            return []
        if op == "CLOCK":
            name = self.block_symbol.get(block.id, _sanitize_ident(block.id))
            comment = _param_comment(params)
            if comment:
                return [f"(* CLOCK {name}: {comment} *)"]
            return []

        if op in _KOP_COIL_OPCODES:
            target = self.kop_operand.get(block.id) or self.block_symbol.get(block.id, "Q")
            ins = self.incoming.get(block.id, [])
            expr = self._or_expr([self._edge_expr(edge) for edge in ins]) if ins else "TRUE"
            return [f"{target} := {expr};"]

        if block.id in self.block_instance:
            inst = self.block_instance[block.id]
            return [self._call_statement(block, inst, params)]

        if op in ("Q", "AQ", "NQ", "NAQ", "UDF_OUT", "X") or op in ("M", "AM"):
            target = self.block_symbol.get(block.id, _sanitize_ident(block.id))
            ins = self.incoming.get(block.id, [])
            if not ins:
                return []
            exprs = [self._edge_expr(edge) for edge in ins]
            expr = self._or_expr(exprs) if len(exprs) > 1 else exprs[0]
            return [f"{target} := {expr};"]

        if op in _GATE_OPCODES:
            target = self.block_symbol.get(block.id, _sanitize_ident(block.id))
            expr = self._gate_expr(block)
            return [f"{target} := {expr};"]

        if op in _ANALOG_OPCODES:
            target = self.block_symbol.get(block.id, _sanitize_ident(block.id))
            expr = self._analog_expr(block, params)
            comment = _param_comment(params)
            suffix = f" (* {comment} *)" if comment else ""
            return [f"{target} := {expr};{suffix}"]

        if block.id in self.block_symbol:
            target = self.block_symbol[block.id]
            ins = self._input_exprs(block)
            expr = ins[0] if ins else "FALSE"
            return [f"{target} := {expr};"]
        return []
