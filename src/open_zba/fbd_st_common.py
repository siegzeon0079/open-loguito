"""IEC 61131-3 naming, type, opcode, and symbol constants."""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Any

from open_zba.model import ProjectDossier

Project = ProjectDossier

_KOP_CONTACT_OPCODES = frozenset({"CONTACT", "NC_CONTACT", "ANALOG_CONTACT"})

_KOP_COIL_OPCODES = frozenset({"COIL", "ANALOG_COIL"})

_KOP_OPCODES = _KOP_CONTACT_OPCODES | _KOP_COIL_OPCODES | {"POWER_RAIL"}

_INPUT_BOOL_OPCODES = frozenset({"I", "NI", "KEY", "TD_KEY", "CKEY", "UDF_IN"})

_INPUT_INT_OPCODES = frozenset({"AI", "NAI"})

_OUTPUT_BOOL_OPCODES = frozenset({"Q", "NQ", "UDF_OUT", "X"})

_OUTPUT_INT_OPCODES = frozenset({"AQ", "NAQ"})

_MARKER_BOOL_OPCODES = frozenset({"M"})

_MARKER_INT_OPCODES = frozenset({"AM"})

_TRUE_CONST_OPCODES = frozenset({"HI", "HIGH"})

_FALSE_CONST_OPCODES = frozenset({"LO", "LOW"})

_SOURCE_ONLY_OPCODES = (
    _INPUT_BOOL_OPCODES
    | _INPUT_INT_OPCODES
    | _TRUE_CONST_OPCODES
    | _FALSE_CONST_OPCODES
    | {"POWER_RAIL"}
)

_GATE_OPCODES = frozenset(
    {
        "AND",
        "AND&",
        "OR",
        "NOR",
        "XOR",
        "NOT",
        "NAND",
        "NAND&",
    }
)

_ANALOG_OPCODES = frozenset({"AMPLIFIER", "ACMP", "AMUX", "AMATH", "ATHR", "PI"})

_BOOL_ANALOG_OPCODES = frozenset({"ACMP", "ATHR"})

_FB_OPCODES = frozenset(
    {
        "TON",
        "TOF",
        "TP",
        "TONR",
        "TON/TOF",
        "PULSE",
        "CTUD",
        "CTU",
        "RS",
        "SR",
        "SHREG",
        "WIPE",
        "APULSE",
        "TEXT",
        "HOURS",
        "STOPW",
    }
)

_TIMER_OPCODES = frozenset({"TON", "TOF", "TP", "TONR", "TON/TOF"})

_COUNTER_OPCODES = frozenset({"CTUD", "CTU"})

_BISTABLE_OPCODES = frozenset({"RS", "SR"})

_RESERVED_WORDS = frozenset(
    {
        "AND",
        "ARRAY",
        "AT",
        "BEGIN",
        "BOOL",
        "BY",
        "BYTE",
        "CASE",
        "DO",
        "ELSE",
        "ELSIF",
        "END_CASE",
        "END_FOR",
        "END_FUNCTION",
        "END_FUNCTION_BLOCK",
        "END_IF",
        "END_PROGRAM",
        "END_REPEAT",
        "END_STRUCT",
        "END_VAR",
        "END_WHILE",
        "EXIT",
        "FALSE",
        "FOR",
        "FUNCTION",
        "FUNCTION_BLOCK",
        "IF",
        "INT",
        "MOD",
        "NOT",
        "OF",
        "OR",
        "PROGRAM",
        "REAL",
        "REPEAT",
        "RETURN",
        "STRING",
        "STRUCT",
        "THEN",
        "TIME",
        "TO",
        "TRUE",
        "TYPE",
        "VAR",
        "VAR_INPUT",
        "VAR_OUTPUT",
        "WHILE",
        "WORD",
        "XOR",
    }
)

_PIN_ALIASES: dict[str, dict[str, str]] = {
    "TON": {"TRG": "IN", "EN": "IN", "T": "PT", "TIME": "PT", "RESET": "R"},
    "TOF": {"TRG": "IN", "EN": "IN", "T": "PT", "TIME": "PT", "RESET": "R"},
    "TP": {"TRG": "IN", "EN": "IN", "T": "PT", "TIME": "PT", "RESET": "R"},
    "TONR": {"TRG": "IN", "EN": "IN", "T": "PT", "TIME": "PT", "RESET": "R"},
    "TON/TOF": {"TRG": "IN", "EN": "IN", "T": "PT", "TIME": "PT", "RESET": "R"},
    "CTUD": {"CNT": "CU", "DIR": "CD", "RESET": "R", "LOAD": "LD", "ON": "PV"},
    "CTU": {"CNT": "CU", "RESET": "R", "ON": "PV"},
    "RS": {"SET": "S", "RESET": "R1", "R": "R1"},
    "SR": {"SET": "S1", "RESET": "R", "R1": "R"},
}

_PIN_DEFAULTS: dict[str, tuple[str, ...]] = {
    "TON": ("IN", "PT", "R"),
    "TOF": ("IN", "PT", "R"),
    "TP": ("IN", "PT", "R"),
    "TONR": ("IN", "PT", "R"),
    "TON/TOF": ("IN", "PT", "R"),
    "CTUD": ("CU", "CD", "R", "LD", "PV"),
    "CTU": ("CU", "R", "PV"),
    "RS": ("S", "R1"),
    "SR": ("S1", "R"),
}

_OUTPUT_PINS: dict[str, str] = {
    "TON": "Q",
    "TOF": "Q",
    "TP": "Q",
    "TONR": "Q",
    "TON/TOF": "Q",
    "PULSE": "Q",
    "CTUD": "QU",
    "CTU": "Q",
    "RS": "Q1",
    "SR": "Q1",
    "SHREG": "Q",
    "WIPE": "Q",
    "APULSE": "Q",
    "TEXT": "Q",
    "HOURS": "Q",
    "STOPW": "Q",
}

_CAM_KEY_RE = re.compile(r"^cam(\d+)$", re.IGNORECASE)

_PREFIX_RE = re.compile(r"^([A-Za-z_]+)")

_PARAM_ORDER = (
    "time",
    "on",
    "off",
    "start",
    "gain",
    "offset",
    "sensor",
    "sp",
    "kc",
    "ti",
    "formula",
    "v1",
    "v2",
    "v3",
    "v4",
)

_IEC_TIME_BODY_RE = re.compile(r"(?i)^(?:\d+(?:\.\d+)?(?:ms|d|h|m|s))+$")

_COLON_MMSS_RE = re.compile(r"^(\d+):(\d+(?:\.\d+)?)$")

_COLON_HHMMSS_RE = re.compile(r"^(\d+):(\d+):(\d+(?:\.\d+)?)$")

_BARE_NUMBER_RE = re.compile(r"^\d+(?:\.\d+)?$")

def _scalar_text(value: Any) -> str:
    """Return scalar values as text without ever calling ``str()`` on wrappers."""
    if isinstance(value, bool):
        return "TRUE" if value else "FALSE"
    if isinstance(value, (int, float)):
        return str(value)
    if isinstance(value, str):
        if not value or "JSerObject(" in value:
            return ""
        return value.strip()
    return ""

def _safe_comment(value: Any, *, max_len: int = 160) -> str:
    text = _scalar_text(value)
    if not text:
        return ""
    text = text.replace("\r", " ").replace("\n", " ").replace("\t", " ")
    text = text.replace("(*", "( *").replace("*)", "* )")
    text = re.sub(r"\s+", " ", text).strip()
    if len(text) > max_len:
        text = text[: max_len - 3].rstrip() + "..."
    return text

@dataclass(slots=True)
class _Symbol:
    name: str
    section: str
    type_name: str
    annotations: list[str] = field(default_factory=list)

    def add_annotation(self, text: str) -> None:
        clean = _safe_comment(text, max_len=160)
        if clean and clean not in self.annotations:
            self.annotations.append(clean)
