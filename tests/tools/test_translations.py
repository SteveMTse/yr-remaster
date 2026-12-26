"""Checks the interface's translations (docs/design/chinese-interface.md, D-423): each translation file that
the mod names gives only messages and attributes of the English file it translates, with the same variables,
once each."""

from __future__ import annotations

import pathlib
import re

import pytest

REPO_ROOT = pathlib.Path(__file__).resolve().parents[2]
TRANSLATIONS = REPO_ROOT / "mods" / "yr" / "fluent" / "zh"

# Each translation and the English file it translates. Upstream's common files come with the engine, which a
# bare checkout lacks: their checks are skipped there.
SOURCES = {
    "common.ftl": "engine/mods/common/fluent/common.ftl",
    "common-chrome.ftl": "engine/mods/common/fluent/chrome.ftl",
    "ra2-chrome.ftl": "mods/ra2/fluent/chrome.ftl",
    "chrome.ftl": "mods/yr/fluent/chrome.ftl",
    "mod.ftl": "mods/yr/fluent/mod.ftl",
    "rules.ftl": "mods/yr/fluent/rules.ftl",
}

MESSAGE = re.compile(r"^(-?[a-zA-Z][a-zA-Z0-9_-]*) *=")
ATTRIBUTE = re.compile(r"^\s+\.([a-zA-Z][a-zA-Z0-9_-]*) *=")
VARIABLE = re.compile(r"\{\s*\$([a-zA-Z][a-zA-Z0-9_-]*)")

Parts = dict[tuple[str, str], set[str]]


def _parts(path: pathlib.Path) -> tuple[Parts, list[str]]:
    """The value and each attribute of every message, by message and attribute ('' for the value), with the
    variables each uses, and the messages given more than once."""
    parts: Parts = {}
    seen: set[str] = set()
    twice: list[str] = []
    key: tuple[str, str] | None = None
    for line in path.read_text(encoding="utf-8").splitlines():
        if not line.strip() or line.startswith("#"):
            continue
        if message := MESSAGE.match(line):
            name = message.group(1)
            if name in seen:
                twice.append(name)
            seen.add(name)
            key = (name, "")
            # A message's value is a part only where it has text: on this line or the lines that continue it.
            if not line.split("=", 1)[1].strip():
                continue
        elif (attribute := ATTRIBUTE.match(line)) and key is not None:
            key = (key[0], attribute.group(1))
        if key is not None:
            parts.setdefault(key, set()).update(VARIABLE.findall(line))
    return parts, twice


def _mod_yaml_files() -> list[str]:
    """The files that mod.yaml names for Chinese, by their file names."""
    text = (REPO_ROOT / "mods" / "yr" / "mod.yaml").read_text(encoding="utf-8")
    block = re.search(r"^FluentLanguages:\n((?:\t.*\n)+)", text, re.MULTILINE)
    assert block, "mod.yaml names no FluentLanguages"
    files = re.search(r"^\t\tFiles: (.+)$", block.group(1), re.MULTILINE)
    assert files, "mod.yaml's Chinese names no files"
    return [name.strip().removeprefix("yr|fluent/zh/") for name in files.group(1).split(",")]


def test_the_mod_names_every_translation_once() -> None:
    """The mod loads each translation file, once, and each file is one this test checks."""
    names = _mod_yaml_files()
    assert sorted(names) == sorted(SOURCES)


@pytest.mark.parametrize("name", sorted(SOURCES))
def test_a_translation_gives_only_what_its_english_file_has(name: str) -> None:
    """Every message and attribute of a translation is one of its English file's, with the same variables, so
    that it takes the place of an English one and never asks for a value the game doesn't give."""
    source = REPO_ROOT / SOURCES[name]
    if not source.exists():
        pytest.skip(f"{SOURCES[name]} comes with the engine, which this checkout lacks")
    english, _ = _parts(source)
    translated, _ = _parts(TRANSLATIONS / name)
    unknown = sorted(set(translated) - set(english))
    assert not unknown, f"not in the English file: {unknown[:10]}"
    differ = sorted(key for key in translated if translated[key] != english[key])
    assert not differ, f"other variables than the English: {differ[:10]}"


@pytest.mark.parametrize("name", sorted(SOURCES))
def test_a_translation_gives_each_message_once(name: str) -> None:
    """A message given twice would leave one of the two unread."""
    _, twice = _parts(TRANSLATIONS / name)
    assert not twice


@pytest.mark.parametrize("name", sorted(SOURCES))
def test_a_translated_message_keeps_every_attribute(name: str) -> None:
    """A translated message replaces the English one whole: an attribute it left out would be missing."""
    source = REPO_ROOT / SOURCES[name]
    if not source.exists():
        pytest.skip(f"{SOURCES[name]} comes with the engine, which this checkout lacks")
    english, _ = _parts(source)
    translated, _ = _parts(TRANSLATIONS / name)
    messages = {message for message, _ in translated}
    missing = sorted(key for key in english if key[0] in messages and key not in translated)
    assert not missing, f"attributes left out: {missing[:10]}"
