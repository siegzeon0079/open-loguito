"""Synthetic English-only unit tests for L7.1 hardware profile, Ethernet/S7 & topology SVG."""

from __future__ import annotations

from open_zba.fbd_to_lad import translate_fbd_to_lad
from open_zba.javaser import JSerObject
from open_zba.model import (
    BlockNode,
    ConnectionEdge,
    Diagram,
    EthernetConnection,
    HardwareProfile,
    NetworkDevice,
    Position,
    ProjectDossier,
)
from open_zba.parser_lsc import (
    _classify_logo_family,
    _extract_ethernet_connection,
    compute_io_summary,
)
from open_zba.render_hardware import render_hardware_panel_html, render_topology_svg
from open_zba.render_html import build_hardware_csv, render_html_dossier


def test_hardware_profile_io_utilization_base_vs_expansion() -> None:
    """Base unit (<=8 DI, <=4 DQ) vs expansion required (>8 DI or >0 AQ)."""
    base_diag = Diagram(
        kind="fbd",
        name="BaseUnit",
        blocks=[
            BlockNode(id=f"I{i}", opcode="I") for i in range(1, 5)
        ] + [
            BlockNode(id="Q1", opcode="Q"),
        ],
    )
    summary = compute_io_summary([base_diag], "Logo8")
    assert summary["DI"]["used"] == 4
    assert summary["DI"]["base"] == 8
    assert summary["DI"]["expansion_required"] is False
    assert summary["AQ"]["expansion_required"] is False
    assert _classify_logo_family("Logo8Update1") == "LOGO! 8 (0BA8)"

    exp_diag = Diagram(
        kind="fbd",
        name="ExpandedUnit",
        blocks=[BlockNode(id=f"I{i}", opcode="I") for i in range(1, 11)]
        + [BlockNode(id="AQ1", opcode="AQ")],
    )
    exp_summary = compute_io_summary([exp_diag], "Logo8")
    assert exp_summary["DI"]["used"] == 10
    assert exp_summary["DI"]["expansion_required"] is True
    assert exp_summary["AQ"]["used"] == 1
    assert exp_summary["AQ"]["expansion_required"] is True


def test_compute_io_summary_network_io_on_legacy_series() -> None:
    """L9.7: NI, NQ, NAI, NAQ blocks must not raise KeyError on 0BA7/0BA6/0BA4 series."""
    net_diag = Diagram(
        kind="fbd",
        name="LegacyNetIO",
        blocks=[
            BlockNode(id="NI1", opcode="NI"),
            BlockNode(id="NQ1", opcode="NQ"),
            BlockNode(id="NAI1", opcode="NAI"),
            BlockNode(id="NAI2", opcode="NAI"),
            BlockNode(id="NAQ1", opcode="NAQ"),
            BlockNode(id="UNK1", opcode="UNKNOWN_OP"),
        ],
    )
    for hw in ("0BA7", "0BA6", "0BA4"):
        summary = compute_io_summary([net_diag], hw)
        assert summary["NI"]["used"] == 1
        assert summary["NQ"]["used"] == 1
        assert summary["NAI"]["used"] == 2
        assert summary["NAQ"]["used"] == 1
        assert summary["NAI"]["expansion_required"] is False
        assert summary["NAQ"]["expansion_required"] is False


def test_ethernet_connection_and_transfer_extraction() -> None:
    """Extract EthernetConnection role, TSAPs, remote IP, and VM Read/Write transfers."""
    tx_read = JSerObject(
        class_name="DE.siemens.ad.logo.model.EthernetConnection$Transfer",
        fields={"fLocalAddress": "VB0", "fRemoteAddress": "DB1.DBB0", "fLength": 4},
    )
    tx_write = JSerObject(
        class_name="DE.siemens.ad.logo.model.EthernetConnection$Transfer",
        fields={"fLocalAddress": "VB10", "fRemoteAddress": "DB1.DBB10", "fLength": 2},
    )
    conn_obj = JSerObject(
        class_name="DE.siemens.ad.logo.model.EthernetConnection",
        fields={
            "fName": "S7_Link_1",
            "fClient": True,
            "fLocalTsap": "03.00",
            "fRemoteTsap": "02.00",
            "fRemoteIP": "192.0.2.20",
            "fProtocol": "S7",
            "fVMReadTransactions": [tx_read],
            "fVMWriteTransactions": [tx_write],
        },
    )
    ec = _extract_ethernet_connection(conn_obj, 1)
    assert ec.name == "S7_Link_1"
    assert ec.role == "Client"
    assert ec.local_tsap == "03.00"
    assert ec.remote_tsap == "02.00"
    assert ec.remote_ip == "192.0.2.20"
    assert ec.protocol == "S7"
    assert len(ec.transfers) == 2
    assert ec.transfers[0]["direction"] == "Read"
    assert ec.transfers[1]["direction"] == "Write"


def test_topology_svg_and_hardware_html_and_csv() -> None:
    """Topology SVG, Section 3g HTML cards, and hardware.csv render cleanly with zero leaks."""
    dossier = ProjectDossier(
        path="plant_demo.lnp",
        format_id="lnp",
        hardware="Logo8",
        hardware_profile=HardwareProfile(
            model="Logo8",
            family="LOGO! 8 (0BA8)",
            ip="192.0.2.10",
            subnet="255.255.255.0",
            gateway="192.0.2.1",
            cloud_enabled=True,
            io_summary=compute_io_summary(
                [Diagram(kind="fbd", name="D1", blocks=[BlockNode(id="I1", opcode="I")])],
                "Logo8",
            ),
        ),
        network_devices=[
            NetworkDevice(id="D1", name="PLC_Main", type="LOGO! 8", ip="192.0.2.10", position=Position(x=40, y=40)),
            NetworkDevice(id="D2", name="PLC_Aux", type="LOGO! 8", ip="192.0.2.11", position=Position(x=280, y=40)),
        ],
        network_connectors=[{"fromDevice": "D1", "toDevice": "D2", "type": "S7"}],
        ethernet_connections=[
            EthernetConnection(
                name="S7_Aux",
                role="Client",
                local_tsap="03.00",
                remote_tsap="02.00",
                remote_ip="192.0.2.11",
                protocol="S7",
                transfers=[{"direction": "Read", "local_address": "VB0", "remote_address": "VB20", "length": 2}],
            )
        ],
    )
    svg = render_topology_svg(dossier)
    assert "net-topology-svg" in svg
    assert "PLC_Main" in svg
    assert "PLC_Aux" in svg
    assert "--svg-box-hdr" in svg
    assert "net-link-s7" in svg
    assert "JSerObject(" not in svg

    panel = render_hardware_panel_html(dossier)
    assert "CONTROLLER &amp; I/O UTILIZATION" in panel
    assert "ETHERNET / S7 CONNECTIONS" in panel
    assert "Cloud Enabled" in panel
    assert "JSerObject(" not in panel

    csv_text = build_hardware_csv(dossier)
    assert "S7_Aux" in csv_text
    assert "ETH_CLIENT" in csv_text

    html_doc = render_html_dossier(dossier)
    assert "net-topology-svg" in html_doc
    assert "JSerObject(" not in html_doc


def test_kop_lower_preserves_primary_pin() -> None:
    """Native KOP (.lld) _lower_kop_to_lad sets real primary_pin (IN/CU), not EN."""
    diag = Diagram(
        kind="kop",
        name="KopPinsDemo",
        blocks=[
            BlockNode(id="L1", opcode="POWER_RAIL"),
            BlockNode(id="C1", opcode="CONTACT", name="I1"),
            BlockNode(id="T1", opcode="TON"),
            BlockNode(id="CT1", opcode="CTUD"),
        ],
        connections=[
            ConnectionEdge(source_block="L1", target_block="C1"),
            ConnectionEdge(source_block="C1", target_block="T1"),
            ConnectionEdge(source_block="C1", target_block="CT1"),
        ],
    )
    nets = translate_fbd_to_lad(diag)
    by_id = {n.target_id: n for n in nets}
    assert by_id["T1"].primary_pin == "IN"
    assert by_id["CT1"].primary_pin == "CU"


def test_network_devices_csv_rows_neutralize_formula_cells() -> None:
    from open_zba.model import NetworkDevice
    from open_zba.render_hardware import format_network_devices_csv_rows

    rows = format_network_devices_csv_rows(
        [
            NetworkDevice(
                id="1",
                name="=HYPERLINK(\"http://x\")",
                type="+1+2",
                ip="-3.5",
                subnet="secret",
                gateway="gw",
            ),
            NetworkDevice(id="2", name="-", type="@cmd", ip="10.0.0.1"),
        ]
    )
    assert rows[0][0].startswith("'=")
    assert rows[0][1].startswith("'+")
    assert rows[0][3] == "-3.5"
    assert rows[1][0] == "-"
    assert rows[1][1].startswith("'@")
