"""Synthetic clean-room tests for open_zba.detector."""

from __future__ import annotations

import io
import struct
import zipfile

from open_zba.detector import detect_bytes


def test_detect_cleartext_lsc_fbd() -> None:
    data = b"\x77\x10" + struct.pack(">4i", 8, 3, 100, 12) + b"LogoDrawing"
    res = detect_bytes(data, path="sample.lsc")
    assert res.format_id == "lsc"
    assert res.metadata_only is False
    assert res.version == (8, 3)
    assert res.diagnostics == []


def test_detect_cleartext_lld_kop() -> None:
    data = b"\x77\x10" + struct.pack(">4i", 8, 2, 100, 5) + b"LogoDrawingKOP"
    res = detect_bytes(data, path="sample.lld")
    assert res.format_id == "lld"
    assert res.metadata_only is False
    assert res.version == (8, 2)


def test_detect_encrypted_v84_emits_oa004() -> None:
    data = b"\x77\x71" + struct.pack(">2i", 8, 4) + b"\x00" * 160
    res = detect_bytes(data, path="protected.lsc")
    assert res.format_id == "lsc"
    assert res.metadata_only is True
    assert res.version == (8, 4)
    assert len(res.diagnostics) == 1
    assert res.diagnostics[0].code == "OA004"
    assert res.diagnostics[0].severity == "WARNING"


def test_detect_lma_udf_xml() -> None:
    xml = b'<?xml version="1.0" encoding="UTF-8"?><LOGO version="8.3"><UDF name="Demo"/></LOGO>'
    res = detect_bytes(xml, path="demo.lma")
    assert res.format_id == "lma"
    assert res.metadata_only is False
    assert res.metadata["root_tag"] == "LOGO"


def test_detect_lma_xml_metadata_redacts_secret_attributes() -> None:
    xml = (
        b'<?xml version="1.0" encoding="UTF-8"?>'
        b'<LOGO version="8.3" password="hunter2" token="tok123" accessKey="key456"/>'
    )
    res = detect_bytes(xml, path="secret_meta.lma")
    assert res.format_id == "lma"
    attrib = res.metadata["attrib"]
    assert attrib["password"] == "<set>"
    assert attrib["token"] == "<set>"
    assert attrib["accessKey"] == "<set>"
    assert "hunter2" not in str(res.to_dict())
    assert "tok123" not in str(res.to_dict())


def test_detect_lnp_and_mnp_zip_network_project() -> None:
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as zf:
        zf.writestr("node1.lsc", b"\x77\x10" + struct.pack(">4i", 8, 3, 100, 1))
        zf.writestr("project.xml", b'<Project lscVersion="8.3.0"></Project>')
    zip_bytes = buf.getvalue()

    res_lnp = detect_bytes(zip_bytes, path="net.lnp")
    assert res_lnp.format_id == "lnp"
    assert res_lnp.version == (8, 3)

    res_mnp = detect_bytes(zip_bytes, path="net.mnp")
    assert res_mnp.format_id == "mnp"
    assert res_mnp.version == (8, 3)
