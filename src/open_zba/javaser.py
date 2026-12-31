"""Bounded clean-room Java Serialization (v5) stream reader facade."""

from open_zba.javaser_reader import JavaSerReader
from open_zba.javaser_types import (
    BASE_WIRE_HANDLE,
    SC_BLOCK_DATA,
    SC_EXTERNALIZABLE,
    SC_SERIALIZABLE,
    SC_WRITE_METHOD,
    STREAM_MAGIC,
    STREAM_VERSION,
    TC_ARRAY,
    TC_BLOCKDATA,
    TC_BLOCKDATALONG,
    TC_CLASS,
    TC_CLASSDESC,
    TC_ENDBLOCKDATA,
    TC_ENUM,
    TC_EXCEPTION,
    TC_LONGSTRING,
    TC_NULL,
    TC_OBJECT,
    TC_PROXYCLASSDESC,
    TC_REFERENCE,
    TC_RESET,
    TC_STRING,
    JSerClassDesc,
    JSerEnum,
    JSerHeader,
    JSerObject,
    _xml_safe_char,
    _xml_safe_text,
    parse_lsc_header_block,
)

__all__ = [
    "BASE_WIRE_HANDLE", "SC_BLOCK_DATA", "SC_EXTERNALIZABLE", "SC_SERIALIZABLE",
    "SC_WRITE_METHOD", "STREAM_MAGIC", "STREAM_VERSION", "TC_ARRAY", "TC_BLOCKDATA",
    "TC_BLOCKDATALONG", "TC_CLASS", "TC_CLASSDESC", "TC_ENDBLOCKDATA", "TC_ENUM",
    "TC_EXCEPTION", "TC_LONGSTRING", "TC_NULL", "TC_OBJECT", "TC_PROXYCLASSDESC",
    "TC_REFERENCE", "TC_RESET", "TC_STRING", "JSerClassDesc", "JSerEnum",
    "JSerHeader", "JSerObject", "JavaSerReader", "_xml_safe_char", "_xml_safe_text",
    "parse_lsc_header_block",
]
