"""Diagram cards and Block Explorer HTML fragments."""

from __future__ import annotations

import base64

from open_zba.fbd_to_st import lower_diagram_to_st
from open_zba.model import ProjectDossier
from open_zba.render_html_utils import _esc
from open_zba.render_il import render_diagram_il


def _build_diagram_cards_and_explorer(
    dossier: ProjectDossier, views: list[dict[str, str | None]], diagram_for_view: dict[int, object]
) -> tuple[list[str], list[str]]:
    # Build Diagram cards with optional FBD|Networks|LAD|ST toggle + Save PNG + Copy PNG + Download SVG
    svg_cards: list[str] = []
    for pos, view in enumerate(views):
        idx = pos + 1
        fname = view["fname"] or f"view_{idx}.svg"
        svg_xml = view["svg"] or ""
        alt_kind = view["alt_kind"]
        alt_svg = view["alt_svg"]
        alt_nets_svg = view.get("alt_nets_svg")
        sfc_svg = view.get("sfc_svg")
        vkind = view["kind"] or "FBD"
        vtitle = view["title"] or fname
        svg_b64 = base64.b64encode(svg_xml.encode("utf-8")).decode("ascii")
        png_name = fname[:-4] + ".png" if fname.lower().endswith(".svg") else f"{fname}.png"
        card_id = f"diag-card-{idx}"
        diagram = diagram_for_view.get(pos)
        st_text = lower_diagram_to_st(diagram) if diagram is not None else None
        il_text = render_diagram_il(diagram) if diagram is not None else None
        st_btn = (
            '<button type="button" data-toggle-view="st">ST</button>'
            if st_text is not None
            else ""
        )
        il_btn = (
            '<button type="button" data-toggle-view="il">IL</button>'
            if il_text is not None
            else ""
        )
        toggle_html = ""
        alt_wrap_html = ""
        nets_wrap_html = ""
        st_wrap_html = ""
        il_wrap_html = ""
        nets_btn = (
            '<button type="button" data-toggle-view="nets" data-i18n="fbd_nets">Networks</button>'
            if alt_nets_svg
            else ""
        )
        sfc_btn = (
            '<button type="button" data-toggle-view="sfc" data-i18n="sfc_inferred">SFC (Inferred)</button>'
            if sfc_svg
            else ""
        )
        sfc_wrap_html = f'<div class="svg-wrap svg-view-sfc">{sfc_svg}</div>' if sfc_svg else ""
        if view.get("alt_hint") == "lad_not_convertible":
            toggle_html = (
                '<div class="seg">'
                f'<button type="button" class="active" data-toggle-view="native">{_esc(vkind)}</button>'
                f'{nets_btn}'
                f'{sfc_btn}'
                '<button type="button" disabled data-toggle-view="alt" data-lad-disabled="1" '
                'title="Native FBD only \u2014 not faithfully convertible to LAD" '
                'data-i18n-title="lad_not_conv">LAD</button>'
                f'{st_btn}'
                f'{il_btn}'
                '</div>'
            )
        if alt_kind and alt_svg:
            toggle_html = (
                '<div class="seg">'
                f'<button type="button" class="active" data-toggle-view="native">{_esc(vkind)}</button>'
                f'{nets_btn}'
                f'{sfc_btn}'
                f'<button type="button" data-toggle-view="alt">{_esc(alt_kind)}</button>'
                f'{st_btn}'
                f'{il_btn}'
                '</div>'
            )
            alt_wrap_html = f'<div class="svg-wrap svg-view-alt">{alt_svg}</div>'
        if (st_btn or il_btn or sfc_btn) and not toggle_html:
            toggle_html = (
                '<div class="seg">'
                f'<button type="button" class="active" data-toggle-view="native">{_esc(vkind)}</button>'
                f'{sfc_btn}'
                f'{st_btn}'
                f'{il_btn}'
                '</div>'
            )
        if alt_nets_svg:
            nets_wrap_html = f'<div class="svg-wrap svg-view-nets">{alt_nets_svg}</div>'
        if st_text is not None:
            st_name = fname[:-4] + ".st" if fname.lower().endswith(".svg") else f"{fname}.st"
            st_id = f"st-code-{idx}"
            st_b64 = base64.b64encode(st_text.encode("utf-8")).decode("ascii")
            st_wrap_html = (
                '<div class="st-wrap svg-view-st">'
                '<div class="code-head">'
                f'<span class="mono">{_esc(st_name)}</span>'
                '<div class="card-actions">'
                f'<button type="button" class="btn" data-copy-st="{st_id}" '
                'data-i18n="copy_st">Copy ST</button>'
                f'<a class="btn btn-primary" download="{_esc(st_name)}" data-i18n="download_st" '
                f'href="data:text/plain;base64,{st_b64}">Download .st</a>'
                '</div></div>'
                f'<pre class="code-well"><code id="{st_id}">{_esc(st_text)}</code></pre>'
                '</div>'
            )
        if il_text is not None:
            il_name = fname[:-4] + ".il" if fname.lower().endswith(".svg") else f"{fname}.il"
            il_id = f"il-code-{idx}"
            il_b64 = base64.b64encode(il_text.encode("utf-8")).decode("ascii")
            il_wrap_html = (
                '<div class="il-wrap svg-view-il">'
                '<div class="code-head">'
                f'<span class="mono">{_esc(il_name)}</span>'
                '<div class="card-actions">'
                f'<button type="button" class="btn" data-copy-st="{il_id}" '
                'data-i18n="copy_il">Copy IL</button>'
                f'<a class="btn btn-primary" download="{_esc(il_name)}" data-i18n="download_il" '
                f'href="data:text/plain;base64,{il_b64}">Download .il</a>'
                '</div></div>'
                f'<pre class="code-well"><code id="{il_id}">{_esc(il_text)}</code></pre>'
                '</div>'
            )
        svg_cards.append(
            f'<div class="card" id="{card_id}" data-diagram-name="{_esc(vtitle)}">'
            f'<div class="card-head"><span class="mono">{_esc(vtitle)}</span>'
            '<div class="card-actions">'
            f'{toggle_html}'
            '<div class="seg"><button type="button" class="active" data-zoom="fit" data-i18n="fit">Fit</button>'
            '<button type="button" data-zoom="100" data-i18n="zoom100">100%</button></div>'
            f'<button type="button" class="btn" data-copy-png="1" data-i18n="copy_png">Copy PNG</button>'
            f'<button type="button" class="btn" data-save-png="{_esc(png_name)}" data-i18n="save_png">Save PNG</button>'
            f'<a class="btn" download="{_esc(fname)}" data-i18n="download_svg" '
            f'href="data:image/svg+xml;base64,{svg_b64}">Download SVG</a>'
            '</div></div>'
            f'<div class="svg-wrap svg-view-native">{svg_xml}</div>'
            f'{nets_wrap_html}'
            f'{alt_wrap_html}'
            f'{sfc_wrap_html}'
            f'{st_wrap_html}'
            f'{il_wrap_html}</div>'
        )

    # Build Block Explorer sidebar items (Section 2 canonical layout)
    be_items: list[str] = []
    if views:
        be_items.append('<div class="be-group-lbl" data-i18n="be_diagrams">Diagrams</div>')
        for idx, view in enumerate(views, start=1):
            fname = view["fname"] or f"view_{idx}.svg"
            vtitle = view["title"] or fname
            badge_lbl = view["kind"] or "FBD"
            active_cls = " active" if idx == 1 else ""
            search_key = f"{badge_lbl} {vtitle} {fname}".lower()
            be_items.append(
                f'<button type="button" class="be-item{active_cls}" '
                f'data-target-card="diag-card-{idx}" data-search="{_esc(search_key)}">'
                f'<span class="be-name">{_esc(vtitle)}</span>'
                f'<span class="be-badge">{_esc(badge_lbl)}</span></button>'
            )
    block_be: list[str] = []
    for diag in dossier.diagrams:
        for blk in diag.blocks:
            bname = blk.name or blk.id
            params_str = ""
            if blk.params:
                pairs = [
                    f"{k}={v}"
                    for k, v in blk.params.items()
                    if isinstance(v, (str, int, float, bool)) and "JSerObject(" not in str(v)
                ]
                if pairs:
                    params_str = f" [{', '.join(pairs)}]"
            detail = (
                f"{blk.opcode or 'BLK'} {blk.id} — {bname}"
                + params_str
                + (f" ({blk.comment})" if blk.comment else "")
            )
            search_key = f"{blk.opcode} {blk.id} {bname} {blk.comment}".lower()
            block_be.append(
                f'<button type="button" class="be-item" data-search="{_esc(search_key)}" '
                f'data-detail="{_esc(detail)}">'
                f'<span class="be-name">{_esc(bname)}</span>'
                f'<span class="be-badge">{_esc(blk.opcode or "BLK")}</span></button>'
            )
    if block_be:
        be_items.append('<div class="be-group-lbl" data-i18n="be_blocks">Blocks</div>')
        be_items.extend(block_be)
    if dossier.udfs:
        be_items.append('<div class="be-group-lbl" data-i18n="be_udfs">UDFs</div>')
        for u in dossier.udfs:
            uname = u.identifier or u.guid_value
            detail = f"UDF {uname} (v{u.version or '-'}, IN:{u.in_counter or 0}, OUT:{u.out_counter or 0})"
            be_items.append(
                f'<button type="button" class="be-item" data-search="{_esc(uname.lower())}" '
                f'data-detail="{_esc(detail)}">'
                f'<span class="be-name">{_esc(uname)}</span>'
                '<span class="be-badge">UDF</span></button>'
            )
    if dossier.network_devices:
        be_items.append('<div class="be-group-lbl" data-i18n="be_devices">Network Devices</div>')
        for dev in dossier.network_devices:
            dname = dev.name or dev.id
            detail = f"{dname} · {dev.type or 'LOGO'} · IP {dev.ip or '-'}"
            be_items.append(
                f'<button type="button" class="be-item" data-search="{_esc((dname + " " + dev.ip).lower())}" '
                f'data-detail="{_esc(detail)}">'
                f'<span class="be-name">{_esc(dname)}</span>'
                '<span class="be-badge">NET</span></button>'
            )
    if not block_be and not dossier.udfs and not dossier.network_devices:
        if dossier.metadata_only and any(d.code == "OA004" for d in dossier.diagnostics):
            be_items.append('<div class="be-empty" data-i18n="be_empty_oa004">No blocks (OA004 metadata-only)</div>')
        else:
            be_items.append('<div class="be-empty" data-i18n="be_empty">No blocks extracted</div>')

    return svg_cards, be_items

def _build_compact_diagram_cards(views: list[dict[str, str | None]]) -> list[str]:
    # Build compact stacked diagram cards (1:1 parity with open-awl .compact-block-card)
    compact_diag_cards: list[str] = []
    for idx, view in enumerate(views, start=1):
        vtitle = view["title"] or view["fname"] or f"view_{idx}"
        vkind = view["kind"] or "FBD"
        svg_xml = view["svg"] or ""
        compact_diag_cards.append(
            f'<article class="compact-block-card">'
            f'<div class="compact-block-head"><span class="mono">{_esc(vtitle)}</span>'
            f'<span class="badge">{_esc(vkind)}</span></div>'
            f'<div class="svg-wrap">{svg_xml}</div></article>'
        )

    return compact_diag_cards
