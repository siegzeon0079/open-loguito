# Architecture (`open-loguito` / `open-zba`)

## Overview
`open-loguito` is a pure-stdlib Python `>=3.11` clean-room offline inspector for Siemens LOGO!Soft Comfort project archives (`.lsc`, `.lld`, `.lma`, `.lnp`, `.mnp`).

## Module Layout (`src/open_zba/`)
- **`limits.py`**: DoS hardening bounds aligned with `open-ab`, `open-awl`, `open-zap`, and `open-smc2`, plus JavaSer v5 limits (`MAX_JSER_OBJECTS`, `MAX_JSER_ARRAY_LEN`, `MAX_JSER_DEPTH`, `MAX_JSER_STRING_BYTES`).
- **`diagnostics.py`**: Structured `Diagnostic` records and `OA004` encrypted-archive warnings.
- **`redact.py`**: Mandatory credential redaction (`<set>` / `<none>`) for sensitive password fields.
- **`xml_io.py`**: Safe stdlib XML loader rejecting DTD/ENTITY declarations.
- **`javaser.py`**: Minimal bounded Java Serialization v5 stream reader skeleton (`TC_BLOCKDATA(16)` `>4i`, `Hashtable`, `ArrayList`, `Vector`, `Date`).
- **`detector.py`**: Magic-byte and structure classifier for cleartext `0x77 0x10` (`.lsc` / `.lld`), encrypted `0x77 0x71` (`OA004`, metadata-only), plain XML `.lma`, and ZIP-based `.lnp`/`.mnp` network projects.
- **`cli.py`**: `open-zba` command-line entrypoint (`--version`, `inspect <path> [--json]`).
