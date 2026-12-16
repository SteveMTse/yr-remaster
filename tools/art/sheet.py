"""Renders the HD prototype's comparison sheet: one HTML page, its images inlined.

See docs/design/hd-art.md ("The prototype and its comparison sheet").
"""

from __future__ import annotations

import base64
import html
from collections.abc import Sequence
from dataclasses import dataclass


@dataclass(frozen=True)
class Cell:
    """One image of the sheet: a PNG file's bytes, its size in pixels and its caption."""

    caption: str
    png: bytes
    width: int
    height: int


@dataclass(frozen=True)
class Row:
    """A row of cells under a title."""

    title: str
    cells: Sequence[Cell]


def _figure(cell: Cell, zoom: int) -> str:
    """One cell as a figure with its PNG inlined as a data URI."""
    data = base64.b64encode(cell.png).decode("ascii")
    alt = html.escape(cell.caption, quote=True)
    return (
        f'<figure><img src="data:image/png;base64,{data}" '
        f'width="{cell.width * zoom}" height="{cell.height * zoom}" alt="{alt}">'
        f"<figcaption>{html.escape(cell.caption)}</figcaption></figure>"
    )


def render_sheet(title: str, notes: Sequence[str], rows: Sequence[Row], *, zoom: int = 1) -> str:
    """The HTML page."""
    if zoom < 1:
        raise ValueError(f"zoom {zoom} is below 1")
    out = [
        "<!DOCTYPE html>",
        '<html lang="en">',
        "<head>",
        '<meta charset="utf-8">',
        f"<title>{html.escape(title)}</title>",
        "<style>",
        "body{font-family:-apple-system,sans-serif;background:#1e1e1e;color:#ddd;margin:16px}",
        ".row{display:flex;flex-wrap:wrap;gap:12px;align-items:flex-start;margin-bottom:24px}",
        "figure{margin:0}",
        "figcaption{font-size:12px;margin-top:4px}",
        "img{image-rendering:pixelated;display:block}",
        "</style>",
        "</head>",
        "<body>",
        f"<h1>{html.escape(title)}</h1>",
    ]
    if notes:
        out.append("<ul>")
        out.extend(f"<li>{html.escape(n)}</li>" for n in notes)
        out.append("</ul>")
    for row in rows:
        out.append(f"<h2>{html.escape(row.title)}</h2>")
        out.append('<div class="row">')
        out.extend(_figure(c, zoom) for c in row.cells)
        out.append("</div>")
    out.extend(["</body>", "</html>"])
    return "\n".join(out) + "\n"
