"""Tests of the comparison sheet's HTML, with synthetic images."""

from __future__ import annotations

import base64
import html.parser
import pathlib
import sys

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


def test_images_are_inlined() -> None:
    """Each cell is an inline PNG drawn at its size, captioned."""
    rows = [Row("Infantry", [Cell("classic", PNG, 30, 20), Cell("x4", PNG, 120, 80)])]
    found = images(render_sheet("t", [], rows))
    assert [(i["width"], i["height"], i["alt"]) for i in found] == [
        ("30", "20", "classic"),
        ("120", "80", "x4"),
    ]
    src = found[0]["src"]
    assert src is not None
    assert src.startswith("data:image/png;base64,")
    assert base64.b64decode(src.removeprefix("data:image/png;base64,")) == PNG


def test_a_strip_plays_in_a_loop() -> None:
    """A cell of several frames is shown one frame at a time, each for its time, and named for readers."""
    page = render_sheet("t", [], [Row("r", [Cell("walk", PNG, 60, 40, frames=6, frame_ms=50)])])
    assert images(page) == []
    (strip,) = [attrs for _, attrs in parse(page).tags if attrs.get("class") == "strip"]
    assert (strip["role"], strip["aria-label"]) == ("img", "walk")
    data = base64.b64encode(PNG).decode("ascii")
    assert strip["style"] == (
        f"width:60px;height:40px;background:url(data:image/png;base64,{data}) 0 0/60px 240px;"
        "--length:-240px;animation:play 300ms steps(6) infinite"
    )
    assert "@keyframes play{to{background-position:0 var(--length)}}" in page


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
    """Images are drawn pixelated, so pixel art shown larger stays sharp."""
    assert "image-rendering:pixelated" in render_sheet("t", [], [])
