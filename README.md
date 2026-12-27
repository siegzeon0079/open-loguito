# open-loguito (`open-zba`)

**Clean-room offline inspector for Siemens LOGO!Soft Comfort archives (`.lsc`, `.lld`, `.lma`, `.lnp`, `.mnp`).**

*Pure Python `>=3.11` stdlib only · Zero runtime dependencies · MIT License · No vendor software required.*

---

## Supported Formats

| Format | Extension | Description | `v0.2.1` Status |
| :--- | :--- | :--- | :--- |
| LOGO! FBD Diagram | `.lsc` | Cleartext JavaSer v5 (`0x77 0x10`) | Full stream parser + unified IR |
| LOGO! LAD Diagram | `.lld` | Cleartext JavaSer v5 (`0x77 0x10`, `LogoDrawingKOP`) | Full stream parser + unified IR |
| LOGO! v8.4 / v9.0 Extended | `.lsc` | Encrypted header (`0x77 0x71`) | Metadata-only `(major, minor)` + `OA004` warning (never decrypted) |
| LOGO! UDF XML | `.lma` | Plain XML (`<LOGO ...>`) | Full UDF block/connector parser |
| LOGO! Network Project | `.lnp` / `.mnp` | ZIP containing `.lsc` + `<Project lscVersion="...">` | Full network device + embedded `.lsc` parser |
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
```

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
