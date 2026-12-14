"""The importer overrides rules and weapons, and the engine refuses to merge an override into a
node that repeats a key (it unions the copies only while nothing overrides them). So the rule
files it may override must never repeat a key among siblings."""

from __future__ import annotations

import pathlib

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[2]
RULE_FILES = sorted(
    path
    for mod in ("ra2", "yr")
    for folder in ("rules", "weapons")
    for path in (ROOT / "mods" / mod / folder).glob("*.yaml")
)


def repeated_keys(text: str) -> list[tuple[int, str]]:
    """(line, key) for each key that repeats an earlier sibling's key in tab-indented MiniYaml."""
    found: list[tuple[int, str]] = []
    siblings: list[set[str]] = []  # one set per depth, for the current parent at that depth
    for number, line in enumerate(text.splitlines(), 1):
        content = line.lstrip("\t")
        if not content.strip() or content.startswith("#"):
            continue
        depth = len(line) - len(content)
        del siblings[depth + 1 :]
        while len(siblings) <= depth:
            siblings.append(set())
        key = content.split(":", 1)[0].strip()
        if key in siblings[depth]:
            found.append((number, key))
        siblings[depth].add(key)
    return found


def test_repeated_keys_are_found_per_parent() -> None:
    text = "a:\n\tX:\n\t\tK: 1\n\tY:\n\t\tK: 2\n\tX:\n# X:\n\n\tZ:\nb:\n\tX:\n"
    assert repeated_keys(text) == [(6, "X")]


@pytest.mark.parametrize("path", RULE_FILES, ids=lambda path: str(path.relative_to(ROOT)))
def test_rule_files_repeat_no_key(path: pathlib.Path) -> None:
    assert repeated_keys(path.read_text(encoding="utf-8")) == []
