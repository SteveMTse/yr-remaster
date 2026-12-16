"""Tests of the comparison sheet's HTML, with synthetic images."""

from __future__ import annotations

import base64
import html.parser
import pathlib
import sys

import pytest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / "tools" / "art"))

from sheet import Cell, Row, render_sheet

PNG = b"\x89PNG\r\n\x1a\nnot really"


class Collector(html.parser.HTMLParser):
    """Collects the start tags with their attributes, and the text of the page."""

    def __init__(self) -> None:
        super().__init__()
        self.tags: list[tuple[str, dict[str, str | None]]] = []
        self.text: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        self.tags.append((tag, dict(attrs)))

    def handle_data(self, data: str) -> None:
        if data.strip():
            self.text.append(data.strip())


def parse(page: str) -> Collector:
    collector = Collector()
    collector.feed(page)
    collector.close()
    return collector


def images(page: str) -> list[dict[str, str | None]]:
    return [attrs for tag, attrs in parse(page).tags if tag == "img"]


def test_page_frame() -> None:
    """A complete page with its title, ending in a newline."""
    page = render_sheet("HD prototype", [], [])
    assert page.startswith("<!DOCTYPE html>")
    assert page.endswith("\n")
    assert '<html lang="en">' in page
    assert '<meta charset="utf-8">' in page
    assert "<title>HD prototype</title>" in page


def test_images_are_inlined_at_zoom() -> None:
    """Each cell is an inline PNG drawn at its size times the zoom, captioned."""
    rows = [Row("Infantry", [Cell("classic", PNG, 30, 20), Cell("x4", PNG, 120, 80)])]
    found = images(render_sheet("t", [], rows, zoom=3))
    assert [(i["width"], i["height"], i["alt"]) for i in found] == [
        ("90", "60", "classic"),
        ("360", "240", "x4"),
    ]
    src = found[0]["src"]
    assert src is not None
    assert src.startswith("data:image/png;base64,")
    assert base64.b64decode(src.removeprefix("data:image/png;base64,")) == PNG


def test_rows_and_notes_in_order() -> None:
    """Notes come first as a list, then each row's title and its captions in order."""
    rows = [Row("first", [Cell("a", PNG, 1, 1)]), Row("second", [Cell("b", PNG, 1, 1)])]
    text = parse(render_sheet("t", ["note one", "note two"], rows)).text
    assert text[text.index("note one") :] == ["note one", "note two", "first", "a", "second", "b"]


def test_no_notes_no_list() -> None:
    """Without notes the page has no list."""
    tags = [tag for tag, _ in parse(render_sheet("t", [], [Row("r", [])])).tags]
    assert "ul" not in tags


def test_text_is_escaped() -> None:
    """Every text from the caller is escaped, in captions and attributes alike."""
    rows = [Row("<b>row</b>", [Cell('say "hi" & <go>', PNG, 1, 1)])]
    page = render_sheet("<script>", ["a < b"], rows)
    assert "<script>" not in page
    assert "<b>" not in page
    assert images(page)[0]["alt"] == 'say "hi" & <go>'
    assert 'say "hi" & <go>' in parse(page).text


def test_pixelated_style() -> None:
    """Images are drawn pixelated, so zoomed pixel art stays sharp."""
    assert "image-rendering:pixelated" in render_sheet("t", [], [])


def test_refuses_zoom_below_one() -> None:
    """A zoom of 0 is refused."""
    with pytest.raises(ValueError, match="zoom 0"):
        render_sheet("t", [], [], zoom=0)
