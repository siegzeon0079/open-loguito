"""Decoded block-parameter and display-message record extraction."""

from __future__ import annotations

from typing import Any

from open_zba.javaser import JSerObject
from open_zba.model import (
    CounterParam,
    Diagram,
    MessageText,
    PidParam,
    TimerParam,
    rtf_to_plain_text,
)
from open_zba.parser_lsc_params import format_timer_preset
from open_zba.parser_lsc_values import (
    _as_str,
    _format_block_id,
    _short_class,
    _unwrap_int_or_ref,
    _xml_safe_char,
)


def _decode_message_lines(raw_rtf: Any) -> list[str]:
    if isinstance(raw_rtf, str):
        return [line.strip() for line in rtf_to_plain_text(raw_rtf).splitlines() if line.strip()]
    if not isinstance(raw_rtf, list):
        return []

    def resolved_ref(value: Any) -> tuple[str, str] | None:
        if not isinstance(value, JSerObject):
            return None
        fields = value.fields
        block = fields.get("fBlock")
        block_id = _format_block_id(block) if isinstance(block, JSerObject) else ""
        if not block_id:
            block_id = _as_str(fields.get("fBlockNumber") or fields.get("fBlock") or "")
        param = _as_str(
            fields.get("fParamName")
            or fields.get("fParameterName")
            or fields.get("fName")
            or fields.get("fParameter")
        )
        if block_id or param:
            return block_id, param
        return None

    def decode_item(item: JSerObject) -> str:
        contents = item.fields.get("fContents")
        if not isinstance(contents, list):
            return ""
        out: list[str] = []
        explicit_refs: list[Any] = []
        for key in ("fRef", "fParamRef", "fParameterRef", "fBlockRef"):
            ref = item.fields.get(key)
            if ref is not None:
                explicit_refs.append(ref)
        mp = item.fields.get("fMessageParameter")
        if isinstance(mp, JSerObject):
            explicit_refs.extend(mp.fields.get(key) for key in ("fRef", "fParamRef", "fParameterRef", "fBlockRef"))
        ref_index = 0
        i = 0
        while i < len(contents):
            code = contents[i]
            if not isinstance(code, int):
                i += 1
                continue
            if code in (20, 21, 22):
                ref = explicit_refs[ref_index] if ref_index < len(explicit_refs) else None
                ref_index += 1
                resolved = resolved_ref(ref)
                if resolved:
                    block_id, param = resolved
                    if code == 22:
                        out.append(f"[BAR:{block_id or 'IO'}]")
                    elif param:
                        out.append(f"[{block_id or 'B000'}.{param}]")
                    else:
                        out.append(f"[{block_id or 'PARAM'}]")
                else:
                    encoded = contents[i + 1] if i + 1 < len(contents) else None
                    trailing = contents[i + 2] if i + 2 < len(contents) else None
                    if code in (20, 22) and encoded == 0 and isinstance(trailing, int):
                        encoded = trailing
                    block_id = ""
                    if isinstance(encoded, int) and encoded > 0:
                        block_id = f"B{encoded:03d}"
                    if code == 20:
                        out.append(f"[{block_id or 'PARAM'}]")
                    elif code == 21:
                        param_code = trailing if isinstance(trailing, int) else "Param"
                        out.append(f"[{block_id or 'PARAM'}.{param_code}]")
                    else:
                        out.append(f"[BAR:{block_id or 'IO'}]")
                i += 3 if code in (20, 21, 22) and i + 2 < len(contents) else 1
                continue
            if code >= 32:
                out.append(_xml_safe_char(code))
            elif code in (20, 21):
                out.append("[B0xx.Param]" if code == 21 else "[B0xx]")
            elif code == 22:
                out.append("[BAR]" if isinstance(item.fields.get("fBarInfo"), JSerObject) else "[IO]")
            i += 1
        return "".join(out).strip("\x00 ").rstrip()

    lines: list[tuple[int, str]] = []
    for item in raw_rtf:
        if not isinstance(item, JSerObject) or _short_class(item.class_name) != "MessageLineRTF":
            continue
        line_number = item.fields.get("fLineNumber")
        try:
            number = int(line_number)
        except (TypeError, ValueError):
            number = 999
        text = decode_item(item)
        if text:
            lines.append((number, text))
    lines.sort(key=lambda pair: pair[0])
    return [text for _number, text in lines]

def _mark_nested_timers_seen(root: Any, seen_param_ids: set[int]) -> None:
    """Mark all ``Timer`` descendants reachable from ``root`` as consumed parameters."""
    stack: list[Any] = []
    if isinstance(root, JSerObject):
        stack.extend(root.fields.values())
    elif isinstance(root, (list, tuple)):
        stack.extend(root)
    elif isinstance(root, dict):
        stack.extend(root.values())
    visited: set[int] = set()
    while stack:
        cur = stack.pop()
        if isinstance(cur, JSerObject):
            oid = id(cur)
            if oid in visited:
                continue
            visited.add(oid)
            if _short_class(cur.class_name) == "Timer":
                seen_param_ids.add(oid)
                continue
            stack.extend(cur.fields.values())
            stack.extend(cur.annotations)
        elif isinstance(cur, (list, tuple)):
            stack.extend(cur)
        elif isinstance(cur, dict):
            stack.extend(cur.values())

def _record_param(param: Any, block_id: str, diagram: Diagram) -> None:
    if not isinstance(param, JSerObject):
        return
    sname = _short_class(param.class_name)
    if sname == "Timer":
        raw_pt = param.fields.get("fParamTime")
        formatted_pt = format_timer_preset(raw_pt)
        diagram.timers.append(
            TimerParam(
                block_id=block_id or _as_str(param.fields.get("fBlockNumber") or param.fields.get("fID") or ""),
                param_time=formatted_pt,
                passed_time=param.fields.get("fPassedTime"),
                available_time_units=param.fields.get("fAvailableTimeUnits"),
            )
        )
    elif sname == "CounterParameter":
        diagram.counters.append(
            CounterParam(
                block_id=block_id or _as_str(param.fields.get("fBlockNumber") or param.fields.get("fID") or ""),
                count=param.fields.get("fCount"),
                min_value=param.fields.get("fMin"),
                max_value=param.fields.get("fMax"),
                start_value=param.fields.get("fStartValue"),
                on_threshold=_unwrap_int_or_ref(param.fields.get("fOn")),
                off_threshold=_unwrap_int_or_ref(param.fields.get("fOff")),
                mode=param.fields.get("fMode"),
                long_counter=param.fields.get("fLongCounter"),
            )
        )
    elif sname == "PIDParameter":
        diagram.pids.append(
            PidParam(
                block_id=block_id or _as_str(param.fields.get("fBlockNumber") or param.fields.get("fID") or ""),
                loop_gain=param.fields.get("fLoopGain"),
                integral_timer=param.fields.get("fIntegralTimer"),
                sample_timer=param.fields.get("fSampleTimer"),
                setpoint=param.fields.get("fSetpoint"),
                manual_output=param.fields.get("fManualOutput"),
                direction=param.fields.get("fDirection"),
                decimal_place=param.fields.get("fDecimalPlace"),
            )
        )
    elif sname == "MessageParameter":
        rtf_entries = param.fields.get("fMessageRTFs")
        has_structured_text = isinstance(rtf_entries, list) and any(
            isinstance(entry, JSerObject) for entry in rtf_entries
        )
        if not has_structured_text:
            raw_lines = param.fields.get("fMessage")
            if isinstance(raw_lines, list):
                rows: list[str] = []
                for line in raw_lines:
                    if not isinstance(line, JSerObject) or _short_class(line.class_name) != "MessageLine":
                        continue
                    text = line.fields.get("fText")
                    if not isinstance(text, str):
                        continue
                    text = text.rstrip("\x00")
                    block_param = line.fields.get("fBlockParameter")
                    if isinstance(block_param, JSerObject):
                        ref_block = block_param.fields.get("fBlock")
                        ref_id = _format_block_id(ref_block) if isinstance(ref_block, JSerObject) else ""
                        param_name = _as_str(
                            block_param.fields.get("fParameterItemIdentifier")
                            or block_param.fields.get("fParameterName")
                            or block_param.fields.get("fName")
                            or ""
                        )
                        tag = f"[{ref_id or 'PARAM'}{'.' + param_name if param_name else ''}]"
                        position = line.fields.get("fParameterPosition")
                        try:
                            pos = max(0, min(len(text), int(position)))
                        except (TypeError, ValueError):
                            pos = len(text)
                        text = text[:pos] + tag + text[pos:]
                    rows.append(text)
                if len(rows) > 4:
                    rows = rows[:4]
                if rows:
                    normalized = (rows + [""] * 4)[:4]
                else:
                    normalized = []
                if normalized and any(text.strip() for text in normalized):
                    parent_block = param.fields.get("fBlock")
                    owning_id = _format_block_id(parent_block) if isinstance(parent_block, JSerObject) else block_id
                    existing = {
                        (message.block_id, tuple(message.lines), message.text_id)
                        for message in diagram.messages
                    }
                    text_id = _unwrap_int_or_ref(param.fields.get("fMsgNumber"))
                    key = (owning_id or "", tuple(normalized), text_id)
                    if key not in existing:
                        priority = _unwrap_int_or_ref(param.fields.get("fPriority"))
                        ack = param.fields.get("fReceipt")
                        char_set = param.fields.get("fDefaultCharSetID")
                        diagram.messages.append(
                            MessageText(
                                block_id=owning_id or "",
                                text_id=text_id,
                                char_set=char_set,
                                show_dest="BM",
                                priority=priority,
                                ack=ack,
                                lines=normalized,
                                message_line_rtf="\n".join(normalized),
                            )
                        )
    elif sname == "MessageParameter$MessageText":
        owner = param.fields.get("fOwner")
        owner_fields = owner.fields if isinstance(owner, JSerObject) else {}
        parent_block = owner_fields.get("fBlock")
        parent_fields = parent_block.fields if isinstance(parent_block, JSerObject) else owner_fields
        if isinstance(parent_block, JSerObject):
            owning_block_id = _format_block_id(parent_block)
        else:
            owning_block_id = ""
        priority = _unwrap_int_or_ref(parent_fields.get("fPriority"))
        if priority is None:
            priority = _unwrap_int_or_ref(owner_fields.get("fPriority"))
        ack = owner_fields.get("fReceipt")
        if not isinstance(ack, bool):
            ack = parent_fields.get("fReceipt")
        if not isinstance(ack, bool):
            ack = parent_fields.get("fAck")
        rtf = param.fields.get("fMessageLineRTF")
        lines = _decode_message_lines(rtf)
        clean_rtf = "\n".join(lines)
        diagram.messages.append(
            MessageText(
                block_id=owning_block_id or block_id or _as_str(param.fields.get("fBlockNumber") or param.fields.get("fID") or ""),
                text_id=param.fields.get("fTextID"),
                char_set=param.fields.get("fCharSet"),
                show_dest=param.fields.get("fShowDest"),
                show_on_web_server=param.fields.get("fShowOnWebServer"),
                ticker_type=param.fields.get("fTickerType"),
                message_line_rtf=clean_rtf,
                priority=priority,
                ack=ack,
                lines=lines,
            )
        )
