"""SVG rendering for UDFs, network dossiers, and dossier view composition."""

from __future__ import annotations

from open_zba.fbd_to_lad import translate_fbd_to_lad
from open_zba.model import ProjectDossier, UdfBlock
from open_zba.render_sfc import extract_sfc_model, render_diagram_sfc_svg
from open_zba.render_svg_base import (
    _SAFE_STEM_RE,
    HEADER_HEIGHT,
    MAX_CANVAS_HEIGHT,
    MAX_CANVAS_WIDTH,
    _draw_block_box,
    _fallback_card,
    _svg_header,
    _svg_open,
    render_oa004_svg,
)
from open_zba.render_svg_fbd import render_fbd_svg
from open_zba.render_svg_kop import render_kop_svg
from open_zba.render_svg_lad import render_lad_networks_svg
from open_zba.render_svg_networks import partition_fbd_networks, render_fbd_networks_svg


def render_udf_svg(udf: UdfBlock) -> str:
    """Render a LOGO! ``.lma`` UDF interface and internal block wiring SVG."""
    label = udf.identifier or udf.guid_value or "UDF Block"
    blocks = udf.blocks[:24]
    bw, bh = 132, 54
    cols = max(1, min(4, len(blocks) or 1))
    gap_x, gap_y = 48, 32
    pad_x = 180
    pad_y = HEADER_HEIGHT + 30
    rows = max(1, (len(blocks) + cols - 1) // cols)
    w = min(MAX_CANVAS_WIDTH, max(760, pad_x + cols * (bw + gap_x) + 40))
    h = min(MAX_CANVAS_HEIGHT, max(200, pad_y + rows * (bh + gap_y) + 36))

    parts = [_svg_open(w, h, css_class="logic-svg fbd-svg"), _svg_header(w, label, "UDF")]

    # Left interface pin summary box
    in_c = udf.in_counter or "0"
    out_c = udf.out_counter or "0"
    parts.append(
        _draw_block_box(
            24,
            pad_y,
            128,
            64,
            title=udf.identifier or "UDF",
            body_label=f"IN:{in_c} OUT:{out_c}",
            sub_label=f"v{udf.version}" if udf.version else "",
        )
    )

    for idx, blk in enumerate(blocks):
        col = idx % cols
        row = idx // cols
        bx = pad_x + col * (bw + gap_x)
        by = pad_y + row * (bh + gap_y)
        parts.append(
            _draw_block_box(
                bx,
                by,
                bw,
                bh,
                title=blk.opcode or "BLK",
                body_label=blk.name or blk.id,
                sub_label=f"#{blk.id}",
            )
        )

    parts.append("</svg>")
    return "".join(parts)

def render_network_svg(dossier: ProjectDossier) -> str:
    """Render a ``.lnp`` / ``.mnp`` network topology SVG."""
    label = dossier.path.rsplit("/", 1)[-1] or "Network Project"
    devices = dossier.network_devices
    if not devices:
        return _fallback_card(
            title=label,
            badge=dossier.format_id.upper(),
            heading="No Network Devices Declared",
            detail="Manifest XML parsed cleanly with 0 <Device> entries.",
        )

    dw, dh = 188, 72
    cols = max(1, min(4, len(devices)))
    gap_x, gap_y = 56, 40
    pad_x, pad_y = 32, HEADER_HEIGHT + 30
    rows = (len(devices) + cols - 1) // cols
    w = min(MAX_CANVAS_WIDTH, max(760, pad_x * 2 + cols * dw + (cols - 1) * gap_x))
    h = min(MAX_CANVAS_HEIGHT, max(200, pad_y + rows * dh + (rows - 1) * gap_y + 40))

    parts = [_svg_open(w, h, css_class="logic-svg fbd-svg"), _svg_header(w, label, "NET")]
    dev_pos: dict[str, tuple[int, int]] = {}
    for idx, dev in enumerate(devices):
        col = idx % cols
        row = idx // cols
        dx = pad_x + col * (dw + gap_x)
        dy = pad_y + row * (dh + gap_y)
        dev_pos[dev.id] = (dx, dy)

    # Connector links
    for conn in dossier.network_connectors:
        src_id = str(conn.get("src") or conn.get("from") or conn.get("source") or "")
        dst_id = str(conn.get("dst") or conn.get("to") or conn.get("target") or "")
        spos = dev_pos.get(src_id)
        dpos = dev_pos.get(dst_id)
        if spos and dpos:
            parts.append(
                f'<line x1="{spos[0] + dw // 2}" y1="{spos[1] + dh // 2}" '
                f'x2="{dpos[0] + dw // 2}" y2="{dpos[1] + dh // 2}" '
                'stroke="var(--svg-wire, #525D6B)" stroke-width="1.6"/>'
            )

    for dev in devices:
        dx, dy = dev_pos[dev.id]
        ip_line = dev.ip or "No IP"
        sub_line = f"SN:{dev.subnet}" if dev.subnet else dev.type
        parts.append(
            _draw_block_box(
                dx,
                dy,
                dw,
                dh,
                title=dev.name or dev.id or "DEVICE",
                body_label=ip_line,
                sub_label=sub_line,
            )
        )

    parts.append("</svg>")
    return "".join(parts)

def _safe_stem(name: str, fallback: str) -> str:
    clean = _SAFE_STEM_RE.sub("_", name.strip()).strip("._")
    return clean[:48] if clean else fallback

def render_dossier_views(dossier: ProjectDossier) -> list[dict[str, str | None]]:
    """Generate rich diagram views with optional derived FBD/LAD toggle SVGs."""
    views: list[dict[str, str | None]] = []
    if dossier.metadata_only and any(d.code == "OA004" for d in dossier.diagnostics):
        views.append(
            {
                "fname": "oa004_metadata.svg",
                "title": dossier.path.rsplit("/", 1)[-1] or "oa004_metadata",
                "kind": "OA004",
                "svg": render_oa004_svg(dossier),
                "alt_kind": None,
                "alt_svg": None,
            }
        )
        return views

    if dossier.format_id in ("lnp", "mnp") or dossier.network_devices:
        views.append(
            {
                "fname": "network_topology.svg",
                "title": dossier.path.rsplit("/", 1)[-1] or "network_topology",
                "kind": "NET",
                "svg": render_network_svg(dossier),
                "alt_kind": None,
                "alt_svg": None,
            }
        )

    for idx, udf in enumerate(dossier.udfs, start=1):
        stem = _safe_stem(udf.identifier, f"udf_{idx}")
        views.append(
            {
                "fname": f"{stem}.svg",
                "title": udf.identifier or f"UDF {idx}",
                "kind": "UDF",
                "svg": render_udf_svg(udf),
                "alt_kind": None,
                "alt_svg": None,
            }
        )

    used_names: set[str] = {v["fname"] or "" for v in views}
    for idx, diagram in enumerate(dossier.diagrams, start=1):
        fallback = f"kop_{idx}" if diagram.kind == "kop" else f"fbd_{idx}"
        stem = _safe_stem(diagram.name, fallback)
        fname = f"{stem}.svg"
        if fname in used_names:
            fname = f"{stem}_{idx}.svg"
        used_names.add(fname)
        title = diagram.name or fallback
        has_blocks = bool(diagram.blocks)
        if diagram.kind == "kop":
            lad_nets = translate_fbd_to_lad(diagram) if has_blocks else []
            kop_svg = (
                render_lad_networks_svg(diagram, title=title, networks=lad_nets)
                if lad_nets
                else render_kop_svg(diagram, title=title, native=True)
            )
            sfc_model = extract_sfc_model(diagram) if has_blocks else None
            sfc_svg = render_diagram_sfc_svg(diagram) if sfc_model is not None else None
            views.append(
                {
                    "fname": fname,
                    "title": title,
                    "kind": "LAD",
                    "svg": kop_svg,
                    "alt_kind": "FBD" if has_blocks else None,
                    "alt_svg": render_fbd_svg(diagram, title=f"{title} (derived FBD)") if has_blocks else None,
                    "sfc_kind": "Inferred SFC / GRAFCET" if sfc_svg else None,
                    "sfc_svg": sfc_svg,
                }
            )
        else:
            lad_nets = translate_fbd_to_lad(diagram) if has_blocks else []
            lad_ok = bool(lad_nets)
            alt_nets_svg: str | None = None
            if len(diagram.blocks) >= 40:
                split_nets = partition_fbd_networks(diagram)
                if len(split_nets) >= 2:
                    alt_nets_svg = render_fbd_networks_svg(diagram, title=f"{title} (FBD Networks)")
            sfc_model = extract_sfc_model(diagram) if has_blocks else None
            sfc_svg = render_diagram_sfc_svg(diagram) if sfc_model is not None else None
            views.append(
                {
                    "fname": fname,
                    "title": title,
                    "kind": "UDF" if diagram.kind == "udf" else "FBD",
                    "svg": render_fbd_svg(diagram, title=title),
                    "alt_kind": "LAD" if lad_ok else None,
                    "alt_svg": (
                        render_lad_networks_svg(diagram, title=f"{title} (IEC LAD)", networks=lad_nets)
                        if lad_ok
                        else None
                    ),
                    "alt_hint": None if lad_ok else "lad_not_convertible",
                    "alt_nets_kind": "Networks" if alt_nets_svg else None,
                    "alt_nets_svg": alt_nets_svg,
                    "sfc_kind": "Inferred SFC / GRAFCET" if sfc_svg else None,
                    "sfc_svg": sfc_svg,
                }
            )

    if not views:
        views.append(
            {
                "fname": "overview.svg",
                "title": dossier.path.rsplit("/", 1)[-1] or "Project",
                "kind": dossier.format_id.upper(),
                "svg": _fallback_card(
                    title=dossier.path.rsplit("/", 1)[-1] or "Project",
                    badge=dossier.format_id.upper(),
                    heading="No Diagram Content",
                    detail="Project parsed cleanly with 0 diagrams and 0 UDFs.",
                ),
                "alt_kind": None,
                "alt_svg": None,
            }
        )
    return views

def render_dossier_svgs(dossier: ProjectDossier) -> list[tuple[str, str]]:
    """Generate ``(filename, svg_xml)`` pairs for all views in a ``ProjectDossier``."""
    return [(v["fname"] or "view.svg", v["svg"] or "") for v in render_dossier_views(dossier)]
