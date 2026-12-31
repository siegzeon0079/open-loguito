"""Self-contained ISA-101.01 HTML dossier generator facade."""

from __future__ import annotations

from open_zba.render_html_csv import build_hardware_csv
from open_zba.render_html_document import render_html_dossier
from open_zba.render_html_utils import _esc

__all__ = ["_esc", "build_hardware_csv", "render_html_dossier"]
