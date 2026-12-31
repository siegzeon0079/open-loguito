"""Final dossier assembly for parsed LSC streams."""

from __future__ import annotations

from open_zba.model import Diagram, HardwareProfile, ProjectDossier
from open_zba.parser_lsc_network import (
    _classify_logo_family,
    _extract_embedded_udf_diagrams,
    compute_io_summary,
)
from open_zba.redact import redact_mapping


def _finish_lsc_dossier(
    dossier: ProjectDossier, diagram: Diagram, block_objs: list[tuple[str, object]]
) -> ProjectDossier:
    # Redact any sensitive credential fields recursively before exposing settings.
    dossier.settings = redact_mapping(dossier.settings)

    # Build HardwareProfile from collected NetworkConfiguration + CloudTransferSetting + I/O counts
    net_cfg = dossier.settings.get("NetworkConfiguration")
    cloud_cfg = dossier.settings.get("CloudTransferSetting")
    hw_model = dossier.hardware or (net_cfg.get("hardware", "") if isinstance(net_cfg, dict) else "")
    dossier.hardware_profile = HardwareProfile(
        model=hw_model,
        family=_classify_logo_family(hw_model),
        ip=net_cfg.get("ip", "") if isinstance(net_cfg, dict) else "",
        subnet=net_cfg.get("subnet", "") if isinstance(net_cfg, dict) else "",
        gateway=net_cfg.get("gateway", "") if isinstance(net_cfg, dict) else "",
        cloud_enabled=bool(isinstance(cloud_cfg, dict)),
        io_summary=compute_io_summary(dossier.diagrams, hw_model),
    )

    # Extract embedded UDF sub-diagrams from UDFBlock.children / fInDeputies / fOutDeputies
    _extract_embedded_udf_diagrams(block_objs, diagram, dossier)

    # Mark ConnectionEdge.is_cut from extracted cut-connector labels (e.g. "B029/2")
    if diagram.cut_connectors and diagram.connections:
        cut_src_ids: set[str] = set()
        cut_dst_ids: set[str] = set()
        for cc in diagram.cut_connectors:
            lbl = str(cc.get("label") or "").strip()
            if not lbl:
                continue
            blk_ref = lbl.split("/", 1)[0].strip()
            if cc.get("kind") == "InputCutConnectFigure":
                cut_src_ids.add(blk_ref)
            elif cc.get("kind") == "OutputCutConnectFigure":
                cut_dst_ids.add(blk_ref)
        for conn in diagram.connections:
            if conn.source_block in cut_src_ids or conn.target_block in cut_dst_ids:
                conn.is_cut = True

    return dossier
