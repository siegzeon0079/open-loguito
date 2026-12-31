"""Clean-room LOGO! FBD to IEC 61131-3 LAD network translator facade."""

from open_zba.fbd_lad_common import (
    COIL_OPCODES,
    KOP_OPCODES,
    MAX_INLINE_DEPTH,
    PURE_GATE_OPCODES,
    SOURCE_ONLY_OPCODES,
    ContactTerm,
    LadExpr,
    LadNetwork,
    _build_contact,
    _contact_label,
    _dedupe_edges,
    _param_badge,
    _pin_display_name,
    _primary_pin_name,
    _safe_scalar,
    _topo_order,
    format_params_badge,
)
from open_zba.fbd_lad_kop import _lower_kop_to_lad
from open_zba.fbd_lad_translate import translate_fbd_to_lad

__all__ = [
    "COIL_OPCODES", "KOP_OPCODES", "MAX_INLINE_DEPTH", "PURE_GATE_OPCODES",
    "SOURCE_ONLY_OPCODES", "ContactTerm", "LadExpr", "LadNetwork",
    "_build_contact", "_contact_label", "_dedupe_edges", "_lower_kop_to_lad",
    "_param_badge", "_pin_display_name", "_primary_pin_name", "_safe_scalar",
    "_topo_order", "format_params_badge", "translate_fbd_to_lad",
]
