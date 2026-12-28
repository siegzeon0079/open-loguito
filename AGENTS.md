# AGENTS.md

Guidance for coding agents working on `open-loguito`.

## Runtime & License

- Pure Python `>=3.11`, standard library only — zero runtime dependencies.
- MIT license.
- Distribution package: `open_zba`; CLI entrypoint: `open-zba`.

## Hard Safety & Clean-Room Rules

- Never decrypt, bypass, or attempt to parse protected `0x77 0x71` (`OA004`) LOGO! 8.3+ archives. Extract header metadata only and report `OA004`.
- Always redact credentials as `<set>` or `<none>`.
- Never commit real corpus files, `Samples/`, or sample filenames in code, tests, docs, or commit messages.
- Use English-only ASCII identifiers in synthetic demos and tests.
- Never modify `docs/design_guidelines.md`; it is locked byte-for-byte to sibling `open-awl`.

## Verification Gates

Run these exact commands before finishing changes:

```bash
.venv/bin/ruff check .
.venv/bin/pytest -q
.venv/bin/python3 scripts/visual_verify.py
.venv/bin/python3 scripts/smoke_test.py
```

## Docs & Versioning

- Follow strict SemVer 2.0.0.
- On every release, keep these files synchronized:
  - `README.md`
  - `README.es.md`
  - `CHANGELOG.md`
  - `docs/architecture.md`
  - `docs/TODO.md`
