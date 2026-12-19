"""Tests for tools/fidelity/effective.py: the rules as the engine loads them, read from its JSON."""

from __future__ import annotations

import json
import pathlib
import re
import subprocess
import sys

import pytest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / "tools" / "import"))
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / "tools" / "fidelity"))

from effective import (
    EffectiveRulesError,
    EffectiveWeapon,
    LoadedObject,
    Members,
    effective_from_json,
    load_effective,
)

SAMPLE = {
    "actors": {
        "TSOLDIER": {
            "Health": {"HP": "100"},
            "Thing": {
                "Versus": {"heavy": "50"},
                "Type": {"$type": "Rectangle", "$fields": {"TopLeft": "0,0"}},
                "Classes": ["a", "b"],
            },
        }
    },
    "weapons": {
        "TGUN": {
            "fields": {"ReloadDelay": "20"},
            "warheads": {"Warhead@1Dam": {"$type": "SpreadDamage", "$fields": {"Damage": "5"}}},
        }
    },
}


class FakeRun:
    """Stands in for subprocess.run: records the call and returns a set result."""

    def __init__(self, returncode: int, stdout: str, stderr: str = "") -> None:
        self.result = subprocess.CompletedProcess[str]([], returncode, stdout, stderr)
        self.calls: list[list[str]] = []

    def __call__(self, command: list[str], **_kwargs: object) -> subprocess.CompletedProcess[str]:
        self.calls.append(command)
        return self.result


def test_reads_actor_fields() -> None:
    rules = effective_from_json(json.dumps(SAMPLE))
    assert rules.actors["tsoldier"]["Health"]["HP"] == "100"


def test_reads_dictionaries() -> None:
    rules = effective_from_json(json.dumps(SAMPLE))
    assert rules.actors["tsoldier"]["Thing"]["Versus"] == {"heavy": "50"}


def test_reads_sets_as_their_members() -> None:
    rules = effective_from_json(json.dumps(SAMPLE))
    assert rules.actors["tsoldier"]["Thing"]["Classes"] == Members(frozenset({"b", "a"}))


def test_rejects_a_set_with_a_member_that_is_not_text() -> None:
    with pytest.raises(EffectiveRulesError, match="Classes"):
        effective_from_json(
            json.dumps({"actors": {"tsoldier": {"Thing": {"Classes": ["a", 1]}}}, "weapons": {}})
        )


def test_reads_loaded_objects() -> None:
    rules = effective_from_json(json.dumps(SAMPLE))
    assert rules.actors["tsoldier"]["Thing"]["Type"] == LoadedObject("Rectangle", {"TopLeft": "0,0"})


def test_reads_weapons() -> None:
    rules = effective_from_json(json.dumps(SAMPLE))
    assert rules.weapons["tgun"] == EffectiveWeapon(
        {"ReloadDelay": "20"},
        {"Warhead@1Dam": LoadedObject("SpreadDamage", {"Damage": "5"})},
    )


def test_rejects_text_that_is_not_json() -> None:
    with pytest.raises(EffectiveRulesError, match="not JSON"):
        effective_from_json("{")


def test_rejects_a_missing_section() -> None:
    with pytest.raises(EffectiveRulesError, match=r"^weapons: expected an object$"):
        effective_from_json('{"actors": {}}')


@pytest.mark.parametrize(
    "rules, where",
    [
        pytest.param([], "the rules", id="the-rules"),
        pytest.param({"actors": [], "weapons": {}}, "actors", id="actors"),
        pytest.param({"actors": {}, "weapons": []}, "weapons", id="weapons"),
        pytest.param({"actors": {"tcat": "x"}, "weapons": {}}, "actors/tcat", id="an-actor"),
        pytest.param({"actors": {"tcat": {"Paw": "x"}}, "weapons": {}}, "actors/tcat/Paw", id="a-trait"),
        pytest.param(
            {"actors": {"tcat": {"Paw": {"Pad": {"$type": "Round", "$fields": "x"}}}}, "weapons": {}},
            "actors/tcat/Paw/Pad",
            id="a-loaded-objects-fields",
        ),
        pytest.param({"actors": {}, "weapons": {"tgun": "x"}}, "weapons/tgun", id="a-weapon"),
        pytest.param(
            {"actors": {}, "weapons": {"tgun": {"warheads": {}}}},
            "weapons/tgun/fields",
            id="a-weapon-without-fields",
        ),
        pytest.param(
            {"actors": {}, "weapons": {"tgun": {"fields": {}}}},
            "weapons/tgun/warheads",
            id="a-weapon-without-warheads",
        ),
    ],
)
def test_rejects_anything_else_where_an_object_belongs(rules: object, where: str) -> None:
    with pytest.raises(EffectiveRulesError, match=f"^{re.escape(where)}: expected an object$"):
        effective_from_json(json.dumps(rules))


@pytest.mark.parametrize(
    "value",
    [
        pytest.param(5, id="a-number"),
        pytest.param({"heavy": 5}, id="a-dictionary-with-a-number"),
        pytest.param({"$type": 5}, id="an-object-whose-type-is-a-number"),
    ],
)
def test_rejects_an_unexpected_value(value: object) -> None:
    with pytest.raises(EffectiveRulesError, match=r"^actors/tsoldier/Health/HP: unexpected value$"):
        effective_from_json(json.dumps({"actors": {"tsoldier": {"Health": {"HP": value}}}, "weapons": {}}))


def test_rejects_a_warhead_without_type() -> None:
    with pytest.raises(
        EffectiveRulesError,
        match="weapons/tgun/Warhead@1Dam: expected a warhead",
    ):
        effective_from_json(
            json.dumps(
                {
                    "actors": {},
                    "weapons": {
                        "tgun": {
                            "fields": {},
                            "warheads": {"Warhead@1Dam": {"Damage": "5"}},
                        }
                    },
                }
            )
        )


def test_load_runs_the_utility_command() -> None:
    run = FakeRun(0, json.dumps(SAMPLE))
    rules = load_effective(pathlib.Path("/repo"), mod="yr", dotnet="dotnet", run=run)
    assert rules.actors["tsoldier"]["Health"]["HP"] == "100"
    assert run.calls[0][-2:] == ["yr", "--effective-rules-json"]


def test_load_reports_the_last_error_line() -> None:
    run = FakeRun(3, "", "first\nboom\n")
    with pytest.raises(EffectiveRulesError, match=r"exit 3\): boom$"):
        load_effective(pathlib.Path("/repo"), mod="yr", dotnet="dotnet", run=run)


def test_load_reports_a_missing_dotnet() -> None:
    def missing(_command: list[str], **_kwargs: object) -> subprocess.CompletedProcess[str]:
        raise FileNotFoundError("no dotnet")

    with pytest.raises(EffectiveRulesError, match="dotnet not found"):
        load_effective(pathlib.Path("/repo"), mod="yr", dotnet="dotnet", run=missing)
