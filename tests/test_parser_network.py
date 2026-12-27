"""Synthetic clean-room tests for open_zba.parser_network and wrapper ZIPs."""

from __future__ import annotations

import io
import struct
import zipfile

from open_zba.detector import detect_bytes
from open_zba.javaser import (
    SC_SERIALIZABLE,
    TC_BLOCKDATA,
    TC_CLASSDESC,
    TC_ENDBLOCKDATA,
    TC_NULL,
    TC_OBJECT,
    TC_STRING,
)
from open_zba.parser_network import parse_network_bytes


def _minimal_lsc() -> bytes:
    header = bytes([TC_BLOCKDATA, 16]) + struct.pack(">4i", 8, 3, 100, 0)
    cname = b"LogoDrawing"
    hw_field = b"fHardware"
    hw_type = b"Ljava/lang/Object;"
    hw_val = b"LOGO!8.3"
    desc = (
        bytes([TC_CLASSDESC])
        + struct.pack(">H", len(cname))
        + cname
        + struct.pack(">qBH", 1, SC_SERIALIZABLE, 1)
        + b"L"
        + struct.pack(">H", len(hw_field))
        + hw_field
        + bytes([TC_STRING])
        + struct.pack(">H", len(hw_type))
        + hw_type
        + bytes([TC_ENDBLOCKDATA, TC_NULL])
    )
    return header + bytes([TC_OBJECT]) + desc + bytes([TC_STRING]) + struct.pack(">H", len(hw_val)) + hw_val


def test_parse_network_lnp_zip() -> None:
    xml = (
        b'<Project lscVersion="8.3.0">'
        b'<Device id="1" name="NodeA" type="LOGO8" dynamicConnectionNumber="0" diagram="node1.lsc">'
        b'<NetworkInfo IP="192.168.0.10" Subnet="255.255.255.0" Gateway="192.168.0.1"/>'
        b'<Figure x="100" y="200"/>'
        b"</Device>"
        b'<Connector src="1" dst="2"/>'
        b"</Project>"
    )
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as zf:
        zf.writestr("project.xml", xml)
        zf.writestr("node1.lsc", _minimal_lsc())
        zf.writestr("manual.pdf", b"%PDF-1.4\n%%EOF\n")

    dossier = parse_network_bytes(buf.getvalue(), path="net.lnp")
    assert dossier.format_id == "lnp"
    assert dossier.version.major == 8
    assert dossier.version.minor == 3
    assert len(dossier.network_devices) == 1
    assert dossier.network_devices[0].ip == "192.168.0.10"
    assert len(dossier.network_connectors) == 1
    assert len(dossier.diagrams) == 1


def test_wrapper_zip_with_pdf_is_not_misclassified_as_lnp() -> None:
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as zf:
        zf.writestr("manual.pdf", b"%PDF-1.4\n%%EOF\n")
        zf.writestr("demo.lsc", _minimal_lsc())
        zf.writestr("demo.lma", b'<LOGO hardware="LOGO!8.3"></LOGO>')

    det = detect_bytes(buf.getvalue(), path="bundle.zip")
    assert det.format_id == "wrapper_zip"
