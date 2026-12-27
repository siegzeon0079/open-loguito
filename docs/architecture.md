# Architecture (`open-loguito` / `open-zba`)

## Overview
`open-loguito` is a pure-stdlib Python `>=3.11` clean-room offline inspector for Siemens LOGO!Soft Comfort project archives (`.lsc`, `.lld`, `.lma`, `.lnp`, `.mnp`).

## Module Layout (`src/open_zba/`)
- **`limits.py`**: DoS hardening bounds aligned with `open-ab`, `open-awl`, `open-zap`, and `open-smc2`, plus JavaSer v5 limits (`MAX_JSER_OBJECTS`, `MAX_JSER_ARRAY_LEN`, `MAX_JSER_DEPTH = 512`, `MAX_JSER_STRING_BYTES`).
- **`diagnostics.py`**: Structured `Diagnostic` records and `OA004` encrypted-archive warnings.
- **`redact.py`**: Mandatory credential redaction (`<set>` / `<none>`) for sensitive password fields.
- **`xml_io.py`**: Safe stdlib XML loader rejecting DTD/ENTITY declarations.
- **`model.py`**: Unified pure-stdlib domain model (`ProjectDossier`, `Diagram`, `BlockNode`, `ConnectionEdge`, `CommentNote`, `TimerParam`, `CounterParam`, `PidParam`, `MessageText`, `VmMapping`, `UdfBlock`, `NetworkDevice`, `DrawingHistoryEntry`) with `_json_safe()` serialization.
- **`javaser.py`**: Bounded Java Serialization v5 stream reader supporting full cleartext `.lsc`/`.lld` streams to EOF (optional `0xACED 0x0005` header, `TC_PROXYCLASSDESC`, `TC_ENUM`, `Hashtable`, `ArrayList`, `Vector`, `Date`).
- **`detector.py`**: Magic-byte and structure classifier for cleartext `0x77 0x10` (`.lsc` / `.lld`), encrypted `0x77 0x71` (`OA004`, metadata-only), plain XML `.lma`, ZIP-based `.lnp`/`.mnp` network projects, and mixed `wrapper_zip` bundles.
- **`parser_lsc.py`**: Full `.lsc`/`.lld` extractor and metadata-only `0x77 0x71` handler.
- **`parser_lma.py`**: `.lma` UDF XML extractor.
- **`parser_network.py`**: Bounded `.lnp`/`.mnp` network ZIP extractor skipping non-LOGO! companion entries cleanly.
- **`render_svg.py`**: ISA-101.01 / IEC 61131-3 SVG renderers for FBD (`.lsc`), KOP/LAD (`.lld`), UDF (`.lma`), network topology (`.lnp`/`.mnp`), and `OA004` metadata-only fallback cards.
- **`render_html.py`**: Self-contained single-file ISA-101.01 HTML dossier generator (offline-safe, Light/Dark, Classic/Compact, EN/ES, `hardware.csv` + `dossier.json` exports).
- **`cli.py`**: `open-zba` command-line entrypoint (`--version`, `inspect <path> [--json]`, `report <path> -o <out.html> [--svg-dir <dir>]`).
- **`web/` & `scripts/`**: Offline GitHub Pages 3-part shell (`index.html`, `styles.css`, `app.js`), 5 synthetic demos (`build_demos.py`), pure-stdlib headless Chromium CDP verifier (`visual_verify.py`), and HTTP smoke test (`smoke_test.py`).
