"""Parallel local sample-archive runner for open-loguito (pure stdlib)."""

from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import sys
import time
from concurrent.futures import ProcessPoolExecutor
from functools import partial
from pathlib import Path

_REPO_ROOT = Path(__file__).resolve().parent.parent
_SRC_DIR = _REPO_ROOT / "src"
if str(_SRC_DIR) not in sys.path:
    sys.path.insert(0, str(_SRC_DIR))
_SIM_ADAPTER = _REPO_ROOT / "web" / "sim_adapter_logo.js"

_EXTENSIONS = (".lsc", ".lld", ".lma", ".lnp", ".zip")
_DEFAULT_DIRS = ("Samples",)

_SIM_NODE_SCRIPT = r"""
const fs = require("fs");
const adapterPath = process.argv[1];
const payload = JSON.parse(fs.readFileSync(0, "utf8"));
const { loadLogoProgram } = require(adapterPath);
const projects = Array.isArray(payload.projects) ? payload.projects : [];
let exceptions = 0;
let nanCount = 0;
let unsupportedCount = 0;
let entryCount = 0;
const unsupportedIds = [];
const entryIds = [];
const errors = [];
for (const project of projects) {
  try {
    const engine = loadLogoProgram(project);
    for (let i = 0; i < 5; i++) engine.step(50);
    const snap = engine.getSnapshot();
    const values = Object.values(snap.analog || {}).concat(Object.values(snap.blockOutputs || {}));
    for (const value of values) {
      if (typeof value === "number" && Number.isNaN(value)) nanCount++;
    }
    const unsupported = Array.isArray(engine.unsupportedBlocks) ? engine.unsupportedBlocks : [];
    const entry = Array.isArray(engine.entryBlocks) ? engine.entryBlocks : [];
    unsupportedCount += unsupported.length;
    entryCount += entry.length;
    for (const id of unsupported) unsupportedIds.push(String(id));
    for (const id of entry) entryIds.push(String(id));
  } catch (err) {
    exceptions++;
    errors.push(String(err && err.message ? err.message : err));
  }
}
process.stdout.write(JSON.stringify({
  diagrams: projects.length,
  exceptions,
  nanCount,
  unsupportedCount,
  entryCount,
  unsupported: unsupportedIds.slice(0, 12),
  entry: entryIds.slice(0, 12),
  errors: errors.slice(0, 4),
}));
"""


def _default_workers() -> int:
    return max(1, min(os.cpu_count() or 1, 8))


def _find_default_samples_dir() -> Path | None:
    for name in _DEFAULT_DIRS:
        candidate = _REPO_ROOT / name
        if candidate.is_dir():
            return candidate
    return None


def _find_node() -> str | None:
    override = os.environ.get("NODE", "").strip()
    if override:
        return override
    return shutil.which("node")


def _scoped_diagram_projects(dossier_dict: dict) -> list[dict]:
    """Return one scoped project per simulatable diagram, skipping embedded UDFs."""
    diagrams = dossier_dict.get("diagrams")
    if not isinstance(diagrams, list):
        return []
    valid = [d for d in diagrams if isinstance(d, dict)]
    program = [d for d in valid if str(d.get("kind") or "").lower() != "udf"]
    selected = program if program else valid
    base = {k: v for k, v in dossier_dict.items() if k != "diagrams"}
    return [dict(base, diagrams=[diagram]) for diagram in selected]


def _simulate_diagrams(dossier_dict: dict) -> tuple[bool, str]:
    projects = _scoped_diagram_projects(dossier_dict)
    if not projects:
        return True, "sim diagrams=0 exc=0 nan=0 unsupported=0 entry=0"
    node = _find_node()
    if not node:
        return False, "sim FAIL: node executable not found (set NODE or add node to PATH)"
    try:
        payload = json.dumps({"projects": projects}, ensure_ascii=True)
    except (TypeError, ValueError) as exc:
        return False, f"sim FAIL: JSON encode error: {exc}"
    try:
        proc = subprocess.run(
            [node, "-e", _SIM_NODE_SCRIPT, str(_SIM_ADAPTER)],
            input=payload,
            text=True,
            capture_output=True,
            timeout=120,
            check=False,
        )
    except (OSError, subprocess.TimeoutExpired) as exc:
        return False, f"sim FAIL: node runner error: {type(exc).__name__}: {exc}"
    if proc.returncode != 0:
        detail = (proc.stderr or proc.stdout or "").strip().splitlines()
        message = detail[-1] if detail else f"exit {proc.returncode}"
        return False, f"sim FAIL: node exception: {message[:200]}"
    lines = [line for line in (proc.stdout or "").splitlines() if line.strip()]
    if not lines:
        return False, "sim FAIL: node runner returned no output"
    try:
        result = json.loads(lines[-1])
    except json.JSONDecodeError as exc:
        return False, f"sim FAIL: invalid runner output: {exc}"
    ok = int(result.get("exceptions", 0)) == 0 and int(result.get("nanCount", 0)) == 0
    status = "ok" if ok else "FAIL"
    info = (
        f"sim {status} diagrams={int(result.get('diagrams', 0))} "
        f"exc={int(result.get('exceptions', 0))} nan={int(result.get('nanCount', 0))} "
        f"unsupported={int(result.get('unsupportedCount', 0))} "
        f"entry={int(result.get('entryCount', 0))}"
    )
    if not ok and result.get("errors"):
        info += f" errors={'; '.join(str(e) for e in result['errors'][:2])}"
    return ok, info


def _run_one(sample_path: str, sim: bool = False) -> tuple[str, bool, str, float]:
    """Top-level spawn-safe worker for a single LOGO!Soft sample."""
    t0 = time.perf_counter()
    try:
        from open_zba.cli import inspect_bytes

        path = Path(sample_path)
        dossier = inspect_bytes(path.read_bytes(), path=str(path))
        counts = dossier.summary_counts()
        summary = f"diagrams={counts['diagrams']} blocks={counts['blocks']} diags={counts['diagnostics']}"
        ok = True
        if sim:
            sim_ok, sim_info = _simulate_diagrams(dossier.to_dict())
            summary = f"{summary} {sim_info}"
            ok = sim_ok
        dt = time.perf_counter() - t0
        return (sample_path, ok, summary, dt)
    except Exception as exc:  # noqa: BLE001 - report per-sample failures without aborting pool
        dt = time.perf_counter() - t0
        return (sample_path, False, f"{type(exc).__name__}: {exc}", dt)


def _discover_samples(root: Path) -> list[Path]:
    return sorted(
        p for p in root.rglob("*") if p.is_file() and p.suffix.lower() in _EXTENSIONS
    )


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Smoke-test local LOGO!Soft samples in parallel.")
    parser.add_argument(
        "samples_dir",
        nargs="?",
        help="Optional directory containing sample archives (defaults to Samples/).",
    )
    parser.add_argument(
        "-j",
        "--workers",
        type=int,
        default=_default_workers(),
        help="Worker processes (default: min(cpu_count, 8); use 1 for sequential debugging).",
    )
    parser.add_argument(
        "--sim",
        action="store_true",
        help="Pipe each parsed diagram through the JS LOGO! adapter simulator (5 x 50 ms scans).",
    )
    args = parser.parse_args(argv)

    root = Path(args.samples_dir).resolve() if args.samples_dir else _find_default_samples_dir()
    if root is None or not root.is_dir():
        print("No local samples directory found; skipping.")
        return 0

    samples = _discover_samples(root)
    if not samples:
        print(f"No matching sample files ({', '.join(_EXTENSIONS)}) under {root}; skipping.")
        return 0

    workers = max(1, args.workers)
    sample_strs = [str(p) for p in samples]
    t0 = time.perf_counter()

    worker = partial(_run_one, sim=args.sim) if args.sim else _run_one
    if workers == 1 or len(sample_strs) == 1:
        results = [worker(p) for p in sample_strs]
    else:
        with ProcessPoolExecutor(max_workers=workers) as pool:
            results = list(pool.map(worker, sample_strs))

    results.sort(key=lambda item: item[0])
    failed = 0
    for path_str, ok, info, dt in results:
        rel = os.path.relpath(path_str, root)
        tag = "OK" if ok else "FAIL"
        if not ok:
            failed += 1
        print(f"[{tag}] {rel} ({dt:.2f}s) - {info}")

    total_dt = time.perf_counter() - t0
    print(f"Summary: {len(results) - failed}/{len(results)} passed, {failed} failed ({total_dt:.2f}s, workers={workers})")
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
