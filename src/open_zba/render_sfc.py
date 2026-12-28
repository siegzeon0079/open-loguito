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
    by_id = {b.id: b for b in timers}
    chains: list[list[BlockNode]] = []
    for timer in timers:
        chain = [timer]
        downstream = _outgoing(diagram, timer.id)
        for target_id in downstream:
            target = by_id.get(target_id)
            if target:
                chain.append(target)
        if len(chain) >= 2:
            chains.append(chain)
    if len(timers) >= 2:
        chains.append(timers)
    return chains


def _lad_coil_pairs(diagram: Diagram) -> list[list[BlockNode]]:
    m_blocks = [b for b in diagram.blocks if (b.opcode or "").upper() in {"M", "AM"}]
    pairs: list[list[BlockNode]] = []
    for index, block in enumerate(m_blocks):
        if block.id in {paired.id for pair in pairs for paired in pair}:
            continue
        for other in m_blocks[index + 1 :]:
            incoming = set(_incoming(diagram, block.id))
            if incoming & set(_incoming(diagram, other.id)):
                pairs.append([block, other])
                break
    return pairs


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

    timer_qualified = False
    timer_blocks = [b for b in diagram.blocks if _opcode(b) in {"TON", "TOF", "TONR", "TON_TOF"}]
    if len(timer_blocks) >= 2:
        for chain in timer_chains:
            if len(chain) >= 2 and any(
                target
                for timer in chain
                for target in _outgoing(diagram, timer.id)
                if (next((b for b in diagram.blocks if b.id == target), None) is not None)
            ):
                timer_qualified = True
                break
    if timer_qualified:
        candidate_stages.extend(timer_blocks[: max(0, 2)])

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
                step_actions.append(f"{action_kind} {target_block.opcode or target_block.id}")
                actions.append(SfcAction(step_id, action_kind, target_block.id))
        if not step_actions:
            step_actions.append(f"{kind} {block.name or block.id}")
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
    top = 86
    gap = 118
    height = top + gap * max(0, len(model.steps) - 1) + 110
    center_x = 330

    parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}" role="img">',
        '<rect x="0" y="0" width="100%" height="100%" fill="var(--svg-canvas, #fff)"/>',
        '<style>',
        '.sfc-title{font:700 16px sans-serif;fill:var(--ink-primary,#1e242b)}',
        '.sfc-sub{font:11px sans-serif;fill:var(--ink-secondary,#525d6b)}',
        '.sfc-step{font:700 13px sans-serif;fill:var(--ink-primary,#1e242b)}',
        '.sfc-text{font:11px sans-serif;fill:var(--ink-primary,#1e242b)}',
        '.sfc-line{stroke:var(--svg-wire,#525d6b);stroke-width:2;fill:none}',
        '</style>',
        '<text x="24" y="28" class="sfc-title">Inferred SFC / GRAFCET</text>',
        '<text x="24" y="48" class="sfc-sub">Inferred SFC / GRAFCET Inferido · Derived sequential inference (latches/timers); not native LOGO! SFC</text>',
    ]

    positions: dict[str, tuple[int, int]] = {}
    for index, step in enumerate(model.steps):
        y = top + index * gap
        positions[step.id] = (center_x, y)
        if step.id == model.initial_step:
            parts.append(
                f'<rect x="{center_x - 62}" y="{y - 27}" width="124" height="{step_height}" rx="3" fill="var(--svg-box,#fff)" stroke="var(--svg-wire,#525d6b)" stroke-width="2"/>'
                f'<rect x="{center_x - 57}" y="{y - 22}" width="114" height="{step_height - 10}" rx="2" fill="none" stroke="var(--svg-wire,#525d6b)" stroke-width="1"/>'
                f'<text x="{center_x}" y="{y + 7}" text-anchor="middle" class="sfc-step">{_esc(step.id)} · {_esc(step.label)}</text>'
            )
        else:
            parts.append(
                f'<rect x="{center_x - 62}" y="{y - 27}" width="124" height="{step_height}" rx="3" fill="var(--svg-box,#fff)" stroke="var(--svg-wire,#525d6b)" stroke-width="2"/>'
                f'<text x="{center_x}" y="{y + 7}" text-anchor="middle" class="sfc-step">{_esc(step.id)} · {_esc(step.label)}</text>'
            )
        action_text = step.actions[:3]
        if action_text:
            action_x = center_x + 92
            action_y = y - 24
            action_h = 24 + 18 * len(action_text)
            parts.append(
                f'<rect x="{action_x}" y="{action_y}" width="166" height="{action_h}" rx="3" fill="var(--svg-box,#fff)" stroke="var(--svg-wire,#525d6b)" stroke-width="1"/>'
            )
            for aindex, action in enumerate(action_text):
                parts.append(f'<text x="{action_x + 8}" y="{action_y + 18 + aindex * 18}" class="sfc-text">{_esc(action)}</text>')

    for index, transition in enumerate(model.transitions):
        if transition.target == "S0":
            continue
        source_index = next((i for i, step in enumerate(model.steps) if step.id == transition.source), None)
        target_index = next((i for i, step in enumerate(model.steps) if step.id == transition.target), None)
        if source_index is None or target_index is None:
            continue
        y = top + source_index * gap + gap // 2
        parts.append(
            f'<path d="M {center_x} {top + source_index * gap + 31} V {y - 7}" class="sfc-line"/>'
            f'<line x1="{center_x - 48}" y1="{y}" x2="{center_x + 48}" y2="{y}" stroke="var(--svg-wire,#525d6b)" stroke-width="4"/>'
            f'<rect x="{center_x - 128}" y="{y - 12}" width="68" height="24" rx="3" fill="var(--svg-canvas,#fff)" stroke="var(--svg-wire,#525d6b)"/>'
            f'<text x="{center_x - 94}" y="{y + 4}" text-anchor="middle" class="sfc-text">{_esc(transition.condition[:16])}</text>'
            f'<path d="M {center_x} {y + 7} V {top + target_index * gap - 31}" class="sfc-line"/>'
        )

    if len(model.steps) > 1:
        last_y = top + (len(model.steps) - 1) * gap
        parts.append(
            f'<path d="M {center_x} {last_y + 31} V {last_y + 55} H 100 V {top - 15} H {center_x}" class="sfc-line"/>'
            '<text x="106" y="' + str(top - 20) + '" class="sfc-text">loop / complete</text>'
        )
    parts.append("</svg>")
    return "".join(parts)
