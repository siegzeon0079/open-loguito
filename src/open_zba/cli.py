"""Command-line interface for ``open-zba``."""

from __future__ import annotations

import argparse
import io
import json
import sys
import zipfile
from pathlib import Path

from open_zba import __version__
from open_zba import limits as _limits
from open_zba.detector import detect_bytes
from open_zba.diagnostics import Diagnostic
from open_zba.fbd_to_st import export_project_st
from open_zba.limits import (
    MAX_DECOMPRESSED_BYTES,
    MAX_ZIP_DEPTH,
    MAX_ZIP_TOTAL_BYTES,
    LimitExceededError,
    check_zip_limits,
    read_zip_member_bounded,
)
from open_zba.model import ProjectDossier, VersionInfo
from open_zba.parser_lma import parse_lma_bytes
from open_zba.parser_lsc import parse_lsc_bytes
from open_zba.parser_network import parse_network_bytes
from open_zba.render_html import render_html_dossier
from open_zba.render_svg import render_dossier_svgs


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
        help="Parse archive format, version, counts, redacted settings, and diagnostics.",
    )
    inspect_parser.add_argument("path", type=Path, help="Path to LOGO!Soft Comfort file.")
    inspect_parser.add_argument(
        "--json",
        action="store_true",
        dest="as_json",
        help="Emit machine-readable JSON output.",
    )

    report_parser = sub.add_parser(
        "report",
        help="Generate a self-contained ISA-101.01 HTML dossier (and optional SVG files).",
    )
    report_parser.add_argument("path", type=Path, help="Path to LOGO!Soft Comfort file.")
    report_parser.add_argument(
        "-o",
        "--output",
        type=Path,
        required=True,
        help="Output HTML dossier path.",
    )
    report_parser.add_argument(
        "--svg-dir",
        type=Path,
        default=None,
        help="Optional directory to write standalone SVG diagrams.",
    )
    report_parser.add_argument(
        "--st-out",
        type=Path,
        default=None,
        help="Optional path to write IEC 61131-3 Structured Text (.st) export.",
    )
    report_parser.add_argument(
        "--il-out",
        type=Path,
        default=None,
        help="Optional path to write IEC 61131-3 Instruction List (.il) export.",
    )
    return parser


_LOGO_EXTS = (".lsc", ".lld", ".lma", ".lnp", ".mnp")


def _zip_total_cap() -> int:
    return min(MAX_ZIP_TOTAL_BYTES, _limits.MAX_ZIP_TOTAL_BYTES)


def inspect_bytes(
    data: bytes,
    *,
    path: str = "",
    _depth: int = 0,
    _zip_budget: list[int] | None = None,
) -> ProjectDossier:
    """Detect and parse LOGO!Soft Comfort bytes into a ``ProjectDossier``.

    Handles cleartext ``.lsc``/``.lld``, encrypted ``0x77 0x71`` (``OA004``),
    ``.lma`` UDF XML, ``.lnp``/``.mnp`` network ZIPs, and mixed ``wrapper_zip``
    bundles (skipping non-LOGO! companion files within ``MAX_ZIP_DEPTH`` and a
    shared cumulative decompressed-byte budget).
    """
    det = detect_bytes(data, path=path)
    if det.format_id in ("lsc", "lld"):
        return parse_lsc_bytes(data, path=path)
    if det.format_id == "lma":
        return parse_lma_bytes(data, path=path)
    if det.format_id in ("lnp", "mnp"):
        return parse_network_bytes(data, path=path)
    if det.format_id == "wrapper_zip":
        if _depth >= MAX_ZIP_DEPTH:
            return ProjectDossier(
                path=path,
                format_id="wrapper_zip",
                metadata_only=True,
                diagnostics=[
                    Diagnostic(
                        code="LIMIT",
                        severity="warning",
                        message=f"Nested ZIP depth limit ({MAX_ZIP_DEPTH}) reached.",
                        location=path,
                    )
                ],
            )
        if _zip_budget is None:
            _zip_budget = [_zip_total_cap()]
        cap = _zip_total_cap()
        merged = ProjectDossier(path=path, format_id="wrapper_zip", settings={})
        with zipfile.ZipFile(io.BytesIO(data), "r") as zf:
            check_zip_limits(zf, max_total_bytes=cap)
            for info in zf.infolist():
                if info.is_dir():
                    continue
                low = info.filename.lower()
                if not low.endswith((*_LOGO_EXTS, ".zip")):
                    continue
                remaining = _zip_budget[0]
                if remaining <= 0:
                    raise LimitExceededError(
                        f"ZIP archive exceeds maximum cumulative decompressed size ({cap} bytes)"
                    )
                member_limit = min(MAX_DECOMPRESSED_BYTES, remaining)
                try:
                    member_bytes = read_zip_member_bounded(zf, info, max_bytes=member_limit)
                except LimitExceededError:
                    if remaining < MAX_DECOMPRESSED_BYTES:
                        raise LimitExceededError(
                            f"ZIP archive exceeds maximum cumulative decompressed size ({cap} bytes)"
                        ) from None
                    raise
                _zip_budget[0] -= len(member_bytes)
                if low.endswith(".zip"):
                    sub = inspect_bytes(
                        member_bytes,
                        path=f"{path}!/{info.filename}",
                        _depth=_depth + 1,
                        _zip_budget=_zip_budget,
                    )
                else:
                    sub = inspect_bytes(
                        member_bytes,
                        path=info.filename,
                        _depth=_depth + 1,
                        _zip_budget=_zip_budget,
                    )
                merged.diagrams.extend(sub.diagrams)
                merged.udfs.extend(sub.udfs)
                merged.network_devices.extend(sub.network_devices)
                merged.network_connectors.extend(sub.network_connectors)
                merged.vm_mappings.extend(sub.vm_mappings)
                merged.diagnostics.extend(sub.diagnostics)
                if not merged.hardware and sub.hardware:
                    merged.hardware = sub.hardware
                if merged.version.major is None and sub.version.major is not None:
                    merged.version = sub.version
        return merged
    major, minor = det.version if det.version is not None else (None, None)
    return ProjectDossier(
        path=path,
        format_id=det.format_id,
        metadata_only=det.metadata_only,
        version=VersionInfo(
            major=major,
            minor=minor,
            zoom_percent=det.metadata.get("zoom_percent"),
            figure_count=det.metadata.get("figure_count"),
        ),
        diagnostics=det.diagnostics,
        settings=dict(det.metadata),
    )


def _inspect_path(path: Path) -> ProjectDossier:
    return inspect_bytes(path.read_bytes(), path=str(path))


def main(argv: list[str] | None = None) -> int:
    """Run the ``open-zba`` CLI and return a POSIX exit code."""
    parser = _build_parser()
    args = parser.parse_args(argv)

    if args.command not in ("inspect", "report"):
        parser.print_help()
        return 0

    if not args.path.is_file():
        print(f"error: file not found: {args.path}", file=sys.stderr)
        return 1

    try:
        dossier = _inspect_path(args.path)
    except (OSError, ValueError, TypeError, zipfile.BadZipFile) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1

    if args.command == "report":
        html_doc = render_html_dossier(dossier)
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(html_doc, encoding="utf-8")
        if args.svg_dir is not None:
            args.svg_dir.mkdir(parents=True, exist_ok=True)
            for fname, svg_xml in render_dossier_svgs(dossier):
                (args.svg_dir / fname).write_text(svg_xml, encoding="utf-8")
        if args.st_out is not None:
            args.st_out.parent.mkdir(parents=True, exist_ok=True)
            args.st_out.write_text(export_project_st(dossier), encoding="utf-8")
            print(f"wrote ST: {args.st_out}")
        if args.il_out is not None:
            from open_zba.render_il import export_project_il

            args.il_out.parent.mkdir(parents=True, exist_ok=True)
            args.il_out.write_text(export_project_il(dossier), encoding="utf-8")
            print(f"wrote IL: {args.il_out}")
        print(f"wrote report: {args.output}")
        return 0

    if args.as_json:
        print(json.dumps(dossier.to_dict(), indent=2))
    else:
        ver_major = dossier.version.major
        ver_minor = dossier.version.minor
        ver = f"{ver_major}.{ver_minor}" if ver_major is not None and ver_minor is not None else "unknown"
        counts = dossier.summary_counts()
        print(f"path: {dossier.path}")
        print(f"format: {dossier.format_id}")
        print(f"version: {ver}")
        if dossier.hardware:
            print(f"hardware: {dossier.hardware}")
        print(f"metadata_only: {dossier.metadata_only}")
        print(
            "counts: "
            f"blocks={counts['blocks']} connections={counts['connections']} "
            f"comments={counts['comments']} vm={counts['vm_mappings']} "
            f"udfs={counts['udfs']} devices={counts['network_devices']}"
        )
        for diag in dossier.diagnostics:
            print(f"[{diag.severity}] {diag.code}: {diag.message}")
        if dossier.settings:
            print(f"settings: {json.dumps(dossier.settings, sort_keys=True)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
