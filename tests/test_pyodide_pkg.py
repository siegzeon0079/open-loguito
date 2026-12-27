"""Clean-room tests for the Pyodide/browser entrypoint (``inspect_bytes``)."""

from __future__ import annotations

import io
import struct
import zipfile

from open_zba.cli import inspect_bytes
from open_zba.render_html import build_hardware_csv, render_html_dossier

_SAMPLE_LMA = b"""<?xml version="1.0" encoding="UTF-8"?>
<LOGO hardware="LOGO!8.3">
  <UDFBlock guidValue="00000000-0000-0000-0000-000000000099"
            identifier="TestGate"
            comments="Synthetic test"
            version="1.0"
            blockNumber="1"
            inCounter="2"
            outCounter="1"
            validity="true">
    <Block opcode="AND" blockNumber="1" name="GateA"/>
  </UDFBlock>
</LOGO>
"""


def _make_oa004_v84() -> bytes:
    return b"\xac\xed\x00\x05\x77\x71" + struct.pack(">2i", 8, 4) + b"\x00" * 160


def test_inspect_bytes_oa004_v84_lld() -> None:
    dossier = inspect_bytes(_make_oa004_v84(), path="synthetic_v84.lld")
    assert dossier.metadata_only is True
    assert dossier.version.major == 8
    assert dossier.version.minor == 4
    assert any(d.code == "OA004" for d in dossier.diagnostics)
    html_doc = render_html_dossier(dossier)
    assert "OA004" in html_doc
    csv_doc = build_hardware_csv(dossier)
    assert "Name,Model,Category,Address,Details" in csv_doc


def test_inspect_bytes_lma_xml() -> None:
    dossier = inspect_bytes(_SAMPLE_LMA, path="test_gate.lma")
    assert dossier.format_id == "lma"
    assert len(dossier.udfs) == 1
    assert dossier.udfs[0].identifier == "TestGate"


def test_inspect_bytes_wrapper_zip_skips_pdf() -> None:
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as zf:
        zf.writestr("manual.pdf", b"%PDF-1.4\n%%EOF\n")
        zf.writestr("test_gate.lma", _SAMPLE_LMA)
        zf.writestr("locked_v84.lld", _make_oa004_v84())
    dossier = inspect_bytes(buf.getvalue(), path="sample_bundle.zip")
    assert dossier.format_id == "wrapper_zip"
    assert len(dossier.udfs) == 1
    assert any(d.code == "OA004" for d in dossier.diagnostics)
