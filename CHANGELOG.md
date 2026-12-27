# Changelog

All notable changes to `open-loguito` (`open-zba`) are documented in this file.

The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/) and [Semantic Versioning](https://semver.org/).

## [0.1.0] - 2026-12-27

### Added
- Phase 0 clean-room scaffold (`open_zba` package, `open-zba` CLI, pure Python `>=3.11` stdlib only).
- `open_zba.limits`: 4-sibling archive parity bounds (`MAX_DECOMPRESSED_BYTES = 128 MiB`, `MAX_ZIP_TOTAL_BYTES = 256 MiB`, `MAX_ZIP_MEMBERS = 10,000`, `MAX_ZIP_DEPTH = 3`, `check_zip_limits()`, `decompress_zlib_bounded()`) plus JavaSer v5 bounds (`MAX_JSER_OBJECTS`, `MAX_JSER_ARRAY_LEN`, `MAX_JSER_DEPTH`, `MAX_JSER_STRING_BYTES`) and `LimitExceededError`.
- `open_zba.diagnostics`: `Diagnostic` dataclass and `OA004` encrypted-archive warning helper.
- `open_zba.redact`: mandatory credential redaction (`<set>` / `<none>`) for `EmailSetting.password`, `DrawingProperties.fPassword`, `WiringDiagram.fPassword`, and `Modular0.uploadPsw`.
- `open_zba.xml_io`: safe stdlib XML parsing helper rejecting DTD/ENTITY declarations.
- `open_zba.javaser`: bounded JavaSer v5 stream reader skeleton (`TC_BLOCKDATA(16)` `>4i`, `Hashtable`, `ArrayList`, `Vector`, `Date`).
- `open_zba.detector`: magic-byte and container detection for `.lsc`, `.lld`, `.lma`, `.lnp`, `.mnp`, and `0x77 0x71` encrypted headers (`OA004`).
- `open_zba.cli`: `open-zba --version` and `open-zba inspect <path> [--json]`.
- Bilingual `README.md` / `README.es.md`, `SECURITY.md`, `docs/design_guidelines.md` (byte-for-byte copy from `open-awl`), `docs/architecture.md`, and `docs/TODO.md`.
- Clean-room synthetic test suite (`tests/test_limits.py`, `tests/test_detector.py`, `tests/test_redact.py`).
