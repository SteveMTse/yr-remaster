"""Tests for tools/fidelity/combat_breaks.py, with the game and the harness replaced by fakes."""

from __future__ import annotations

import pathlib
import re
import sys
from collections.abc import Sequence

import pytest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / "tools" / "import"))
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / "tools" / "fidelity"))

import combat_breaks
from combat import Case, CombatError, Duel, Expected, Outcome, parse_cases
from combat_breaks import BREAKS, COPY, Break, BreakError, is_caught, play_copy, summary, write_copy
from text_files import TextFileError

STRONGER = Break(
    "the test tank and its heir hit harder",
    "ttank:\n\tFirepowerMultiplier:\n",
    actors=frozenset({"ttank", "their"}),
    fails_as=frozenset({Outcome.HITS}),
)
WALL = Break(
    "the test wall is of concrete",
    "twall:\n\tArmor:\n",
    actors=frozenset({"twall"}),
    fails_as=frozenset({Outcome.HITS, Outcome.TIMEOUT}),
    on_target=True,
)
FASTER = Break(
    "the test tank reloads faster",
    "ttank:\n\tReloadDelayMultiplier:\n",
    actors=frozenset({"ttank"}),
    fails_as=frozenset({Outcome.TIME}),
)


def _duel(attacker: str, target: str, outcome: Outcome) -> Duel:
    case = Case(name=f"{attacker}_vs_{target}", attacker=attacker, target=target, distance=3)
    return Duel(case, outcome, Expected(shots=2, ticks=10, reloads=1), None)


def _combat_map(maps: pathlib.Path, script: str = 'TestMap.Start("combat", { "duels" })\n') -> None:
    """A combat map under `maps`, as small as a break needs."""
    folder = maps / "combat"
    folder.mkdir(parents=True)
    (folder / "combat.lua").write_text(script, encoding="utf-8")
    (folder / "rules.yaml").write_text("World:\n", encoding="utf-8")


def test_the_copy_reports_under_its_own_name_and_has_the_break(tmp_path: pathlib.Path) -> None:
    _combat_map(tmp_path)
    (tmp_path / COPY).mkdir()
    (tmp_path / COPY / "left-by-a-killed-run.yaml").write_text("", encoding="utf-8")

    write_copy(tmp_path, STRONGER)

    copy = tmp_path / COPY
    assert (copy / "combat.lua").read_text(encoding="utf-8") == f'TestMap.Start("{COPY}", {{ "duels" }})\n'
    assert (copy / "rules.yaml").read_text(encoding="utf-8") == "World:\n\nttank:\n\tFirepowerMultiplier:\n"
    assert not (copy / "left-by-a-killed-run.yaml").exists()
    assert (tmp_path / "combat" / "rules.yaml").read_text(encoding="utf-8") == "World:\n"


def test_a_script_that_opens_its_report_another_way_is_refused(tmp_path: pathlib.Path) -> None:
    """The runner would ignore every line of the copy's script, and wait for its whole timeout."""
    _combat_map(tmp_path, script="TestMap.Start(MapName, Cases)\n")
    with pytest.raises(BreakError, match="doesn't open its report"):
        write_copy(tmp_path, STRONGER)


def test_the_committed_script_opens_its_report_as_expected(tmp_path: pathlib.Path) -> None:
    script = (combat_breaks.MAPS / "combat" / "combat.lua").read_text(encoding="utf-8")
    _combat_map(tmp_path, script=script)
    write_copy(tmp_path, STRONGER)


def test_the_log_judged_is_the_one_the_game_kept(tmp_path: pathlib.Path) -> None:
    old = tmp_path / f"{COPY}-20261216T100000-run1.lua.log"
    new = tmp_path / f"{COPY}-20261219T100000-run1.lua.log"
    old.write_text("", encoding="utf-8")
    played: list[str] = []

    def run(command: Sequence[str]) -> None:
        played.append(command[-1])
        new.write_text("", encoding="utf-8")

    assert play_copy(tmp_path, run) == new
    assert played == [COPY]


def test_a_game_that_kept_no_log_is_an_error(tmp_path: pathlib.Path) -> None:
    (tmp_path / f"{COPY}-20261216T100000-run1.lua.log").write_text("", encoding="utf-8")
    with pytest.raises(BreakError, match="left no log"):
        play_copy(tmp_path, lambda _command: None)


@pytest.mark.parametrize(
    ("broken", "tank", "other", "caught"),
    [
        pytest.param(STRONGER, Outcome.HITS, Outcome.PASS, True, id="a-touched-duel-takes-other-shots"),
        pytest.param(STRONGER, Outcome.TIMEOUT, Outcome.PASS, False, id="no-target-outlives-more-damage"),
        pytest.param(STRONGER, Outcome.TIME, Outcome.PASS, False, id="damage-changes-no-time-alone"),
        pytest.param(FASTER, Outcome.TIME, Outcome.PASS, True, id="a-touched-duel-takes-another-time"),
        pytest.param(FASTER, Outcome.HITS, Outcome.PASS, False, id="a-reload-changes-no-shots"),
        pytest.param(STRONGER, Outcome.PASS, Outcome.PASS, False, id="nothing-fails"),
        pytest.param(STRONGER, Outcome.HITS, Outcome.HITS, False, id="an-untouched-duel-fails-too"),
        pytest.param(STRONGER, Outcome.PASS, Outcome.HITS, False, id="only-an-untouched-duel-fails"),
        pytest.param(WALL, Outcome.PASS, Outcome.HITS, True, id="the-target-s-side"),
        pytest.param(WALL, Outcome.PASS, Outcome.TIMEOUT, True, id="a-target-that-outlives-the-game"),
    ],
)
def test_a_break_is_caught_by_the_duels_it_touches_alone_in_its_own_way(
    broken: Break, tank: Outcome, other: Outcome, caught: bool
) -> None:
    duels = [
        _duel("ttank", "tgun", Outcome.PASS),
        _duel("ttank", "tgun", tank),
        _duel("tgun", "twall", other),
        _duel("tgun", "ttank", Outcome.PASS),
    ]
    assert is_caught(broken, duels) is caught


def test_a_touched_duel_that_fails_another_way_spoils_the_catch() -> None:
    duels = [_duel("ttank", "tgun", Outcome.HITS), _duel("ttank", "twall", Outcome.TIME)]
    assert is_caught(STRONGER, duels) is False


def test_a_break_reaches_the_types_that_inherit_the_one_it_names() -> None:
    assert is_caught(STRONGER, [_duel("their", "tgun", Outcome.HITS), _duel("tgun", "their", Outcome.PASS)])


def test_the_summary_tells_the_touched_duels_from_the_others() -> None:
    duels = [
        _duel("ttank", "tgun", Outcome.PASS),
        _duel("ttank", "twall", Outcome.HITS),
        _duel("their", "twall", Outcome.HITS),
        _duel("tgun", "ttank", Outcome.PASS),
    ]
    does = "the test tank and its heir hit harder"
    assert summary(STRONGER, duels) == f"{does}: its duels hits 2, pass 1; the others pass 1"
    assert summary(STRONGER, duels[:1]) == f"{does}: its duels pass 1; the others none"


def test_the_runner_may_fail_a_broken_map() -> None:
    combat_breaks._run([sys.executable, "-c", "raise SystemExit(1)"])


def _with_heirs(actor: str) -> frozenset[str]:
    """The actor and each that inherits it, directly or through another, by the mods' committed rules."""
    parents: dict[str, set[str]] = {}
    for folder in ("ra2", "yr"):
        for path in (combat_breaks.REPO_ROOT / "mods" / folder / "rules").glob("*.yaml"):
            child = ""
            for line in path.read_text(encoding="utf-8").splitlines():
                if opened := re.match(r"([\w.^]+):", line):
                    child = opened[1].lower()
                elif inherits := re.match(r"\tInherits(?:@\S+)?: ([\w.^]+)", line):
                    parents.setdefault(inherits[1].lower(), set()).add(child)
    found = {actor}
    while more := {child for parent in found for child in parents.get(parent, set())} - found:
        found |= more
    return frozenset(found)


@pytest.mark.parametrize("name", sorted(BREAKS))
def test_every_break_names_each_type_whose_rules_it_changes(name: str) -> None:
    """An heir left out would count as a duel that the break shouldn't touch."""
    named = BREAKS[name].rules.partition(":")[0]
    assert BREAKS[name].actors == _with_heirs(named)


@pytest.mark.parametrize("name", sorted(BREAKS))
def test_every_break_touches_a_duel_of_the_committed_table(name: str) -> None:
    table = (combat_breaks.MAPS / "combat" / "cases.lua").read_text(encoding="utf-8")
    assert any(BREAKS[name].touches(case) for case in parse_cases(table))


UNBROKEN = "combat-20261219T090000-run1.lua.log"
PASSING = [_duel("htnk", "tgun", Outcome.PASS), _duel("tgun", "htnk", Outcome.PASS)]


def _play_with(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: pathlib.Path,
    *,
    unbroken: list[Duel],
    broken: list[Duel] | ValueError,
) -> list[str]:
    """Points the tool at a small map and its kept log, whose duels came out as `unbroken`; a game of the copy
    keeps a log too, judged as `broken` or refused with it. Returns the list the games played are added to."""
    _combat_map(tmp_path / "maps")
    (tmp_path / UNBROKEN).write_text("", encoding="utf-8")
    played: list[str] = []

    def run(command: Sequence[str]) -> None:
        assert (tmp_path / "maps" / COPY / "rules.yaml").exists()
        played.append(command[-1])
        (tmp_path / f"{COPY}-20261219T100000-run1.lua.log").write_text("", encoding="utf-8")

    def judge_log(_args: object, log: pathlib.Path) -> list[Duel]:
        if log.name == UNBROKEN:
            return unbroken
        if isinstance(broken, ValueError):
            raise broken
        return broken

    monkeypatch.setattr(combat_breaks, "MAPS", tmp_path / "maps")
    monkeypatch.setattr(combat_breaks, "LOGS", tmp_path)
    monkeypatch.setattr(combat_breaks, "_run", run)
    monkeypatch.setattr(combat_breaks, "judge_log", judge_log)
    return played


@pytest.mark.parametrize(
    ("outcome", "code"),
    [(Outcome.HITS, 0), (Outcome.TIME, 1), (Outcome.TIMEOUT, 1), (Outcome.PASS, 1)],
)
def test_the_exit_code_says_whether_the_break_was_caught(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: pathlib.Path,
    capsys: pytest.CaptureFixture[str],
    outcome: Outcome,
    code: int,
) -> None:
    broken = [_duel("htnk", "tgun", outcome), _duel("tgun", "htnk", Outcome.PASS)]
    played = _play_with(monkeypatch, tmp_path, unbroken=PASSING, broken=broken)
    assert combat_breaks.main(["damage"]) == code
    assert played == [COPY]
    assert f"its duels {outcome.value} 1; the others pass 1" in capsys.readouterr().out
    assert not (tmp_path / "maps" / COPY).exists()


@pytest.mark.parametrize(
    ("broken", "complaint"),
    [
        pytest.param(CombatError("the log has no end"), "the log has no end", id="refused"),
        pytest.param(TextFileError("run1.lua.log: not UTF-8 text"), "not UTF-8 text", id="damaged"),
        pytest.param(
            [_duel("htnk", "tgun", Outcome.HITS), _duel("tgun", "htnk", Outcome.UNPLAYED)],
            "lacks 1 duels of the case table, tgun_vs_htnk first",
            id="a-duel-was-not-played",
        ),
    ],
)
def test_a_game_that_cant_be_judged_leaves_no_copy_behind(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: pathlib.Path,
    capsys: pytest.CaptureFixture[str],
    broken: list[Duel] | ValueError,
    complaint: str,
) -> None:
    _play_with(monkeypatch, tmp_path, unbroken=PASSING, broken=broken)
    assert combat_breaks.main(["damage"]) == 2
    assert complaint in capsys.readouterr().err
    assert not (tmp_path / "maps" / COPY).exists()


def test_a_script_in_another_encoding_is_named_and_leaves_no_copy_behind(
    monkeypatch: pytest.MonkeyPatch, tmp_path: pathlib.Path, capsys: pytest.CaptureFixture[str]
) -> None:
    played = _play_with(monkeypatch, tmp_path, unbroken=PASSING, broken=PASSING)
    (tmp_path / "maps" / "combat" / "combat.lua").write_bytes(b"-- \xfc\n")
    assert combat_breaks.main(["damage"]) == 2
    copy = tmp_path / "maps" / COPY
    message = f"combat_breaks: {copy / 'combat.lua'}: not UTF-8 text, at byte 3\n"
    assert capsys.readouterr().err == message
    assert played == []
    assert not copy.exists()


@pytest.mark.parametrize("outcome", [Outcome.HITS, Outcome.UNPLAYED])
def test_a_map_that_fails_without_a_break_is_not_broken(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: pathlib.Path,
    capsys: pytest.CaptureFixture[str],
    outcome: Outcome,
) -> None:
    """The duel that fails already would count as caught by whatever rule is broken next."""
    unbroken = [_duel("htnk", "tgun", outcome), _duel("tgun", "htnk", Outcome.PASS)]
    played = _play_with(monkeypatch, tmp_path, unbroken=unbroken, broken=unbroken)
    assert combat_breaks.main(["damage"]) == 2
    assert "htnk_vs_tgun first" in capsys.readouterr().err
    assert played == []


def test_a_map_that_was_never_played_is_not_broken(
    monkeypatch: pytest.MonkeyPatch, tmp_path: pathlib.Path, capsys: pytest.CaptureFixture[str]
) -> None:
    played = _play_with(monkeypatch, tmp_path, unbroken=PASSING, broken=PASSING)
    (tmp_path / UNBROKEN).unlink()
    assert combat_breaks.main(["damage"]) == 2
    assert "play the map with tools/testmaps/run_test_map.py combat" in capsys.readouterr().err
    assert played == []


def test_a_dry_run_says_the_rules_and_plays_nothing(
    monkeypatch: pytest.MonkeyPatch, tmp_path: pathlib.Path, capsys: pytest.CaptureFixture[str]
) -> None:
    played = _play_with(monkeypatch, tmp_path, unbroken=PASSING, broken=PASSING)
    assert combat_breaks.main(["reload", "--dry-run"]) == 0
    assert BREAKS["reload"].rules in capsys.readouterr().out
    assert played == []
    assert not (tmp_path / "maps" / COPY).exists()
