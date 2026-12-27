# open-loguito (`open-zba`)

**Clean-room offline inspector for Siemens LOGO!Soft Comfort archives (`.lsc`, `.lld`, `.lma`, `.lnp`, `.mnp`).**

*Pure Python `>=3.11` stdlib only · Zero runtime dependencies · MIT License · No vendor software required.*

---

## Supported Formats

| Format | Extension | Description | `v0.5.14` Status |
| :--- | :--- | :--- | :--- |
| LOGO! FBD Diagram | `.lsc` | Cleartext JavaSer v5 (`0x77 0x10`) | Full parser + ISA-101.01 HTML/SVG |
| LOGO! LAD Diagram | `.lld` | Cleartext JavaSer v5 (`0x77 0x10`, `LogoDrawingKOP`) | Full parser + ISA-101.01 HTML/SVG |
| LOGO! v8.4 / v9.0 Extended | `.lsc` | Encrypted header (`0x77 0x71`) | Metadata-only `(major, minor)` + `OA004` card (never decrypted) |
| LOGO! UDF XML | `.lma` | Plain XML (`<LOGO ...>`) | Full UDF parser + SVG/HTML report |
| LOGO! Network Project | `.lnp` / `.mnp` | ZIP containing `.lsc` + `<Project lscVersion="...">` | Full network parser + topology SVG/HTML |
| Mixed Sample Archive | `.zip` | Bundle with LOGO! files + companion docs (e.g. `.pdf`) | Detected as `wrapper_zip` (companions skipped) |

---

## Installation

```bash
pip install -e ".[dev]"
```

## Quick Start

```bash
open-zba --version
open-zba inspect project.lsc
open-zba inspect project.lsc --json
open-zba report project.lsc -o report.html --svg-dir svgs/
```

---

## Supported Formats & Protected Files

- **Cleartext `.lsc` & `.lld` (`0x77 0x10`, optional `0xAC 0xED 0x00 0x05` prefix — older LOGO!Soft Comfort v5.0–v8.3):** Fully inspected offline (diagrams, blocks, wiring, timers/counters/PID, message texts, VM mappings, symbolic names, comments, hardware/settings with redacted credentials).
- **Exact hardware cutoff:** a project whose target hardware is **`LOGO! 8.2` or earlier** is written as cleartext `0x77 0x10` (even when saved from LOGO!Soft Comfort v9.0); **`LOGO! 8.3` / `8.4` / `9.0`+** targets are written as protected `0x77 0x71`. **Tip:** if you own a protected file, open it in LOGO!Soft Comfort, switch the target hardware profile to `LOGO! 8.2` or earlier and save a copy to inspect it offline — no decryption or bypass involved. Protected files also expose `zoom_percent` and `figure_count` from the header.
- **Protected `.lsc` & `.lld` (`0x77 0x71`, preceded by `0xAC 0xED 0x00 0x05` — LOGO!Soft Comfort v8.4 / v9.0+):** **Metadata-only** — extracts version tuple `(major, minor)` and emits diagnostic **`OA004`** with an explanation card. Newer LOGO!Soft Comfort releases (v8.4 and v9.0, especially `.lld` Ladder diagrams) apply extended container protection past offset 119; `open-loguito` intentionally does **not** attempt to decrypt or bypass vendor protection.
- **`.lma` (UDF XML) & `.lnp`/`.mnp` (Network Project ZIP):** Fully inspected offline. If a `.lnp`/`.mnp` archive embeds a protected v8.4+/v9.0 `.lsc` diagram, the `<Project>` network XML and device IP topology are still extracted while the embedded diagram reports `OA004`.
- **Mixed Sample ZIPs (e.g., vendor packs with `.pdf` docs):** Unpacked safely within `MAX_ZIP_DEPTH = 3`; non-LOGO! companion files (`.pdf`, images, Office docs, etc.) are skipped cleanly.

---

## Disclaimers & Notices

### Trademark & Non-Affiliation
`open-loguito` / `open-zba` is an independent, community-developed open-source project. It is **not** affiliated with, endorsed by, or sponsored by Siemens AG. Siemens, LOGO!, and LOGO!Soft Comfort are trademarks or registered trademarks of Siemens AG. All product names are used strictly for technical interoperability description.

### Engineering & Industrial Safety
This tool is provided for **read-only offline inspection and documentation** only. Do **not** rely on its output alone to commission, modify, or verify safety-critical industrial control systems. Always validate control logic with the vendor engineering suite and qualified automation engineers.

### Clean-Room & Privacy
This repository is a clean-room MIT implementation built without vendor binaries, proprietary libraries, or decryption keys. Encrypted `0x77 0x71` archives (LSC v8.4/v9.0) are **never** decrypted; only the cleartext `(major, minor)` header is read and an `OA004` warning is emitted. Sensitive credential fields (`EmailSetting.password`, `DrawingProperties.fPassword`, `WiringDiagram.fPassword`, `Modular0.uploadPsw`) are always redacted to `<set>` or `<none>`.

### AI-Assisted Development
Portions of this codebase, test suite, and documentation were authored with AI assistance and reviewed under strict clean-room, pure-stdlib, and automated test constraints.
