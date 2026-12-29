"""LOGO! LCD and TDE HMI visualizations."""

from __future__ import annotations

import html
import json
import re

from open_zba.model import ProjectDossier, rtf_to_plain_text

_CTRL_CHARS_RE = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\ud800-\udfff\ufffe\uffff]")

_BACKLIGHTS = {
    "M8": ("Startup", "amber"),
    "M25": ("BM backlight", "white"),
    "M26": ("TDE backlight", "white"),
    "M27": ("Charset/page switch", "amber"),
    "M28": ("BM amber alarm", "amber"),
    "M29": ("BM red alarm", "red"),
    "M30": ("TDE amber alarm", "amber"),
    "M31": ("TDE red alarm", "red"),
}

_TINT_PALETTE = {
    "default": "#dff4ce",
    "white": "#f1f5f9",
    "dark-green": "#a7f3d0",
    "amber": "#fde68a",
    "red": "#fca5a5",
}


def _trace_screen_backlight(dossier: ProjectDossier, block_id: str) -> str:
    """Find the highest-priority backlight reached downstream from a message block."""
    start = str(block_id or "").upper()
    if not start:
        return "default"
    found: set[str] = set()
    front = {start}
    for _ in range(4):
        next_front: set[str] = set()
        for diagram in dossier.diagrams:
            for connection in diagram.connections:
                source = str(getattr(connection, "source_block", "") or "").upper()
                target = str(getattr(connection, "target_block", "") or "").upper()
                if source in front:
                    next_front.add(target)
                    if target in {"M29", "M31", "M28", "M30", "M25", "M26"}:
                        found.add(target)
        if not next_front:
            break
        front = next_front
    if found & {"M29", "M31"}:
        return "red"
    if found & {"M28", "M30"}:
        return "amber"
    if found & {"M25", "M26"}:
        return "dark-green" if _is_v9(dossier) else "white"
    return "default"


def _is_v9(dossier: ProjectDossier) -> bool:
    text = f"{dossier.hardware or ''} {dossier.settings}".lower()
    return "9.0" in text or "9.1" in text or "0ba3" in text


def detect_backlight_flags(dossier: ProjectDossier) -> list[dict[str, str]]:
    found: set[str] = set()
    for diagram in dossier.diagrams:
        for block in diagram.blocks:
            block_id = str(getattr(block, "id", "") or "").upper()
            if block_id in _BACKLIGHTS:
                found.add(block_id)
    v9 = _is_v9(dossier)
    flags = []
    for block_id in ("M8", "M25", "M26", "M27", "M28", "M29", "M30", "M31"):
        if block_id not in found:
            continue
        meaning, color = _BACKLIGHTS[block_id]
        if v9 and block_id in ("M25", "M26"):
            color = "dark-green"
            meaning += " (0BA3 dark green)"
        flags.append({"id": block_id, "block_id": block_id, "meaning": meaning, "color": color})
    return flags


def _esc(value: object) -> str:
    text = "" if value is None else _CTRL_CHARS_RE.sub("", str(value))
    if "JSerObject(" in text:
        return ""
    return html.escape(text, quote=True)


def _enum_label(value: object, values: dict[object, str], fallback: str) -> str:
    if isinstance(value, str):
        return value
    return values.get(value, fallback)


def _show_dest(value: object) -> str:
    return _enum_label(value, {0: "BM", 1: "TDE", 2: "BM+TDE"}, "-" if value in (None, "") else str(value))


def _ticker(value: object) -> str:
    return _enum_label(value, {0: "Off", 1: "Line", 2: "Char"}, "-" if value in (None, "") else str(value))


def _charset(value: object) -> str:
    return _enum_label(value, {0: "Set 1", 1: "Set 2"}, "-" if value in (None, "") else str(value))


def _family(dossier: ProjectDossier) -> str:
    hw = f"{dossier.hardware or ''} {dossier.settings}".lower()
    if "9.0" in hw or "9.1" in hw or "0ba3" in hw:
        return "9.1"
    if "0ba5" in hw or "logo 5" in hw or "logo5" in hw or "0ba4" in hw or "logo 4" in hw or "logo4" in hw:
        return "0BA5"
    if "0ba6" in hw or "logo 6" in hw or "logo6" in hw:
        return "0BA6"
    if "0ba7" in hw or "logo 7" in hw or "logo7" in hw:
        return "0BA7"
    if (not hw or "unknown" in hw) and dossier.version.major is not None and dossier.version.major <= 7:
        return "0BA6"
    return "0BA8"


def render_hmi_panel_html(dossier: ProjectDossier) -> str:
    messages = [message for diagram in dossier.diagrams for message in diagram.messages]
    flags = detect_backlight_flags(dossier)
    if not messages and not flags:
        return ""

    family = _family(dossier)
    bm_cols, bm_rows = (12, 4) if family in ("0BA5", "0BA6", "0BA7") else (16, 6)
    tde_cols, tde_rows = (20, 6)
    if family == "9.1":
        canvas_note = " 320×176 BM / 480×208 TDE graphical canvas"
    elif family == "0BA8":
        canvas_note = ""
    else:
        canvas_note = ""

    cards = []
    for index, message in enumerate(messages):
        lines = list(message.lines) if getattr(message, "lines", None) else rtf_to_plain_text(message.message_line_rtf).splitlines()
        cards.append((index, message, [line.replace("\r", "") for line in lines]))
    backlight = _trace_screen_backlight(dossier, getattr(cards[0][1], "block_id", "") if cards else "")
    tint = _TINT_PALETTE.get(backlight, _TINT_PALETTE["default"])

    def lcd_rows(cols: int, rows: int, message_lines: list[str]) -> str:
        result = []
        for row in range(rows):
            text = message_lines[row] if row < len(message_lines) else ""
            text = text[:cols].ljust(cols)
            result.append(f'<div class="hmi-lcd-row">{_esc(text)}</div>')
        return "".join(result)

    first = cards[0] if cards else None
    if first:
        first_message = first[1]
        first_lines = first[2]
        block_id = getattr(first_message, "block_id", "") or ""
        priority = getattr(first_message, "priority", "")
        ack = getattr(first_message, "ack", "")
        destination = _show_dest(getattr(first_message, "show_dest", None))
        ticker = _ticker(getattr(first_message, "ticker_type", None))
        charset = _charset(getattr(first_message, "char_set", None))
    else:
        first_message = None
        first_lines = []
        block_id = priority = ack = destination = ticker = charset = ""

    flag_pills = "".join(
        f'<button type="button" class="hmi-pill hmi-light-btn hmi-light-{_esc(flag["color"])}" data-hmi-tint="{_TINT_PALETTE.get(flag["color"], _TINT_PALETTE["default"])}">{_esc(flag["block_id"])} {_esc(flag["meaning"])}</button>'
        for flag in flags
    )
    if flags:
        flag_pills += f'<button type="button" class="hmi-pill hmi-light-btn hmi-tint-default" data-hmi-tint="{_TINT_PALETTE["default"]}">Default</button>'
    else:
        flag_pills = '<span class="hmi-pill">No wired backlight flags</span>'
    screen_options = "".join(
        f'<option value="{index}">{_esc(getattr(message, "block_id", "") or f"MSG #{index + 1}")}</option>'
        for index, message, _lines in cards
    ) if cards else ""

    message_meta = []
    for index, message, _lines in cards:
        screen_backlight = _trace_screen_backlight(dossier, getattr(message, "block_id", "") or "")
        message_meta.append({
            "block": getattr(message, "block_id", "") or f"MSG #{index + 1}",
            "priority": getattr(message, "priority", None),
            "ack": getattr(message, "ack", None),
            "destination": _show_dest(getattr(message, "show_dest", None)),
            "ticker": _ticker(getattr(message, "ticker_type", None)),
            "charset": _charset(getattr(message, "char_set", None)),
            "tint": _TINT_PALETTE[screen_backlight],
        })

    return (
        '<section class="hmi-bezel-card">'
        '<div class="hmi-bezel-head"><div><strong data-i18n="hmi_title">LOGO! LCD / TDE HMI</strong>'
        f'<span class="hmi-family">{_esc(family)}</span></div>'
        '<div class="hmi-controls">'
        '<button type="button" class="hmi-device hmi-active" data-hmi-device="BM">BM</button>'
        '<button type="button" class="hmi-device" data-hmi-device="TDE">TDE</button>'
        f'<select class="hmi-screen" aria-label="Message screen">{screen_options}</select>'
        '</div></div>'
        f'<div class="hmi-meta" data-hmi-meta=\'{html.escape(json.dumps(message_meta), quote=True)}\'>'
        f'<span class="hmi-pill" data-hmi-field="block">Block ID {_esc(block_id)}</span>'
        f'<span class="hmi-pill" data-hmi-field="priority">Priority {_esc(priority if priority not in (None, "") else "-")}</span>'
        f'<span class="hmi-pill" data-hmi-field="ack">Ack {_esc(ack if ack not in (None, "") else "-")}</span>'
        f'<span class="hmi-pill" data-hmi-field="destination">Destination {_esc(destination if destination not in (None, "") else "-")}</span>'
        f'<span class="hmi-pill" data-hmi-field="ticker">Ticker {_esc(ticker if ticker not in (None, "") else "-")}</span>'
        f'<span class="hmi-pill" data-hmi-field="charset">Charset {_esc(charset if charset not in (None, "") else "-")}</span>'
        f'{flag_pills}</div>'
        f'<div class="hmi-lcd-wrap hmi-bm" style="--hmi-tint:{tint}" data-hmi-bm-cols="{bm_cols}" data-hmi-bm-rows="{bm_rows}" data-hmi-tde-cols="{tde_cols}" data-hmi-tde-rows="{tde_rows}" '
        f'data-hmi-lines=\'{html.escape(json.dumps([lines for _i, _m, lines in cards]), quote=True)}\'>'
        f'<div class="hmi-lcd" data-hmi-bm>{lcd_rows(bm_cols, bm_rows, first_lines)}</div>'
        f'<div class="hmi-lcd hmi-tde-lcd" data-hmi-tde>{lcd_rows(tde_cols, tde_rows, first_lines)}</div>'
        '</div>'
        f'<div class="hmi-geometry">{bm_rows}×{bm_cols} BM / {tde_rows}×{tde_cols} TDE{canvas_note}</div>'
        '<details class="hmi-fallback"><summary>Plain-text fallback</summary>'
        '<table><thead><tr><th>Block</th><th>Text ID</th><th>Plain Text</th></tr></thead><tbody>'
        + "".join(
            f'<tr><td class="mono">{_esc(getattr(message, "block_id", ""))}</td>'
            f'<td>{_esc(getattr(message, "text_id", ""))}</td>'
            f'<td>{_esc(" / ".join(lines))}</td></tr>'
            for _, message, lines in cards
        )
        + '</tbody></table></details>'
        '<script>(function(){'
        'var card=document.currentScript.closest(".hmi-bezel-card");'
        'if(!card)return;'
        'var wrap=card.querySelector(".hmi-lcd-wrap");'
        'var setTint=function(color){wrap.style.setProperty("--hmi-tint",color)};'
        'var lines=[];try{lines=JSON.parse(wrap.dataset.hmiLines||"[]")}catch(e){lines=[]}'
        'function pad(rows,cols,index){var source=lines[index]||[];var out=[];'
        'for(var r=0;r<rows;r++){var text=(source[r]||"").slice(0,cols);out.push(text.padEnd(cols," "))}'
        'return out}'
        'function paint(index){var bm=card.querySelector("[data-hmi-bm]");var td=card.querySelector("[data-hmi-tde]");'
        'var set=function(el,items){el.innerHTML=items.map(function(v){return \'<div class="hmi-lcd-row">\'+v.replace(/&/g,"&amp;").replace(/</g,"&lt;").replace(/>/g,"&gt;")+\'</div>\'}).join("")};'
        'set(bm,pad(Number(wrap.dataset.hmiBmRows),Number(wrap.dataset.hmiBmCols),index));'
        'set(td,pad(Number(wrap.dataset.hmiTdeRows),Number(wrap.dataset.hmiTdeCols),index))}'
        'card.querySelectorAll("[data-hmi-device]").forEach(function(button){button.addEventListener("click",function(){'
        'card.querySelectorAll("[data-hmi-device]").forEach(function(b){b.classList.remove("hmi-active")});'
        'button.classList.add("hmi-active");wrap.classList.toggle("hmi-tde-mode",button.dataset.hmiDevice==="TDE")})});'
        'var select=card.querySelector(".hmi-screen");if(select)select.addEventListener("change",function(){var index=Number(select.value)||0;paint(index);'
        'var meta=card.querySelector(".hmi-meta");var items=[];try{items=JSON.parse(meta.dataset.hmiMeta||"[]")}catch(e){items=[]}var item=items[index]||{};'
        'var labels={block:"Block ID ",priority:"Priority ",ack:"Ack ",destination:"Destination ",ticker:"Ticker ",charset:"Charset "};'
        'Object.keys(labels).forEach(function(key){var el=meta.querySelector("[data-hmi-field="+key+"]");if(el)el.textContent=labels[key]+(item[key]===undefined||item[key]===null||item[key]===""?"-":item[key])});'
        'if(item.tint)setTint(item.tint);'
        '});'
        'card.querySelectorAll(".hmi-light-btn").forEach(function(button){button.addEventListener("click",function(){'
        'card.querySelectorAll(".hmi-light-btn").forEach(function(b){b.classList.remove("hmi-active")});'
        'button.classList.add("hmi-active");setTint(button.dataset.hmiTint||"'+_TINT_PALETTE["default"]+'")})});'
        '})();</script></section>'
    )
