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
- Never commit hardcoded local filesystem paths or AI model names in code, docs, changelogs, or commit messages.

## Simulator & Bundle Rules

- `web/sim_core.js` and `web/sim_panel.js` are shared byte-for-byte with sibling inspectors per `docs/SIM_ARCHITECTURE.md`: NEVER add vendor-specific logic (`LOGO!`, `Siemens`, `9999`) to `sim_core.js` or `sim_panel.js`, and NEVER add DOM/`window` references to `sim_core.js`. Keep all LOGO!-specific logic in `web/sim_adapter_logo.js`.
- Keep every `.py`, `.js`, and `.css` file under `src/`, `web/`, and `scripts/` at or below 400 lines; keep `web/index.html` at or below 200 lines. Split by responsibility and preserve the existing public entrypoints and classic-script ordering.
- Whenever any file under `src/open_zba/` changes, run `.venv/bin/python3 scripts/build_demos.py` so `web/demos/open_zba.zip` stays byte-for-byte identical (enforced by `tests/test_pyodide_pkg.py`).

## Git Workflow

- Coding agents must ALWAYS work on a dedicated feature/fix branch (`feat/...`, `fix/...`).
- NEVER edit on, commit to, merge into, or tag `main`.

## Verification Gates

Run these exact commands before finishing changes:

```bash
.venv/bin/ruff check .
.venv/bin/pytest -q
node --test tests/test_sim_core.mjs
.venv/bin/python3 scripts/visual_verify.py
.venv/bin/python3 scripts/visual_verify_playwright.py
.venv/bin/python3 scripts/smoke_test.py
```

- The two visual gates are mandatory and must use headless Chrome/Chromium at 1280x800. They cover demo and simulator behavior, uploaded local files, embedded dossier state synchronization, CSP inheritance through blob/srcdoc frames, and must report zero console errors, page errors, CSP violations, failed requests, and 4xx/5xx responses.
- `scripts/visual_verify_playwright.py` requires the Playwright Python module to be available on `PYTHONPATH`; keep browser screenshots and temporary verification artifacts outside the worktree.
- Local sample-corpus verification also supports `.venv/bin/python3 scripts/test_samples.py --sim`.

## Docs & Versioning

- Follow strict SemVer 2.0.0.
- On every release, keep these files synchronized:
  - `README.md`
  - `README.es.md`
  - `CHANGELOG.md`
  - `docs/architecture.md`
  - `docs/SIM_ARCHITECTURE.md`
  - `docs/TODO.md`
  - `web/index.html` (`?v=<version>` cache-busters)
