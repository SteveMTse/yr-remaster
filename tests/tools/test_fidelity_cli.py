"""Tests for tools/fidelity/fidelity.py's command line, with every loader replaced by a fake."""

from __future__ import annotations

import os
import pathlib
import re
import sys
import time

import pytest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / "tools" / "import"))
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / "tools" / "fidelity"))

import csf_to_fluent
import fidelity
import rules_from_ini
from combat import CombatError, Expected
from findings import Finding, Verdict
from output_paths import check_output_path
from rules_from_ini import RulesImportError

SENTINEL = "SENTINEL-VALUE-7731"
NO_RULES = '{"actors": {}, "weapons": {}}'


def fake_inputs(
    monkeypatch: pytest.MonkeyPatch, tmp_path: pathlib.Path, findings: list[Finding]
) -> list[str]:
    """Replace the loaders and return the options that point every input into tmp_path."""
    csf = tmp_path / "ra2md.csf"
    csf.write_bytes(b"")
    mapping = tmp_path / "mapping.toml"
    mapping.write_text("", encoding="utf-8")
    explained = tmp_path / "explained.toml"
    if not explained.exists():
        explained.write_text("", encoding="utf-8")
    monkeypatch.setattr(fidelity, "read_ini", lambda path: path)
    monkeypatch.setattr(fidelity, "parse_csf", lambda data: data)
    monkeypatch.setattr(csf_to_fluent, "message_keys", lambda _table: frozenset())
    monkeypatch.setattr(fidelity, "load_mapping", lambda text: text)
    monkeypatch.setattr(fidelity, "run_index_without_values", lambda _root, **_options: NO_RULES)
    monkeypatch.setattr(fidelity, "load_index", lambda _root, **_options: ({}, {}))
    monkeypatch.setattr(fidelity, "load_effective", lambda _root, **_options: None)
    monkeypatch.setattr(fidelity, "diff_rules", lambda *_args, **_kwargs: list(findings))
    return [
        "--rules",
        str(tmp_path / "rulesmd.ini"),
        "--art",
        str(tmp_path / "artmd.ini"),
        "--csf",
        str(csf),
        "--mapping",
        str(mapping),
        "--explained",
        str(explained),
        "--private-dir",
        str(tmp_path / "private"),
    ]


def test_the_default_inputs_are_the_ones_the_importer_reads() -> None:
    """Else the harness would judge the import by rules it wasn't made from."""
    ours = vars(fidelity.build_parser().parse_args(["rules"]))
    importers = vars(rules_from_ini._build_parser().parse_args([]))
    inputs = ("rules", "art", "art_list", "csf", "mapping", "mod", "dotnet")
    assert {name: ours[name] for name in inputs} == {name: importers[name] for name in inputs}


def test_the_default_explanations_are_the_committed_file_and_one_beside_the_private_listing() -> None:
    committed, private = fidelity.DEFAULT_EXPLAINED
    assert committed == pathlib.Path(fidelity.__file__).with_name("explained.toml")
    assert committed.is_file()
    args = fidelity.build_parser().parse_args(["rules"])
    assert private == args.private_dir / "explained.toml"
    check_output_path(private, fidelity.REPO_ROOT)


def test_a_command_line_without_a_command_says_so(capsys: pytest.CaptureFixture[str]) -> None:
    with pytest.raises(SystemExit):
        fidelity.main([])
    assert "required: command" in capsys.readouterr().err


def test_the_files_and_the_mod_given_are_the_ones_compared(
    monkeypatch: pytest.MonkeyPatch, tmp_path: pathlib.Path
) -> None:
    options = fake_inputs(monkeypatch, tmp_path, [])
    mods: list[str] = []
    inputs: list[object] = []

    def index_text(_root: pathlib.Path, *, mod: str, **_options: object) -> str:
        mods.append(mod)
        return NO_RULES

    def index(_root: pathlib.Path, *, mod: str, **_options: object) -> tuple[dict[str, str], dict[str, str]]:
        mods.append(mod)
        return {}, {}

    def diff(rules: object, art: object, *_args: object, **_options: object) -> list[Finding]:
        inputs.extend((rules, art))
        return []

    monkeypatch.setattr(fidelity, "run_index_without_values", index_text)
    monkeypatch.setattr(fidelity, "load_index", index)
    monkeypatch.setattr(fidelity, "load_effective", lambda _root, *, mod, **_options: mods.append(mod))
    monkeypatch.setattr(fidelity, "diff_rules", diff)
    assert fidelity.main(["rules", *options, "--mod", "tmod"]) == 0
    assert mods == ["tmod", "tmod", "tmod"]
    assert inputs == [tmp_path / "rulesmd.ini", tmp_path / "artmd.ini"]


def test_all_matching_exits_zero(monkeypatch: pytest.MonkeyPatch, tmp_path: pathlib.Path) -> None:
    finding = Finding(Verdict.MATCH, subject="tsoldier", ours=SENTINEL, original=SENTINEL)
    options = fake_inputs(monkeypatch, tmp_path, [finding])
    assert fidelity.main(["rules", *options]) == 0
    assert (tmp_path / "private" / "rules.md").exists()


def test_an_unexplained_finding_exits_one(monkeypatch: pytest.MonkeyPatch, tmp_path: pathlib.Path) -> None:
    options = fake_inputs(
        monkeypatch, tmp_path, [Finding(Verdict.LOST, subject="tsoldier", path="Health.HP")]
    )
    assert fidelity.main(["rules", *options]) == 1


def test_an_explanation_clears_the_finding(monkeypatch: pytest.MonkeyPatch, tmp_path: pathlib.Path) -> None:
    (tmp_path / "explained.toml").write_text(
        '[[explained]]\nverdict = "lost"\nreason = "why"\nsubject = "tsoldier"\n', encoding="utf-8"
    )
    options = fake_inputs(
        monkeypatch, tmp_path, [Finding(Verdict.LOST, subject="tsoldier", path="Health.HP")]
    )
    assert fidelity.main(["rules", *options]) == 0


def test_the_report_states_no_private_value(monkeypatch: pytest.MonkeyPatch, tmp_path: pathlib.Path) -> None:
    finding = Finding(
        Verdict.OVERRIDDEN, subject="tsoldier", path="Health.HP", ours=SENTINEL, original=SENTINEL
    )
    options = fake_inputs(monkeypatch, tmp_path, [finding])
    report = tmp_path / "fidelity.md"
    fidelity.main(["rules", *options, "--report", str(report)])
    assert report.read_text(encoding="utf-8").startswith("# Faithfulness report")
    assert SENTINEL not in report.read_text(encoding="utf-8")
    assert SENTINEL in (tmp_path / "private" / "rules.md").read_text(encoding="utf-8")


def test_dry_run_writes_nothing(
    monkeypatch: pytest.MonkeyPatch, tmp_path: pathlib.Path, capsys: pytest.CaptureFixture[str]
) -> None:
    options = fake_inputs(monkeypatch, tmp_path, [Finding(Verdict.MATCH)])
    report, private = tmp_path / "fidelity.md", tmp_path / "private" / "rules.md"
    assert fidelity.main(["rules", *options, "--report", str(report), "--dry-run"]) == 0
    assert not private.parent.exists()
    assert not report.exists()
    assert capsys.readouterr().out == f"match: 1\nwould write {private}\nwould write {report}\n"


def test_a_dry_run_says_whether_all_is_explained(
    monkeypatch: pytest.MonkeyPatch, tmp_path: pathlib.Path, capsys: pytest.CaptureFixture[str]
) -> None:
    options = fake_inputs(monkeypatch, tmp_path, [Finding(Verdict.LOST, subject="tsoldier")])
    assert fidelity.main(["rules", *options, "--dry-run"]) == 1
    assert capsys.readouterr().out == f"lost: 1\nwould write {tmp_path / 'private' / 'rules.md'}\n"


def test_a_missing_explanations_file_that_was_given_exits_two(
    monkeypatch: pytest.MonkeyPatch, tmp_path: pathlib.Path
) -> None:
    options = fake_inputs(monkeypatch, tmp_path, [Finding(Verdict.MATCH)])
    options[options.index("--explained") + 1] = str(tmp_path / "missing.toml")
    assert fidelity.main(["rules", *options]) == 2


def test_a_failed_write_exits_two(
    monkeypatch: pytest.MonkeyPatch, tmp_path: pathlib.Path, capsys: pytest.CaptureFixture[str]
) -> None:
    options = fake_inputs(monkeypatch, tmp_path, [Finding(Verdict.MATCH)])

    def full_disk(_path: pathlib.Path, _text: str) -> None:
        raise OSError("disk full")

    monkeypatch.setattr(fidelity, "write_atomically", full_disk)
    assert fidelity.main(["rules", *options]) == 2
    assert "fidelity: disk full" in capsys.readouterr().err


def test_counts_are_printed(
    monkeypatch: pytest.MonkeyPatch, tmp_path: pathlib.Path, capsys: pytest.CaptureFixture[str]
) -> None:
    findings = [Finding(Verdict.LOST), Finding(Verdict.MATCH), Finding(Verdict.MATCH)]
    options = fake_inputs(monkeypatch, tmp_path, findings)
    report = tmp_path / "fidelity.md"
    fidelity.main(["rules", *options, "--report", str(report)])
    assert capsys.readouterr().out.splitlines() == [
        "match: 2",
        "lost: 1",
        f"wrote {tmp_path / 'private' / 'rules.md'}",
        f"wrote {report}",
    ]


def test_a_failing_loader_exits_two(
    monkeypatch: pytest.MonkeyPatch, tmp_path: pathlib.Path, capsys: pytest.CaptureFixture[str]
) -> None:
    options = fake_inputs(monkeypatch, tmp_path, [])

    def broken(_root: pathlib.Path, **_options: str) -> tuple[dict[str, object], dict[str, object]]:
        raise RulesImportError("engine gone")

    monkeypatch.setattr(fidelity, "load_index", broken)
    assert fidelity.main(["rules", *options]) == 2
    assert "fidelity: engine gone" in capsys.readouterr().err


def test_a_malformed_art_list_exits_two(
    monkeypatch: pytest.MonkeyPatch, tmp_path: pathlib.Path, capsys: pytest.CaptureFixture[str]
) -> None:
    options = fake_inputs(monkeypatch, tmp_path, [])
    art_list = tmp_path / "art_list.toml"
    art_list.write_text("buildings = 1\n", encoding="utf-8")
    assert fidelity.main(["rules", *options, "--art-list", str(art_list)]) == 2
    assert capsys.readouterr().err.startswith("fidelity: ")


@pytest.mark.parametrize("option", ["--mapping", "--explained", "--art-list"])
def test_a_file_that_is_not_utf8_exits_two(
    monkeypatch: pytest.MonkeyPatch, tmp_path: pathlib.Path, capsys: pytest.CaptureFixture[str], option: str
) -> None:
    options = fake_inputs(monkeypatch, tmp_path, [])
    unreadable = tmp_path / "unreadable.toml"
    unreadable.write_bytes(b"\xff\xfe")
    assert fidelity.main(["rules", *options, option, str(unreadable)]) == 2
    assert f"{unreadable}: not UTF-8 text" in capsys.readouterr().err


def test_without_explained_each_default_file_that_exists_applies(
    monkeypatch: pytest.MonkeyPatch, tmp_path: pathlib.Path
) -> None:
    options = fake_inputs(monkeypatch, tmp_path, [Finding(Verdict.UNMAPPED, key="VoiceMove")])
    i = options.index("--explained")
    del options[i : i + 2]
    families = tmp_path / "families.toml"
    families.write_text(
        '[[explained]]\nverdict = "unmapped"\nreason = "r"\nkey = "Voice*"\n', encoding="utf-8"
    )
    monkeypatch.setattr(fidelity, "DEFAULT_EXPLAINED", (families, tmp_path / "missing.toml"))
    assert fidelity.main(["rules", *options]) == 0
    monkeypatch.setattr(fidelity, "DEFAULT_EXPLAINED", (tmp_path / "missing.toml",))
    assert fidelity.main(["rules", *options]) == 1


def test_private_dir_inside_the_repository_is_refused(
    monkeypatch: pytest.MonkeyPatch, tmp_path: pathlib.Path
) -> None:
    options = fake_inputs(monkeypatch, tmp_path, [Finding(Verdict.MATCH)])
    options[options.index("--private-dir") + 1] = str(fidelity.REPO_ROOT / "docs")
    assert fidelity.main(["rules", *options]) == 2


def test_every_explanations_file_given_applies(
    monkeypatch: pytest.MonkeyPatch, tmp_path: pathlib.Path
) -> None:
    findings = [Finding(Verdict.LOST, subject="tsoldier"), Finding(Verdict.UNMAPPED, key="VoiceMove")]
    options = fake_inputs(monkeypatch, tmp_path, findings)
    families = tmp_path / "families.toml"
    families.write_text(
        '[[explained]]\nverdict = "unmapped"\nreason = "r"\nkey = "Voice*"\n', encoding="utf-8"
    )
    (tmp_path / "explained.toml").write_text(
        '[[explained]]\nverdict = "lost"\nreason = "r"\nsubject = "tsoldier"\n', encoding="utf-8"
    )
    assert fidelity.main(["rules", *options, "--explained", str(families)]) == 0


def test_a_malformed_explanations_file_is_named(
    monkeypatch: pytest.MonkeyPatch, tmp_path: pathlib.Path, capsys: pytest.CaptureFixture[str]
) -> None:
    options = fake_inputs(monkeypatch, tmp_path, [])
    (tmp_path / "explained.toml").write_text(
        '[[explained]]\nverdict = "nonsense"\nreason = "r"\nkey = "K"\n', encoding="utf-8"
    )
    assert fidelity.main(["rules", *options]) == 2
    assert (
        f"{tmp_path / 'explained.toml'}: explained.toml entry 1: unknown verdict" in capsys.readouterr().err
    )


GAME_START = time.mktime((2026, 12, 16, 10, 0, 0, 0, 0, -1))
KEPT_LOG = "combat-20261216T100000-run1.lua.log"
"""The name the runner keeps the log of a game under that started at `GAME_START`."""

COMBAT_TABLE = """
CombatCases = {
    { Name = "tgun_vs_twall", Attacker = "tgun", Target = "twall", Distance = 3 },
    { Name = "tgun_vs_tpet", Attacker = "tgun", Target = "tpet", Distance = 3 },
}
"""


def combat_inputs(monkeypatch: pytest.MonkeyPatch, tmp_path: pathlib.Path, log: str) -> list[str]:
    """Fake the rules and the engine for the combat check: every duel expects 2 shots a reload of 10 ticks
    apart, in a game that has played them all since the rules last changed. One duel that times its reload
    is enough."""
    cases = tmp_path / "cases.lua"
    cases.write_text(COMBAT_TABLE, encoding="utf-8")
    log_path = tmp_path / KEPT_LOG
    log_path.write_text(f"{log}COMBAT done\n", encoding="utf-8")
    monkeypatch.setattr(fidelity, "check_fresh", lambda _log, _root: None)
    monkeypatch.setattr(fidelity, "read_ini", lambda path: path)
    monkeypatch.setattr(fidelity, "load_effective", lambda _root, **_options: None)
    monkeypatch.setattr(fidelity, "weapon_of", lambda _rules, _case: "TCannon")
    monkeypatch.setattr(fidelity, "burst_delays", lambda _effective, _weapon: [])
    monkeypatch.setattr(fidelity, "expected", lambda _rules, _case, _delays: Expected(2, 10, reloads=1))
    monkeypatch.setattr(fidelity, "check_fired", lambda _effective, _case, _weapon: None)
    monkeypatch.setattr(fidelity, "TIMED_DUELS", 1)
    return [
        "--rules",
        str(tmp_path / "rulesmd.ini"),
        "--cases",
        str(cases),
        "--log",
        str(log_path),
        "--private-dir",
        str(tmp_path / "private"),
    ]


def test_combat_exits_zero_when_every_duel_passes(
    monkeypatch: pytest.MonkeyPatch, tmp_path: pathlib.Path
) -> None:
    log = "COMBAT tgun_vs_twall hits=2 first=100 dead=110\nCOMBAT tgun_vs_tpet hits=2 first=50 dead=60\n"
    report = tmp_path / "combat.md"
    options = combat_inputs(monkeypatch, tmp_path, log)
    assert fidelity.main(["combat", *options, "--report", str(report)]) == 0
    private = (tmp_path / "private" / "combat.md").read_text(encoding="utf-8")
    assert "tgun_vs_twall" in private
    public = report.read_text(encoding="utf-8")
    assert public.startswith(fidelity.COMBAT_REPORT_HEADER)
    assert "Passing: 2 of 2 duels." in public


def test_combat_report_names_no_duel(monkeypatch: pytest.MonkeyPatch, tmp_path: pathlib.Path) -> None:
    log = "COMBAT tgun_vs_twall hits=3 first=100 dead=130\n"
    report = tmp_path / "combat.md"
    options = combat_inputs(monkeypatch, tmp_path, log)
    assert fidelity.main(["combat", *options, "--report", str(report)]) == 1
    public = report.read_text(encoding="utf-8")
    for name in ("tgun", "twall", "tpet", "TCannon"):
        assert name not in public
    assert "| hits | 1 |" in public
    assert "| unplayed | 1 |" in public


def test_combat_without_a_log_exits_two(
    monkeypatch: pytest.MonkeyPatch, tmp_path: pathlib.Path, capsys: pytest.CaptureFixture[str]
) -> None:
    options = combat_inputs(monkeypatch, tmp_path, "")
    options[options.index("--log") + 1] = str(tmp_path / "missing.lua.log")
    assert fidelity.main(["combat", *options]) == 2
    assert "missing.lua.log" in capsys.readouterr().err


@pytest.mark.parametrize("option", ["--cases", "--log"])
def test_combat_exits_two_at_a_file_that_is_not_utf8(
    monkeypatch: pytest.MonkeyPatch, tmp_path: pathlib.Path, capsys: pytest.CaptureFixture[str], option: str
) -> None:
    options = combat_inputs(monkeypatch, tmp_path, "")
    unreadable = pathlib.Path(options[options.index(option) + 1])
    unreadable.write_bytes(b"\xff\xfe")
    assert fidelity.main(["combat", *options]) == 2
    assert f"{unreadable}: not UTF-8 text" in capsys.readouterr().err


def test_combat_dry_run_writes_nothing(monkeypatch: pytest.MonkeyPatch, tmp_path: pathlib.Path) -> None:
    options = combat_inputs(monkeypatch, tmp_path, "COMBAT tgun_vs_twall hits=2 first=1 dead=11\n")
    report = tmp_path / "combat.md"
    assert fidelity.main(["combat", *options, "--report", str(report), "--dry-run"]) == 1
    assert not report.exists()
    assert not (tmp_path / "private").exists()


def test_combat_refuses_a_duel_the_table_lacks(
    monkeypatch: pytest.MonkeyPatch, tmp_path: pathlib.Path, capsys: pytest.CaptureFixture[str]
) -> None:
    options = combat_inputs(monkeypatch, tmp_path, "COMBAT tgun_vs_tbus hits=2 first=100 dead=110\n")
    assert fidelity.main(["combat", *options]) == 2
    assert "has a duel the case table lacks: tgun_vs_tbus" in capsys.readouterr().err


def test_combat_refuses_a_private_dir_inside_the_repository(
    monkeypatch: pytest.MonkeyPatch, tmp_path: pathlib.Path, capsys: pytest.CaptureFixture[str]
) -> None:
    options = combat_inputs(monkeypatch, tmp_path, "COMBAT tgun_vs_twall hits=2 first=100 dead=110\n")
    options[options.index("--private-dir") + 1] = str(fidelity.REPO_ROOT / "docs")
    assert fidelity.main(["combat", *options, "--dry-run"]) == 2
    assert "docs" in capsys.readouterr().err


def test_combat_refuses_a_log_of_another_map(
    monkeypatch: pytest.MonkeyPatch, tmp_path: pathlib.Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """A broken copy's game would pass for the map's own."""
    options = combat_inputs(monkeypatch, tmp_path, "COMBAT tgun_vs_twall hits=2 first=100 dead=110\n")
    log = pathlib.Path(options[options.index("--log") + 1])
    other = log.rename(log.with_name(KEPT_LOG.replace("combat", "combat-mutant")))
    options[options.index("--log") + 1] = str(other)
    assert fidelity.main(["combat", *options]) == 2
    assert f"{other.name} is a game of combat-mutant" in capsys.readouterr().err


def test_combat_exits_one_while_too_few_duels_time_a_reload(
    monkeypatch: pytest.MonkeyPatch, tmp_path: pathlib.Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """Every duel passes, and yet the checks fall short of what PLAN.md asks."""
    log = "COMBAT tgun_vs_twall hits=2 first=100 dead=110\nCOMBAT tgun_vs_tpet hits=2 first=50 dead=60\n"
    options = combat_inputs(monkeypatch, tmp_path, log)
    monkeypatch.setattr(fidelity, "TIMED_DUELS", 3)
    assert fidelity.main(["combat", *options]) == 1
    assert "pass and time a reload: 2 (3 needed)\n" in capsys.readouterr().out


def test_combat_counts_the_duels_that_pass_and_time_a_reload(
    monkeypatch: pytest.MonkeyPatch, tmp_path: pathlib.Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """One of the two passes within its first burst, then the other takes a shot too many."""
    within = {"twall": Expected(2, 10, reloads=1), "tpet": Expected(2, 5, reloads=0)}
    passing = "COMBAT tgun_vs_tpet hits=2 first=50 dead=55\n"
    options = combat_inputs(monkeypatch, tmp_path, f"COMBAT tgun_vs_twall hits=2 first=1 dead=11\n{passing}")
    monkeypatch.setattr(fidelity, "expected", lambda _rules, case, _delays: within[case.target])
    assert fidelity.main(["combat", *options]) == 0
    assert "pass and time a reload: 1 (1 needed)\n" in capsys.readouterr().out

    options = combat_inputs(monkeypatch, tmp_path, f"COMBAT tgun_vs_twall hits=3 first=1 dead=11\n{passing}")
    monkeypatch.setattr(fidelity, "expected", lambda _rules, case, _delays: within[case.target])
    assert fidelity.main(["combat", *options]) == 1
    assert "pass and time a reload: 0 (1 needed)\n" in capsys.readouterr().out


def test_newest_log_takes_the_latest_kept_run(tmp_path: pathlib.Path) -> None:
    names = (
        "combat-mutant-20261216T110000-run1.lua.log",
        "combat-20261216T090000-run1.lua.log",
        "combat-20261216T100000-run9.lua.log",
        "combat-20261216T100000-run10.lua.log",
        "combat-20261216T100000-run2.out.log",
        "combat-notes.lua.log",
        "other-20261217T000000-run1.lua.log",
    )
    for name in names:
        (tmp_path / name).write_text("", encoding="utf-8")
    assert fidelity.newest_log(tmp_path).name == "combat-20261216T100000-run10.lua.log"


def test_newest_log_says_how_to_make_one(tmp_path: pathlib.Path) -> None:
    for keep_dir in (tmp_path, tmp_path / "never-made"):
        with pytest.raises(CombatError, match=r"run_test_map\.py combat"):
            fidelity.newest_log(keep_dir)


def test_combat_says_which_log_it_judged(
    monkeypatch: pytest.MonkeyPatch, tmp_path: pathlib.Path, capsys: pytest.CaptureFixture[str]
) -> None:
    log = "COMBAT tgun_vs_twall hits=2 first=100 dead=110\nCOMBAT tgun_vs_tpet hits=2 first=50 dead=60\n"
    report = tmp_path / "combat.md"
    options = combat_inputs(monkeypatch, tmp_path, log)
    assert fidelity.main(["combat", *options, "--report", str(report)]) == 0
    assert f"judged {KEPT_LOG}" in capsys.readouterr().out
    public = report.read_text(encoding="utf-8")
    assert f"Played: `{KEPT_LOG}`." in public
    assert "Fewer than 40 passing duels take at least one reload." in public


@pytest.mark.parametrize(
    ("check", "complaint"),
    [("check_fresh", "was played too early"), ("check_fired", "fires another weapon")],
)
def test_combat_stops_at_what_a_check_refuses(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: pathlib.Path,
    capsys: pytest.CaptureFixture[str],
    check: str,
    complaint: str,
) -> None:
    def refuse(*_args: object) -> None:
        raise CombatError(complaint)

    options = combat_inputs(monkeypatch, tmp_path, "COMBAT tgun_vs_twall hits=2 first=100 dead=110\n")
    monkeypatch.setattr(fidelity, check, refuse)
    assert fidelity.main(["combat", *options]) == 2
    assert complaint in capsys.readouterr().err
    assert not (tmp_path / "private").exists()


READ_BY_THE_GAME = (
    "engine/bin/OpenRA.Game.dll",
    "engine/bin/OpenRA.Mods.YR.dll",
    "mods/ra2/rules/a.yaml",
    "mods/ra2/weapons/a.yaml",
    "mods/yr/mod.yaml",
    "mods/yr/rules/a.yaml",
    "mods/yr/rules/imported/values.yaml",
    "mods/yr/weapons/a.yaml",
    "mods/yr/weapons/imported/values.yaml",
    "mods/yr/scripts/test-map.lua",
    "mods/yr/maps/test/combat/cases.lua",
)


def touched(path: pathlib.Path, at: float) -> pathlib.Path:
    """An empty file whose content last changed at this time, as a file's time."""
    path.parent.mkdir(parents=True, exist_ok=True)
    path.touch()
    os.utime(path, (at, at))
    return path


@pytest.fixture
def repo(tmp_path: pathlib.Path) -> pathlib.Path:
    """A repository with one of each file the game reads, none changed since `GAME_START`."""
    root = tmp_path / "repo"
    for name in READ_BY_THE_GAME:
        touched(root / name, GAME_START)
    return root


@pytest.fixture
def by_content(monkeypatch: pytest.MonkeyPatch) -> None:
    """Goes by the time of a file's content alone: the time of its entry, which is now, can't be set."""
    monkeypatch.setattr(fidelity, "changed_at", lambda path: path.stat().st_mtime)


@pytest.mark.usefixtures("by_content")
@pytest.mark.parametrize("name", READ_BY_THE_GAME)
def test_a_game_older_than_a_file_it_read_is_refused(repo: pathlib.Path, name: str) -> None:
    log = repo / KEPT_LOG
    fidelity.check_fresh(log, repo)

    touched(repo / name, GAME_START + 1)
    with pytest.raises(CombatError, match=f"^{re.escape(log.name)} was played before {re.escape(name)} last"):
        fidelity.check_fresh(log, repo)


@pytest.mark.usefixtures("by_content")
def test_the_newest_of_the_files_is_the_one_named(repo: pathlib.Path) -> None:
    for minutes, name in enumerate(("a", "c", "b"), start=1):
        touched(repo / f"mods/yr/rules/{name}.yaml", GAME_START + 60 * minutes)
    with pytest.raises(CombatError, match=r"before mods/yr/rules/b\.yaml last changed"):
        fidelity.check_fresh(repo / KEPT_LOG, repo)


def test_a_file_copied_in_after_the_game_is_newer_than_it(repo: pathlib.Path) -> None:
    """The fixture's files keep a time from before the game, as `cp -p` would, but they were made just now."""
    with pytest.raises(CombatError, match=r"was played before .* last changed"):
        fidelity.check_fresh(repo / KEPT_LOG, repo)


@pytest.mark.usefixtures("by_content")
def test_a_kind_of_file_that_is_gone_is_refused(repo: pathlib.Path) -> None:
    (repo / "mods/yr/weapons/imported/values.yaml").unlink()
    with pytest.raises(CombatError, match=r"^no file is mods/yr/weapons/imported/\*\.yaml"):
        fidelity.check_fresh(repo / KEPT_LOG, repo)


@pytest.mark.parametrize("name", [KEPT_LOG, KEPT_LOG.replace("combat", "combat-mutant")])
def test_a_kept_log_counts_from_the_start_of_its_game(tmp_path: pathlib.Path, name: str) -> None:
    """Its file is as old as the end of the game, and the rules may have changed while the game ran."""
    assert fidelity.played_at(touched(tmp_path / name, GAME_START + 600)) == GAME_START


@pytest.mark.parametrize("name", ["lua.log", "combat-20269999T999999-run1.lua.log"])
def test_a_log_whose_name_gives_no_start_is_refused(name: str) -> None:
    with pytest.raises(CombatError, match="doesn't say when its game started"):
        fidelity.played_at(pathlib.Path(name))
