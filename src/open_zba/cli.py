"""Command-line interface for ``open-zba``."""

from __future__ import annotations

import argparse
import json
import sys
import zipfile
from pathlib import Path

from open_zba import __version__
from open_zba.detector import detect_file


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="open-zba",
        description="Clean-room offline inspector for Siemens LOGO!Soft Comfort archives.",
    )
    parser.add_argument(
        "--version",
        action="version",
        version=f"open-zba {__version__}",
    )
    sub = parser.add_subparsers(dest="command")

    inspect_parser = sub.add_parser(
        "inspect",
        help="Detect archive format, version tuple, diagnostics, and redacted metadata.",
    )
    inspect_parser.add_argument("path", type=Path, help="Path to LOGO!Soft Comfort file.")
    inspect_parser.add_argument(
        "--json",
        action="store_true",
        dest="as_json",
        help="Emit machine-readable JSON output.",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    """Run the ``open-zba`` CLI and return a POSIX exit code."""
    parser = _build_parser()
    args = parser.parse_args(argv)

    if args.command != "inspect":
        parser.print_help()
        return 0

    if not args.path.is_file():
        print(f"error: file not found: {args.path}", file=sys.stderr)
        return 1

    try:
        result = detect_file(args.path)
    except (OSError, ValueError, zipfile.BadZipFile) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1

    if args.as_json:
        print(json.dumps(result.to_dict(), indent=2))
    else:
        ver = f"{result.version[0]}.{result.version[1]}" if result.version else "unknown"
        print(f"path: {result.path}")
        print(f"format: {result.format_id}")
        print(f"version: {ver}")
        print(f"metadata_only: {result.metadata_only}")
        if result.diagnostics:
            for diag in result.diagnostics:
                print(f"[{diag.severity}] {diag.code}: {diag.message}")
        if result.metadata:
            print(f"metadata: {json.dumps(result.metadata, sort_keys=True)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
