"""Clean-room parser for Siemens LOGO!Soft Comfort ``.lsc`` / ``.lld`` files."""

from open_zba.parser_lsc_constants import (
    _CAM_DEFAULT_MODES,
    _IO_LIMITS_BASE,
    _IO_OPCODE_TO_KEY,
    _MATH_OP_MAP,
    _OPCODE_MAP,
    _SERIES_IO_LIMITS,
    _TRUNC_ALIAS,
    ENCRYPTED_HEADER_OFFSET,
    MAGIC_CLEARTEXT_LSC,
    MAGIC_ENCRYPTED_LSC,
)
from open_zba.parser_lsc_network import (
    _classify_logo_family,
    _extract_embedded_udf_diagrams,
    _extract_ethernet_connection,
    _extract_transfer_list,
    compute_io_summary,
)
from open_zba.parser_lsc_objects import (
    _connector_owner_id,
    _extract_comment_from_figure,
    _extract_encrypted_version,
    _walk_objects,
)
from open_zba.parser_lsc_params import (
    _decode_block_params,
    _decode_clock_cams,
    _format_clock_hours,
    _resolve_kop_operand,
    format_timer_preset,
)
from open_zba.parser_lsc_project import parse_lsc_bytes, parse_lsc_file
from open_zba.parser_lsc_records import (
    _decode_message_lines,
    _mark_nested_timers_seen,
    _record_param,
)
from open_zba.parser_lsc_values import (
    _as_str,
    _extract_measurement_params,
    _extract_position,
    _find_block_param,
    _format_block_id,
    _opcode_for_block_class,
    _short_class,
    _unwrap_int_or_ref,
    _xml_safe_char,
)

__all__ = [
    'ENCRYPTED_HEADER_OFFSET',
    'MAGIC_CLEARTEXT_LSC',
    'MAGIC_ENCRYPTED_LSC',
    '_CAM_DEFAULT_MODES',
    '_IO_LIMITS_BASE',
    '_IO_OPCODE_TO_KEY',
    '_MATH_OP_MAP',
    '_OPCODE_MAP',
    '_SERIES_IO_LIMITS',
    '_TRUNC_ALIAS',
    '_as_str',
    '_classify_logo_family',
    '_connector_owner_id',
    '_decode_block_params',
    '_decode_clock_cams',
    '_decode_message_lines',
    '_extract_comment_from_figure',
    '_extract_embedded_udf_diagrams',
    '_extract_encrypted_version',
    '_extract_ethernet_connection',
    '_extract_measurement_params',
    '_extract_position',
    '_extract_transfer_list',
    '_find_block_param',
    '_format_block_id',
    '_format_clock_hours',
    '_mark_nested_timers_seen',
    '_opcode_for_block_class',
    '_record_param',
    '_resolve_kop_operand',
    '_short_class',
    '_unwrap_int_or_ref',
    '_walk_objects',
    '_xml_safe_char',
    'compute_io_summary',
    'format_timer_preset',
    'parse_lsc_bytes',
    'parse_lsc_file',
]
