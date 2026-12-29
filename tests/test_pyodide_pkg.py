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

def test_open_zba_zip_matches_source_tree_byte_for_byte() -> None:
    from pathlib import Path

    repo_root = Path(__file__).resolve().parents[1]
    src_dir = repo_root / "src" / "open_zba"
    zip_path = repo_root / "web" / "demos" / "open_zba.zip"
    expected = {f"open_zba/{p.name}": p.read_bytes() for p in sorted(src_dir.glob("*.py"))}
    with zipfile.ZipFile(zip_path, "r") as zf:
        actual_names = {name for name in zf.namelist() if name.endswith(".py")}
        assert actual_names == set(expected)
        for name, raw in expected.items():
            assert zf.read(name) == raw, f"{name} in open_zba.zip is stale"


def test_inspect_bytes_enforces_shared_cumulative_zip_budget(monkeypatch) -> None:
    import pytest

    from open_zba import cli
    from open_zba.limits import LimitExceededError

    def make_zip(members: list[tuple[str, bytes]]) -> bytes:
        buf = io.BytesIO()
        with zipfile.ZipFile(buf, "w", compression=zipfile.ZIP_DEFLATED) as zf:
            for name, payload in members:
                zf.writestr(name, payload)
        return buf.getvalue()

    lma = _SAMPLE_LMA
    inner1 = make_zip([("a.lma", lma)])
    inner2 = make_zip([("b.lma", lma)])
    outer = make_zip([("first.lma", lma), ("group1.zip", inner1), ("group2.zip", inner2)])
    total_cumulative = len(lma) + len(inner1) + len(lma) + len(inner2) + len(lma)
    monkeypatch.setattr(cli, "MAX_ZIP_TOTAL_BYTES", total_cumulative - 1)
    with pytest.raises(LimitExceededError, match="cumulative"):
        inspect_bytes(outer, path="bundle.zip")
