"""Tests that run tools/fidelity/fidelity.py as a command: every loader on files written for the test, and a
stand-in for dotnet that prints what the engine's utility would."""

from __future__ import annotations

import json
import os
import pathlib
import subprocess
import sys
from collections.abc import Mapping

import pytest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))

from test_csf import _table
from test_rules_from_ini import _art_file, _art_list_file

COMMAND = pathlib.Path(__file__).resolve().parents[2] / "tools" / "fidelity" / "fidelity.py"

RULES = """\
[InfantryTypes]
1=TSOLDIER

[TSOLDIER]
Strength=100

[TGUN]
ROF=20
Warhead=TAP

[TAP]
InfDeath=1
"""

MAPPING = """\
actor_lists = ["InfantryTypes"]
damage_warheads = ["SpreadDamage"]

[[actor]]
ini = "Strength"
trait = "Health"
field = "HP"
conversion = "integer"

[[weapon]]
ini = "ROF"
field = "ReloadDelay"
conversion = "frames"

[[weapon]]
ini = "Range"
field = "Range"
conversion = "cells"
"""

EXPLAINED = """\
[[explained]]
verdict = "left-out"
reason = "an inherited range"
subject = "tgun"
path = "Range"

[[explained]]
verdict = "unmapped"
reason = "a death by hand"
key = "InfDeath"

[[explained]]
verdict = "unconverted"
reason = "the art list's buildings aren't among these rules"
subjects = ["tplant", "tyard"]

[[explained]]
verdict = "unconverted"
reason = "a warhead without a share for any armour"
subject = "TAP"
"""

# The utility's answers by its last argument: without the values of the import, whose files the command names,
# with them, and as the game loads them. With the import merged in, the gun has a range that the import gave
# to the weapon it inherits.
WITHOUT_VALUES = {
    "actors": {"tsoldier": {"nodes": {"Health": {"nodes": {"HP": {"value": "5"}}}}}},
    "weapons": {"tgun": {"nodes": {"Warhead@1Dam": {"value": "SpreadDamage"}}}},
}
WITH_IMPORTED = {
    "actors": {"tsoldier": {"nodes": {"Health": {"nodes": {"HP": {"value": "100"}}}}}},
    "weapons": {"tgun": {"nodes": {"Range": {"value": "6c0"}, "Warhead@1Dam": {"value": "SpreadDamage"}}}},
}
EFFECTIVE = {
    "actors": {"tsoldier": {"Health": {"HP": "100"}}},
    "weapons": {
        "tgun": {
            "fields": {"ReloadDelay": "20", "Range": "6c0"},
            "warheads": {"Warhead@1Dam": {"$type": "SpreadDamage", "$fields": {}}},
        }
    },
}
ANSWERS = {
    "yr|weapons/imported/sounds.yaml": WITHOUT_VALUES,
    "--with-imported": WITH_IMPORTED,
    "--effective-rules-json": EFFECTIVE,
}


def run(
    folder: pathlib.Path,
    *,
    rules: str = RULES,
    csf: bytes | None = None,
    answers: Mapping[str, object] | None = None,
    dotnet_from_environment: bool = False,
) -> subprocess.CompletedProcess[str]:
    """Run `fidelity.py rules` on this file's rules; the stand-in fails for an argument without an answer."""
    (folder / "rulesmd.ini").write_text(rules, encoding="cp1252")
    (folder / "ra2md.csf").write_bytes(_table([]) if csf is None else csf)
    (folder / "mapping.toml").write_text(MAPPING, encoding="utf-8")
    (folder / "explained.toml").write_text(EXPLAINED, encoding="utf-8")
    for argument, answer in (ANSWERS if answers is None else answers).items():
        (folder / f"{argument.replace('/', ':')}.json").write_text(json.dumps(answer), encoding="utf-8")
    dotnet = folder / "dotnet"
    script = 'for last; do :; done\ncat "$(dirname "$0")/$(echo "$last" | tr / :).json"\n'
    dotnet.write_text(f"#!/bin/sh\n{script}", encoding="utf-8")
    dotnet.chmod(0o755)
    options = {
        "--rules": folder / "rulesmd.ini",
        "--art": _art_file(folder),
        "--csf": folder / "ra2md.csf",
        "--mapping": folder / "mapping.toml",
        "--art-list": _art_list_file(folder),
        "--explained": folder / "explained.toml",
        "--private-dir": folder / "private",
    }
    environment = dict(os.environ)
    if dotnet_from_environment:
        environment["DOTNET"] = str(dotnet)
    else:
        options["--dotnet"] = dotnet
    paths = [text for option, path in options.items() for text in (option, str(path))]
    return subprocess.run(
        [sys.executable, str(COMMAND), "rules", *paths],
        capture_output=True,
        text=True,
        check=False,
        env=environment,
    )


@pytest.mark.parametrize("from_environment", [False, True])
def test_the_command_compares_what_the_engine_prints(tmp_path: pathlib.Path, from_environment: bool) -> None:
    completed = run(tmp_path, dotnet_from_environment=from_environment)
    listing = tmp_path / "private" / "rules.md"
    assert (completed.returncode, completed.stderr) == (0, "")
    # The soldier's hit points, the gun's delay, and that neither the game's rules nor ours let anybody build
    # the soldier.
    assert completed.stdout == f"match: 3\nexplained: 5\nwrote {listing}\n"
    assert "[TGUN] Range: left out" in listing.read_text(encoding="utf-8")


def test_a_malformed_string_table_is_an_input_error(tmp_path: pathlib.Path) -> None:
    completed = run(tmp_path, csf=b"not a table")
    assert completed.returncode == 2
    assert completed.stderr.startswith("fidelity: ")


def test_rules_with_two_sections_of_one_name_are_an_input_error(tmp_path: pathlib.Path) -> None:
    completed = run(tmp_path, rules=RULES.replace("[TSOLDIER]", "[TSoldier]\nCost=5\n\n[tsoldier]"))
    assert completed.returncode == 2
    assert completed.stderr.startswith("fidelity: ")
    assert "only by letter case" in completed.stderr


@pytest.mark.parametrize("argument", ANSWERS)
def test_each_failure_of_the_engine_is_an_error(tmp_path: pathlib.Path, argument: str) -> None:
    answers = {name: answer for name, answer in ANSWERS.items() if name != argument}
    completed = run(tmp_path, answers=answers)
    assert completed.returncode == 2
    assert completed.stderr.startswith("fidelity: ")
