"""Build 5 clean-room synthetic demos for the open-loguito GitHub Pages shell."""

from __future__ import annotations

import hashlib
import json
import sys
import zipfile
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT / "src"))

from open_zba.diagnostics import make_oa004
from open_zba.fbd_to_st import export_project_st
from open_zba.model import (
    BlockNode,
    CommentNote,
    ConnectionEdge,
    CounterParam,
    Diagram,
    DrawingHistoryEntry,
    MessageText,
    NetworkDevice,
    PidParam,
    Position,
    ProjectDossier,
    TimerParam,
    UdfBlock,
    VersionInfo,
    VmMapping,
)
from open_zba.render_html import build_hardware_csv, render_html_dossier

OUT_DIR = REPO_ROOT / "web" / "demos"


def _demo_pump_control_fbd() -> tuple[str, str, ProjectDossier]:
    diag = Diagram(
        kind="fbd",
        name="PumpControlMain",
        blocks=[
            BlockNode(id="B001", opcode="AND", name="StartPermissive", position=Position(40, 60)),
            BlockNode(id="B002", opcode="TON", name="StartDelay", position=Position(220, 60)),
            BlockNode(id="B006", opcode="TON", name="RampDelay", position=Position(320, 60)),
            BlockNode(id="B003", opcode="CTU", name="CycleCounter", position=Position(440, 60)),
            BlockNode(id="B004", opcode="PI", name="PressureLoop", position=Position(220, 180)),
            BlockNode(id="B005", opcode="MSG", name="OperatorBanner", position=Position(400, 180)),
            BlockNode(id="M25", opcode="M", name="BMBacklight", position=Position(520, 180)),
            BlockNode(id="M28", opcode="M", name="BMAmberAlarm", position=Position(520, 220)),
        ],
        connections=[
            ConnectionEdge(source_block="B001", target_block="B002", negate=False),
            ConnectionEdge(source_block="B002", target_block="B006", negate=False),
            ConnectionEdge(source_block="B006", target_block="B003", negate=False),
            ConnectionEdge(source_block="B001", target_block="B004", negate=True),
            ConnectionEdge(source_block="B003", target_block="B005", negate=False),
        ],
        comments=[CommentNote(text="Synthetic FBD pump control demo with redacted secrets.")],
        timers=[
            TimerParam(block_id="B002", param_time="5s", passed_time="0s", available_time_units="s"),
            TimerParam(block_id="B006", param_time="3s", passed_time="0s", available_time_units="s"),
        ],
        counters=[CounterParam(block_id="B003", count=10, min_value=0, max_value=100, mode="UP")],
        pids=[PidParam(block_id="B004", loop_gain=2.5, integral_timer=10, sample_timer=1, setpoint=50)],
        messages=[
            MessageText(
                block_id="B005",
                text_id=1,
                message_line_rtf=r"{\rtf1\ansi PUMP STATION 01\par STATUS: RUNNING\par FLOW: [B004] L/m\par TIMER: [B003] s}",
                lines=["PUMP STATION 01", "STATUS: RUNNING", "FLOW: [B004] L/m", "TIMER: [B003] s"],
                priority=1,
                show_dest="BM+TDE",
                show_on_web_server=True,
            )
        ],
    )
    dossier = ProjectDossier(
        path="pump_control_fbd.lsc",
        format_id="lsc",
        version=VersionInfo(major=8, minor=3, zoom_percent=100, figure_count=5),
        hardware="LOGO!8.3",
        diagrams=[diag],
        vm_mappings=[
            VmMapping(address=0, length=2, param_item="B002.TH"),
            VmMapping(address=4, length=4, param_item="B003.CNT"),
        ],
        settings={
            "EmailSetting.password": "SyntheticSecretPlaceholder",
            "DrawingProperties.fPassword": "",
        },
        history=[DrawingHistoryEntry(author="Engineer", date="2026-01-15", comment="Initial release")],
    )
    return "pump_control_fbd", "Pump Control FBD (.lsc)", dossier


def _demo_motor_starter_kop() -> tuple[str, str, ProjectDossier]:
    diag = Diagram(
        kind="kop",
        name="MotorStarterLadder",
        blocks=[
            BlockNode(id="L+", opcode="POWER_RAIL", name="L+", comment="Left Power Rail", position=Position(24, 40)),
            # Rung 1: Seal-in Motor Starter
            BlockNode(id="I1_1", opcode="CONTACT", name="I1", comment="StartBtn", position=Position(140, 40)),
            BlockNode(id="Q1_1", opcode="CONTACT", name="Q1", comment="RunLatch", position=Position(140, 120)),
            BlockNode(id="I2_1", opcode="NC_CONTACT", name="I2", comment="StopInterlock", position=Position(260, 40)),
            BlockNode(id="I3_1", opcode="NC_CONTACT", name="I3", comment="OverloadTrip", position=Position(380, 40)),
            BlockNode(id="Q1", opcode="COIL", name="Q1", comment="MotorCoil", position=Position(500, 40)),
            # Rung 2: Run Indicator / Aux
            BlockNode(id="Q1_2", opcode="CONTACT", name="Q1", comment="RunAux", position=Position(140, 220)),
            BlockNode(id="Q2", opcode="COIL", name="Q2", comment="RunLamp", position=Position(500, 220)),
            # Rung 3: Fault Indicator
            BlockNode(id="I3_2", opcode="CONTACT", name="I3", comment="OverloadFault", position=Position(140, 320)),
            BlockNode(id="Q3", opcode="COIL", name="Q3", comment="FaultLamp", position=Position(500, 320)),
        ],
        connections=[
            # Rung 1
            ConnectionEdge(source_block="L+", target_block="I1_1"),
            ConnectionEdge(source_block="L+", target_block="Q1_1"),
            ConnectionEdge(source_block="I1_1", target_block="I2_1"),
            ConnectionEdge(source_block="Q1_1", target_block="I2_1"),
            ConnectionEdge(source_block="I2_1", target_block="I3_1"),
            ConnectionEdge(source_block="I3_1", target_block="Q1"),
            # Rung 2
            ConnectionEdge(source_block="L+", target_block="Q1_2"),
            ConnectionEdge(source_block="Q1_2", target_block="Q2"),
            # Rung 3
            ConnectionEdge(source_block="L+", target_block="I3_2"),
            ConnectionEdge(source_block="I3_2", target_block="Q3"),
        ],
        power_rails=[{"kind": "LeftPowerRailFigure", "position": {"x": 24, "y": 40}}],
        comments=[CommentNote(text="Synthetic KOP/Ladder interlocking motor starter.")],
    )
    dossier = ProjectDossier(
        path="motor_starter_kop.lld",
        format_id="lld",
        version=VersionInfo(major=8, minor=2, zoom_percent=100, figure_count=10),
        hardware="LOGO!8.2",
        diagrams=[diag],
        settings={"DrawingProperties.fPassword": ""},
    )
    return "motor_starter_kop", "Motor Starter KOP (.lld)", dossier


def _demo_valve_interlock_udf() -> tuple[str, str, ProjectDossier]:
    udf = UdfBlock(
        guid_value="00000000-0000-0000-0000-000000000001",
        identifier="ValveInterlock",
        comments="Reusable valve permissive UDF block",
        version="1.0",
        block_number="1",
        in_counter="2",
        out_counter="1",
        validity="true",
        blocks=[
            BlockNode(id="1", opcode="AND", name="PermissiveGate"),
            BlockNode(id="2", opcode="NOT", name="FaultInvert"),
        ],
        connectors=[
            {"index": "0", "opcode": "AND", "block_number": "1", "direction": "OUT", "type": "BOOL"}
        ],
        in_connectors=[
            {"negate": "true", "opcode": "AND", "block_number": "1", "index": "1"}
        ],
    )
    dossier = ProjectDossier(
        path="valve_interlock_udf.lma",
        format_id="lma",
        version=VersionInfo(major=8, minor=3),
        hardware="LOGO!8.3",
        udfs=[udf],
    )
    return "valve_interlock_udf", "Valve Interlock UDF (.lma)", dossier


def _demo_plant_network_project() -> tuple[str, str, ProjectDossier]:
    diag = Diagram(
        kind="fbd",
        name="MasterLogic",
        blocks=[
            BlockNode(id="B001", opcode="NI", name="RemoteStart"),
            BlockNode(id="B002", opcode="AND", name="LocalEnable"),
            BlockNode(id="B003", opcode="NQ", name="CmdValveA"),
        ],
        connections=[
            ConnectionEdge(source_block="B001", target_block="B002"),
            ConnectionEdge(source_block="B002", target_block="B003"),
        ],
    )
    dossier = ProjectDossier(
        path="plant_network_project.lnp",
        format_id="lnp",
        version=VersionInfo(major=8, minor=3),
        hardware="LOGO!8.3",
        diagrams=[diag],
        network_devices=[
            NetworkDevice(
                id="1",
                name="MasterNode",
                type="LOGO8.3",
                ip="192.168.0.10",
                subnet="255.255.255.0",
                gateway="192.168.0.1",
            ),
            NetworkDevice(
                id="2",
                name="RemoteSkid",
                type="LOGO8.3",
                ip="192.168.0.11",
                subnet="255.255.255.0",
                gateway="192.168.0.1",
            ),
        ],
        network_connectors=[{"src": "1", "dst": "2"}],
        settings={"lscVersion": "8.3.0"},
    )
    return "plant_network_project", "Plant Network Project (.lnp)", dossier


def _demo_protected_v84_oa004() -> tuple[str, str, ProjectDossier]:
    dossier = ProjectDossier(
        path="protected_v84_oa004.lsc",
        format_id="lsc",
        metadata_only=True,
        version=VersionInfo(major=8, minor=4),
        diagnostics=[
            make_oa004(
                "Encrypted extended LOGO!Soft Comfort archive (0x77 0x71) detected; "
                "bytes past offset 119 are not decrypted offline.",
                location="protected_v84_oa004.lsc",
            )
        ],
        settings={"encrypted": True},
    )
    return "protected_v84_oa004", "Protected v8.4 (OA004)", dossier


def _build_pyodide_zip() -> str:
    """Bundle pure-stdlib ``src/open_zba/*.py`` into ``web/demos/open_zba.zip``."""
    pkg_dir = REPO_ROOT / "src" / "open_zba"
    zip_path = OUT_DIR / "open_zba.zip"
    h = hashlib.sha256()
    with zipfile.ZipFile(zip_path, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        for py_file in sorted(pkg_dir.glob("*.py")):
            raw = py_file.read_bytes()
            h.update(py_file.name.encode("utf-8"))
            h.update(raw)
            zf.writestr(f"open_zba/{py_file.name}", raw)
    return h.hexdigest()[:12]


def main() -> int:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    pkg_hash = _build_pyodide_zip()
    builders = [
        _demo_pump_control_fbd,
        _demo_motor_starter_kop,
        _demo_valve_interlock_udf,
        _demo_plant_network_project,
        _demo_protected_v84_oa004,
    ]
    manifest: dict[str, object] = {"pkg_hash": pkg_hash, "demos": []}
    entries: list[dict[str, str]] = []
    for builder in builders:
        demo_id, label, dossier = builder()
        html_path = OUT_DIR / f"{demo_id}.html"
        json_path = OUT_DIR / f"{demo_id}.json"
        csv_path = OUT_DIR / f"{demo_id}_hardware.csv"
        st_path = OUT_DIR / f"{demo_id}.st"
        html_path.write_text(render_html_dossier(dossier), encoding="utf-8")
        json_path.write_text(json.dumps(dossier.to_dict(), indent=2), encoding="utf-8")
        csv_path.write_text(build_hardware_csv(dossier), encoding="utf-8")
        st_path.write_text(export_project_st(dossier), encoding="utf-8")
        entries.append(
            {
                "id": demo_id,
                "label": label,
                "format": dossier.format_id,
                "html": f"demos/{demo_id}.html",
                "json": f"demos/{demo_id}.json",
                "csv": f"demos/{demo_id}_hardware.csv",
                "st": f"demos/{demo_id}.st",
            }
        )
    manifest["demos"] = entries
    (OUT_DIR / "manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    print(f"Built {len(entries)} synthetic demos + open_zba.zip ({pkg_hash}) in {OUT_DIR}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
