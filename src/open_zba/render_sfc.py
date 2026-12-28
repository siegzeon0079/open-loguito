"""Conditional inferred SFC/GRAFCET rendering."""

from __future__ import annotations

import html
from dataclasses import dataclass, field

from open_zba.model import BlockNode, Diagram


@dataclass(slots=True)
class SfcStep:
    id: str
    label: str = ""
    actions: list[str] = field(default_factory=list)


@dataclass(slots=True)
class SfcTransition:
    id: str
    source: str
    target: str
    condition: str = ""


@dataclass(slots=True)
class SfcAction:
    step_id: str
    kind: str
    target: str


@dataclass(slots=True)
class SfcModel:
    initial_step: str = "S0"
    steps: list[SfcStep] = field(default_factory=list)
    transitions: list[SfcTransition] = field(default_factory=list)
    actions: list[SfcAction] = field(default_factory=list)


def _opcode(block: BlockNode) -> str:
    return (block.opcode or "").upper().replace("-", "_").replace("/", "_")


def _incoming(diagram: Diagram, block_id: str) -> list[str]:
    return [edge.source_block for edge in diagram.connections if edge.target_block == block_id]


def _outgoing(diagram: Diagram, block_id: str) -> list[str]:
    return [edge.target_block for edge in diagram.connections if edge.source_block == block_id]


def _targets(diagram: Diagram, block: BlockNode) -> list[str]:
    targets: list[str] = []
    for target_id in _outgoing(diagram, block.id):
        target = next((b for b in diagram.blocks if b.id == target_id), None)
        if target and _opcode(target) in {"Q", "MSG", "TON", "TOF", "TONR", "TON_TOF", "RS", "SHREG", "SHIFT_REG"}:
            targets.append(target_id)
    return targets


def _timer_chain(diagram: Diagram) -> list[list[BlockNode]]:
    timers = [b for b in diagram.blocks if _opcode(b) in {"TON", "TOF", "TONR", "TON_TOF"}]
    timer_by_id = {b.id: b for b in timers}
    block_by_id = {b.id: b for b in diagram.blocks}
    chains: list[list[BlockNode]] = []

    for start in timers:
        # BFS along directed paths (direct or through non-timer intermediate logic)
        chain: list[BlockNode] = [start]
        visited_timers: set[str] = {start.id}
        frontier = list(_outgoing(diagram, start.id))
        visited_nodes: set[str] = {start.id}
        while frontier and len(chain) < 12:
            nid = frontier.pop(0)
            if nid in visited_nodes or nid not in block_by_id:
                continue
            visited_nodes.add(nid)
            if nid in timer_by_id and nid not in visited_timers:
                visited_timers.add(nid)
                chain.append(timer_by_id[nid])
            frontier.extend(_outgoing(diagram, nid))
        if len(chain) >= 2:
            chains.append(chain)
    chains.sort(key=len, reverse=True)
    return chains


def _lad_coil_pairs(diagram: Diagram) -> list[list[BlockNode]]:
    # Only qualify true Set/Reset coil pairs targeting the same operand (not arbitrary shared inputs).
    return []


def _format_target_label(block: BlockNode) -> str:
    """Format an action target using real ID/name and opcode without bare duplication."""
    op = (block.opcode or "").upper()
    bid = block.id or op
    name = (block.name or "").strip()
    if op in {"Q", "M", "AQ", "AM", "NQ", "NAQ"}:
        return f"{bid} ({name})" if name and name.upper() != bid.upper() else bid
    if op and bid.upper() != op:
        return f"{bid} ({op})"
    return name or bid


def extract_sfc_model(diagram: Diagram) -> SfcModel | None:
    rs = [b for b in diagram.blocks if _opcode(b) in {"RS", "SR"}]
    shifts = [b for b in diagram.blocks if _opcode(b) in {"SHREG", "SHIFT_REG"}]
    ladder_pairs = _lad_coil_pairs(diagram)
    timer_chains = _timer_chain(diagram)

    candidate_stages: list[BlockNode] = []
    if len(rs) >= 2:
        candidate_stages.extend(rs)
    if ladder_pairs:
        for pair in ladder_pairs:
            candidate_stages.extend(pair)
    if shifts:
        candidate_stages.extend(shifts)

    if timer_chains:
        candidate_stages.extend(timer_chains[0][:12])

    unique: dict[str, BlockNode] = {}
    for block in candidate_stages:
        unique.setdefault(block.id, block)
    if len(unique) < 2:
        return None

    # Require identifiable transitions: incoming expression/source or timer/RS/shift linkage.
    sequential = list(unique.values())
    has_transition = any(_incoming(diagram, block.id) for block in sequential)
    if not has_transition:
        return None

    steps = [SfcStep(id="S0", label="Initial step", actions=[])]
    actions: list[SfcAction] = []
    for index, block in enumerate(sequential[:12], start=1):
        step_id = f"S{index}"
        kind = "N"
        op = _opcode(block)
        if op in {"RS", "SR"} or op in {"M", "AM"}:
            kind = "S"
        step_actions: list[str] = []
        targets = _targets(diagram, block)
        for target in targets:
            target_block = next((b for b in diagram.blocks if b.id == target), None)
            if target_block:
                action_kind = kind
                target_label = _format_target_label(target_block)
                step_actions.append(f"{action_kind} | {target_label}")
                actions.append(SfcAction(step_id, action_kind, target_block.id))
        if not step_actions:
            step_actions.append(f"{kind} | {_format_target_label(block)}")
        steps.append(SfcStep(id=step_id, label=block.name or block.id, actions=step_actions))

    transitions: list[SfcTransition] = []
    for index, step in enumerate(steps[:-1]):
        target = steps[index + 1].id
        source_block = sequential[index] if index < len(sequential) else None
        sources = _incoming(diagram, source_block.id) if source_block else []
        condition = sources[0] if sources else "sequence"
        if index == 0:
            source = "S0"
        else:
            source = steps[index].id
        transitions.append(SfcTransition(id=f"T{index + 1}", source=source, target=target, condition=condition))

    # Close the cycle when enough stages exist.
    if len(steps) > 1:
        transitions.append(
            SfcTransition(id=f"T{len(transitions) + 1}", source=steps[-1].id, target="S0", condition="complete")
        )
    return SfcModel(initial_step="S0", steps=steps, transitions=transitions, actions=actions)


def _esc(value: object) -> str:
    return html.escape(str(value), quote=True)


def render_diagram_sfc_svg(diagram: Diagram) -> str | None:
    model = extract_sfc_model(diagram)
    if model is None:
        return None

    width = 760
    step_height = 58
    top = 114
    gap = 118
    height = top + gap * max(0, len(model.steps) - 1) + 110
    center_x = 330

    parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" class="logic-svg sfc-svg" viewBox="0 0 {width} {height}" role="img" style="background:var(--svg-bg, #FFFFFF);">',
        '<rect x="0" y="0" width="100%" height="100%" fill="var(--svg-bg, #FFFFFF)"/>',
        "<style>",
        ".sfc-title{font:700 16px ui-sans-serif,system-ui,sans-serif;fill:var(--svg-var-lbl, #1E242B)}",
        ".sfc-sub{font:11px ui-sans-serif,system-ui,sans-serif;fill:var(--svg-pin-lbl, #525D6B)}",
        ".sfc-step{font:700 13px ui-monospace,SFMono-Regular,Menlo,Consolas,monospace;fill:var(--svg-var-lbl, #1E242B)}",
        ".sfc-text{font:11px ui-monospace,SFMono-Regular,Menlo,Consolas,monospace;fill:var(--svg-var-lbl, #1E242B)}",
        ".sfc-qual{font:700 11px ui-monospace,SFMono-Regular,Menlo,Consolas,monospace;fill:var(--svg-var-lbl, #1E242B)}",
        ".sfc-line{stroke:var(--svg-wire, #525D6B);stroke-width:2;fill:none}",
        "</style>",
        '<text x="24" y="28" class="sfc-title">SFC (Inferred) / SFC (Inferido)</text>',
        '<text x="24" y="48" class="sfc-sub">Derived sequential inference (latches/timers); not native LOGO! SFC</text>',
    ]

    positions: dict[str, tuple[int, int]] = {}
    for index, step in enumerate(model.steps):
        y = top + index * gap
        positions[step.id] = (center_x, y)
        if step.id == model.initial_step:
            parts.append(
                f'<rect x="{center_x - 62}" y="{y - 27}" width="124" height="{step_height}" rx="3" fill="var(--svg-box, #FFFFFF)" stroke="var(--svg-box-stroke, #525D6B)" stroke-width="2"/>'
                f'<rect x="{center_x - 57}" y="{y - 22}" width="114" height="{step_height - 10}" rx="2" fill="none" stroke="var(--svg-box-stroke, #525D6B)" stroke-width="1"/>'
                f'<text x="{center_x}" y="{y + 7}" text-anchor="middle" class="sfc-step">{_esc(step.id)} · {_esc(step.label)}</text>'
            )
        else:
            parts.append(
                f'<rect x="{center_x - 62}" y="{y - 27}" width="124" height="{step_height}" rx="3" fill="var(--svg-box, #FFFFFF)" stroke="var(--svg-box-stroke, #525D6B)" stroke-width="2"/>'
                f'<text x="{center_x}" y="{y + 7}" text-anchor="middle" class="sfc-step">{_esc(step.id)} · {_esc(step.label)}</text>'
            )
        action_text = step.actions[:3]
        if action_text:
            action_x = center_x + 92
            qual_w = 26
            row_h = 22
            action_h = row_h * len(action_text)
            action_y = y - action_h // 2
            # Determine dynamic width based on longest target label
            parsed_actions: list[tuple[str, str]] = []
            for action in action_text:
                if " | " in action:
                    q, lbl = action.split(" | ", 1)
                elif " " in action:
                    q, lbl = action.split(" ", 1)
                else:
                    q, lbl = "N", action
                parsed_actions.append((q.strip(), lbl.strip()))
            max_lbl = max((len(lbl) for _, lbl in parsed_actions), default=8)
            action_w = max(166, qual_w + 18 + max_lbl * 7)
            # Standard GRAFCET horizontal connector stub from Step box to Action box
            parts.append(
                f'<line x1="{center_x + 62}" y1="{y}" x2="{action_x}" y2="{y}" class="sfc-line"/>'
                f'<rect x="{action_x}" y="{action_y}" width="{action_w}" height="{action_h}" rx="2" fill="var(--svg-box, #FFFFFF)" stroke="var(--svg-box-stroke, #525D6B)" stroke-width="1.2"/>'
                f'<rect x="{action_x}" y="{action_y}" width="{qual_w}" height="{action_h}" rx="1" fill="var(--svg-box-hdr, #E2E8F0)" stroke="var(--svg-box-stroke, #525D6B)" stroke-width="1"/>'
            )
            for aindex, (qual, lbl) in enumerate(parsed_actions):
                ry = action_y + aindex * row_h
                if aindex > 0:
                    parts.append(
                        f'<line x1="{action_x}" y1="{ry}" x2="{action_x + action_w}" y2="{ry}" stroke="var(--svg-box-stroke, #525D6B)" stroke-width="1"/>'
                    )
                parts.append(
                    f'<text x="{action_x + qual_w // 2}" y="{ry + 15}" text-anchor="middle" class="sfc-qual">{_esc(qual)}</text>'
                    f'<text x="{action_x + qual_w + 8}" y="{ry + 15}" class="sfc-text">{_esc(lbl)}</text>'
                )

    for index, transition in enumerate(model.transitions):
        if transition.target == "S0":
            continue
        source_index = next((i for i, step in enumerate(model.steps) if step.id == transition.source), None)
        target_index = next((i for i, step in enumerate(model.steps) if step.id == transition.target), None)
        if source_index is None or target_index is None:
            continue
        y = top + source_index * gap + gap // 2
        label = transition.condition[:16]
        box_w = max(84, len(label) * 7 + 18)
        label_cx = center_x - 94
        box_x = label_cx - box_w // 2
        parts.append(
            f'<path d="M {center_x} {top + source_index * gap + 31} V {y - 7}" class="sfc-line"/>'
            f'<line x1="{center_x - 48}" y1="{y}" x2="{center_x + 48}" y2="{y}" stroke="var(--svg-wire, #525D6B)" stroke-width="4"/>'
            f'<rect x="{box_x}" y="{y - 12}" width="{box_w}" height="24" rx="3" fill="var(--svg-bg, #FFFFFF)" stroke="var(--svg-box-stroke, #525D6B)"/>'
            f'<text x="{label_cx}" y="{y + 4}" text-anchor="middle" class="sfc-text">{_esc(label)}</text>'
            f'<path d="M {center_x} {y + 7} V {top + target_index * gap - 27}" class="sfc-line"/>'
        )

    if len(model.steps) > 1:
        last_y = top + (len(model.steps) - 1) * gap
        loop_y = top - 45
        s0_top = top - 27
        parts.append(
            f'<path d="M {center_x} {last_y + 31} V {last_y + 55} H 100 V {loop_y} H {center_x} V {s0_top}" class="sfc-line"/>'
            f'<text x="106" y="{loop_y - 6}" class="sfc-text">loop / complete</text>'
        )
    parts.append("</svg>")
    return "".join(parts)
