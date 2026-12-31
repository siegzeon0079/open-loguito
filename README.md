# open-loguito (`open-zba`)

> **Early Development (0.x):** This project is in early development. Features and interfaces may change between releases.

Pure-Python offline inspector & ISA-101.01 visualizer for Siemens LOGO!Soft Comfort (`.lsc`, `.lld`, `.lma`, `.lnp`, `.mnp`).

English | [Español](README.es.md)

[![Version](https://img.shields.io/badge/version-v0.10.1-2563EB)](https://github.com/siegzeon0079/open-loguito/releases/tag/v0.10.1)
[![Python](https://img.shields.io/badge/python-%3E%3D3.11-3776AB)](https://www.python.org/)
[![Dependencies](https://img.shields.io/badge/dependencies-zero%20(stdlib)-16A34A)](#overview--key-features)
[![License: MIT](https://img.shields.io/badge/license-MIT-0F172A)](LICENSE)
[![Live Web App](https://img.shields.io/badge/web%20app-GitHub%20Pages-0EA5E9)](https://siegzeon0079.github.io/open-loguito/)

---

## Overview & Key Features

![open-loguito ISA-101.01 Web UI showing Pump Control FBD diagram in light mode](docs/assets/isa101_web_ui.png)

| LOGO! LCD / TDE Message Preview (Light) | Network Project & Topology (Dark) |
| --- | --- |
| ![LOGO! BM/TDE Message Text LCD preview rendered by open-loguito](docs/assets/isa101_lcd_preview.png) | ![open-loguito dark-mode plant network project showing Ethernet topology and FBD logic](docs/assets/isa101_hardware_dark.png) |

- **Zero-Dependency Pure-Stdlib Core (`>=3.11`):** No third-party runtime packages. Runs locally via CLI or 100% client-side in the browser via **Pyodide** (zero server uploads — files stay in browser RAM).
- **Multi-Format Offline Inspection:** Parses `.lsc` (FBD), `.lld` (native KOP/LAD), `.lma` (UDF macros), `.lnp`/`.mnp` (network projects), and wrapper `.zip` bundles (up to `MAX_ZIP_DEPTH = 3`).
- **ISA-101.01 & IEC 61131-3 Visualizers:**
  - Real-coordinate FBD SVG layout with adaptive box widths, obstacle-free bus corridors, `96px` cut-connector stub clearance, and `16384px` mega-diagram support.
  - **Split FBD Networks Mode (`FBD | Networks | LAD`):** Automatically partitions large (`>= 40`-block) FBD sheets into compact, numbered network cards packed by topological depth.
  - **Clean-Room FBD -> IEC 61131-3 LAD Translator** and **Native KOP (`.lld`) -> IEC LAD** lowering.
  - **IEC 61131-3 Structured Text (`ST`):** Deterministic FBD/LAD/UDF lowering with a per-diagram `ST` view (`Copy ST` / `Download .st`) and project `.st` export (`--st-out` in CLI, `Export IEC ST (.st)` in the web shell).
- **Interactive Client-Side PLC Simulator:** Zero-dependency 3-layer modular JS engine (`web/sim_core.js`, `web/sim_adapter_logo.js`, `web/sim_panel.js`) running 100% in the browser with `Run`/`Pause`/`Step`/`Reset`, auto-generated `I`/`C`/`F`/`AI`/`Q`/`AQ`/`M` controls, live FBD/LAD power-flow highlights, live LCD Message Text + `M25`/`M28`/`M29` backlight preview with `↑↓←→` glyphs, standalone `.lma` UDF `IN`/`OUT` simulation, and active-diagram scoping for multi-diagram `.zip`/`.lnp` archives.
- **Interactive ISA-101.01 HTML Dossier:** 7-tab layout (`Blocks & Diagrams`, `Message Texts (LCD / TDE)`, `Symbol Table`, `Cross-Reference`, `Lint`, `Hardware`, `Export`), Block Explorer, Light/Dark theme, `EN | ES` language toggle, `Classic | Compact` density with `localStorage` persistence, `FBD | Networks | LAD | ST | IL` (+ conditional `SFC (Inferred)`) per-diagram toggle, `Fit | 100%` zoom, and `2x` HiDPI PNG export (`Save PNG` / `Copy PNG`).
- **Security & Safety:** Bounded zip/zlib/JavaSer resource limits with a shared cumulative ZIP decompression budget (`limits.py`), UTF-16/UTF-32 XML DTD/entity defense and XXE rejection (`xml_io.py`), recursive secret-token redaction (`<set>` / `<none>` only), CSV formula neutralization, and sandboxed iframe + CSP hardening.

---

## Supported & Protected Format Matrix

| Format | Extension | Description | `v0.10.1` Status |
| :--- | :--- | :--- | :--- |
| **LOGO! FBD** | `.lsc` | Cleartext `0x77 0x10` (LOGO! 8.2 or earlier target) | Full FBD, Networks, IEC LAD, ST, IL & live simulation |
| **LOGO! KOP / LAD** | `.lld` | Cleartext `0x77 0x10` native Ladder | Full native KOP, IEC LAD, ST, IL & live simulation |
| **Protected `.lsc` / `.lld`** | `.lsc`, `.lld` | `0x77 0x71` (LOGO! 8.3 / 8.4 / 9.0+ target) | Metadata-only (`OA004`) |
| **UDF Macro** | `.lma` | XML User-Defined Function block | Full UDF SVG, I/O, pins, ST, IL & live `IN`/`OUT` simulation |
| **Network Project** | `.lnp`, `.mnp` | ZIP container (`<Project>` XML + embedded diagrams) | Full topology, diagrams, ST, IL & active-diagram simulation |
| **Bundle Archive** | `.zip` | Wrapper archive containing LOGO! files | Recursive (`MAX_ZIP_DEPTH = 3`) & active-diagram simulation |

> [!NOTE]
> **LOGO! 8.2 vs 8.3/8.4/9.0+ Cutoff (`OA004`):** LOGO!Soft Comfort v8.3/v8.4/v9.0 writes `0x77 0x71` protected containers when targeting **LOGO! 8.3+** hardware. `open-loguito` extracts only the cleartext `(major, minor, zoom_percent, figure_count)` header and emits `OA004` — it **never** attempts to decrypt or bypass vendor protection.
>
> **Tip:** If you own a cleartext project saved for LOGO! 8.3+ and want full offline inspection, open it in LOGO!Soft Comfort, switch the hardware target to **LOGO! 8.2** (or earlier), and save a copy.

---

## Quick Start

### Live Browser App (Zero Install)
Open **[https://siegzeon0079.github.io/open-loguito/](https://siegzeon0079.github.io/open-loguito/)** and drop any `.lsc`, `.lld`, `.lma`, `.lnp`, `.mnp`, or `.zip` file directly into the Drop Zone.

### Local CLI
```bash
git clone https://github.com/siegzeon0079/open-loguito.git
cd open-loguito
python3 -m venv .venv
.venv/bin/pip install -e ".[dev]"

open-zba --version
open-zba inspect path/to/project.lsc
open-zba report path/to/project.lsc -o dossier.html --st-out program.st
```

---

## Sibling Ecosystem

| Repository | Target Platform | Formats |
| :--- | :--- | :--- |
| **[open-smc2](https://github.com/siegzeon0079/open-smc2)** | Omron Sysmac Studio | `.smc2` |
| **[open-awl](https://github.com/siegzeon0079/open-awl)** | Siemens STEP 7 (Classic) | `.s7p`, `.zip` |
| **[open-zap](https://github.com/siegzeon0079/open-zap)** | Siemens TIA Portal | `.zap*`, `.ap*` |
| **[open-ab](https://github.com/siegzeon0079/open-ab)** | Rockwell / Allen-Bradley (Studio 5000, RSLogix 500, CCW, PanelView, PowerFlex) | `.ACD`, `.L5X`, `.L5K`, `.RSS`, `.ccwarc`, `.apa`, `.csf`, `.iuux` |
| **[open-loguito](https://github.com/siegzeon0079/open-loguito)** | **Siemens LOGO!Soft Comfort** | **`.lsc`, `.lld`, `.lma`, `.lnp`, `.mnp`, `.zip`** |

---

## Development & Verification

```bash
.venv/bin/ruff check .
.venv/bin/pytest -q
node --test tests/test_sim_core.mjs
.venv/bin/python3 scripts/visual_verify.py
.venv/bin/python3 scripts/smoke_test.py
```

- Parallel local sample corpus testing: `python scripts/test_samples.py` (supports `-j`/`--workers` and optional `--sim` for 5×50 ms Node simulation smoke checks; `Samples/` is local-only and gitignored).

- [docs/architecture.md](docs/architecture.md) — pipeline architecture, decoders, and multi-view rendering overview.
- [docs/SIM_ARCHITECTURE.md](docs/SIM_ARCHITECTURE.md) — 3-layer modular simulator architecture (`SimProgramIR`, `PlcSimEngine`, vendor adapters, and reusable UI panel).
- [docs/LOGO_FORMAT.md](docs/LOGO_FORMAT.md) — clean-room container, JavaSer v5, `0x77 0x71` (`OA004`), and `.lsc`/`.lld`/`.lma`/`.lnp`/`.mnp` format specification.
- [docs/LOGO_PROGRAMMING_GUIDE.md](docs/LOGO_PROGRAMMING_GUIDE.md) — LOGO! block opcodes, parameter decoding, `CLOCK` cams, UDFs, and `FBD`/`LAD`/`ST`/`IL`/`SFC` view mappings.

---

## Disclaimers & Notices

### AS-IS / No Warranty
This software is provided **AS IS**, without warranties of any kind, express or implied, including fitness for a particular purpose and merchantability.

### Trademark & Non-Affiliation
`open-loguito` (`open-zba`) is an independent, clean-room open-source project. Siemens, LOGO!, and LOGO!Soft Comfort are registered trademarks of Siemens AG. This project is not affiliated with, endorsed by, or sponsored by Siemens AG.

### Engineering & Industrial Safety
This tool is provided for **read-only offline inspection, documentation, and educational review only**. It must **not** be used as the sole basis for safety-critical decisions, commissioning, or modifying live industrial control systems. Always verify logic in the official vendor engineering environment before deploying to physical hardware.

### Clean-Room & Privacy
`open-loguito` is implemented in pure Python using clean-room analysis of public/cleartext structures. It never decrypts or bypasses protected `0x77 0x71` containers (`OA004`), automatically redacts stored passwords (`<set>` / `<none>`), and runs 100% locally in CLI or browser RAM with zero telemetry or file uploads.

### AI-Assisted Development
Portions of this codebase, documentation, and test suite were developed with AI coding assistance and reviewed, tested, and verified by the maintainer.
