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
    """One image of the sheet: its caption, a PNG file's bytes and its size on the page. With `frames`
    above 1 the PNG is a strip of that many frames of this size, one below the other, which the page
    plays in a loop, each for `frame_ms` milliseconds."""

    caption: str
    png: bytes
    width: int
    height: int
    frames: int = 1
    frame_ms: int = 100


@dataclass(frozen=True)
class Row:
    """A row of cells under a title."""

    title: str
    cells: Sequence[Cell]


def _figure(cell: Cell) -> str:
    """One cell as a figure with its PNG inlined as a data URI."""
    source = f"data:image/png;base64,{base64.b64encode(cell.png).decode('ascii')}"
    alt = html.escape(cell.caption, quote=True)
    if cell.frames == 1:
        picture = f'<img src="{source}" width="{cell.width}" height="{cell.height}" alt="{alt}">'
    else:
        length = cell.height * cell.frames
        picture = (
            f'<div class="strip" role="img" aria-label="{alt}" '
            f'style="width:{cell.width}px;height:{cell.height}px;'
            f"background:url({source}) 0 0/{cell.width}px {length}px;--length:-{length}px;"
            f'animation:play {cell.frame_ms * cell.frames}ms steps({cell.frames}) infinite"></div>'
        )
    return f"<figure>{picture}<figcaption>{html.escape(cell.caption)}</figcaption></figure>"


def render_sheet(title: str, notes: Sequence[str], rows: Sequence[Row]) -> str:
    """The HTML page."""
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
        "img,.strip{image-rendering:pixelated;display:block}",
        "@keyframes play{to{background-position:0 var(--length)}}",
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
        out.extend(_figure(c) for c in row.cells)
        out.append("</div>")
    out.extend(["</body>", "</html>"])
    return "\n".join(out) + "\n"
