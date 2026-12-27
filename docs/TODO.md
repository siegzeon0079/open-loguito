# Roadmap (`open-loguito` / `open-zba`)

All tasks use the `L*` roadmap prefix.

## Phase 0 (`v0.1.0`) — Clean-Room Scaffold
- [x] `L0.1` Repository layout, `pyproject.toml`, `LICENSE`, `design_guidelines.md` copy (byte-for-byte from `open-awl`)
- [x] `L0.2` `limits.py` (4-sibling parity + JavaSer v5 bounds + `LimitExceededError`)
- [x] `L0.3` `detector.py`, `redact.py`, `diagnostics.py`, `xml_io.py`, `javaser.py` skeleton
- [x] `L0.4` `open-zba` CLI (`--version`, `inspect [--json]`) and bilingual docs

## Phase 1 (`v0.2.0`) — Full Pure-Stdlib Parsers & Corpus Verification
- [x] `L1.1` Unified domain model (`model.py`) with JSON-safe redacted serialization
- [x] `L1.2` Full JavaSer v5 reader + `parser_lsc.py` (`.lsc` / `.lld`, `0x77 0x71` → `OA004`)
- [x] `L1.3` `.lma` UDF XML (`parser_lma.py`) and `.lnp` / `.mnp` network ZIP (`parser_network.py`)
- [x] `L1.4` CLI wiring, synthetic parser tests, and bump to `v0.2.0`
- [x] `L1.5` Read-only anonymized local corpus sweep (nested ZIPs, `wrapper_zip`, 0 redaction leaks)
- [x] `L1.6` Docs sync and local commit on `main`
- [x] `L1.7` Eliminate `RecursionError` via stackless JavaSer heap trampoline & cycle-safe `_json_safe()`
- [x] `L1.8` Bump `v0.2.1`, re-verify 0-error corpus sweep, and commit locally on `main`

## Phase 2 — `.lma` / `.lnp` / `.mnp` Wiring
- [ ] `L2.1` Parse `.lma` UDF XML definitions, I/O terminals, and internal blocks
- [ ] `L2.2` Parse `.lnp` / `.mnp` multi-node network projects and cross-device connections

## Phase 3 — ISA-101.01 HTML Report & SVG Diagrams
- [ ] `L3.1` Self-contained ISA-101.01 HTML inspection dossier following `docs/design_guidelines.md`
- [ ] `L3.2` Clean-room SVG rendering for FBD (`.lsc`) and LAD (`.lld`) diagrams

## Phase 4 — Verification & Corpus Sweep
- [ ] `L4.1` Automated visual verification script for rendered HTML/SVG dossiers
- [ ] `L4.2` Read-only anonymized local corpus sweep (zero proprietary files committed)
