"""Tests for tools/fidelity/fidelity.py's command line, with every loader replaced by a fake."""

from __future__ import annotations

import pathlib
import sys

import pytest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / "tools" / "import"))
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / "tools" / "fidelity"))

import csf_to_fluent
import fidelity
from combat import CombatError, Expected
from findings import Finding, Verdict
from rules_from_ini import RulesImportError

SENTINEL = "SENTINEL-VALUE-7731"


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
    report = tmp_path / "fidelity.md"
    assert fidelity.main(["rules", *options, "--report", str(report), "--dry-run"]) == 0
    assert not (tmp_path / "private").exists()
    assert not report.exists()
    assert f"would write {report}" in capsys.readouterr().out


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
    findings = [Finding(Verdict.MATCH), Finding(Verdict.MATCH), Finding(Verdict.LOST)]
    options = fake_inputs(monkeypatch, tmp_path, findings)
    fidelity.main(["rules", *options])
    out = capsys.readouterr().out
    assert "match: 2" in out
    assert "lost: 1" in out


def test_a_failing_loader_exits_two(
    monkeypatch: pytest.MonkeyPatch, tmp_path: pathlib.Path, capsys: pytest.CaptureFixture[str]
) -> None:
    options = fake_inputs(monkeypatch, tmp_path, [])

    def broken(_root: pathlib.Path, **_options: str) -> tuple[dict[str, object], dict[str, object]]:
        raise RulesImportError("engine gone")

    monkeypatch.setattr(fidelity, "load_index", broken)
    assert fidelity.main(["rules", *options]) == 2
    assert "fidelity: engine gone" in capsys.readouterr().err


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
        '[[explained]]\nverdict = "nonsense"\nreason = "r"\n', encoding="utf-8"
    )
    assert fidelity.main(["rules", *options]) == 2
    assert (
        f"{tmp_path / 'explained.toml'}: explained.toml entry 1: unknown verdict" in capsys.readouterr().err
    )


COMBAT_TABLE = """
CombatCases = {
    { Name = "tgun_vs_twall", Attacker = "tgun", Target = "twall", Distance = 3 },
    { Name = "tgun_vs_tpet", Attacker = "tgun", Target = "tpet", Distance = 3 },
}
"""


def combat_inputs(monkeypatch: pytest.MonkeyPatch, tmp_path: pathlib.Path, log: str) -> list[str]:
    """Fake the rules and the engine for the combat check: every duel expects 2 shots over 10 ticks."""
    cases = tmp_path / "cases.lua"
    cases.write_text(COMBAT_TABLE, encoding="utf-8")
    log_path = tmp_path / "combat.lua.log"
    log_path.write_text(log, encoding="utf-8")
    monkeypatch.setattr(fidelity, "read_ini", lambda path: path)
    monkeypatch.setattr(fidelity, "load_effective", lambda _root, **_options: None)
    monkeypatch.setattr(fidelity, "weapon_of", lambda _rules, _case: "TCannon")
    monkeypatch.setattr(fidelity, "burst_delays", lambda _effective, _weapon: [])
    monkeypatch.setattr(fidelity, "expected", lambda _rules, _case, _delays: Expected(2, 10))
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


def test_combat_dry_run_writes_nothing(monkeypatch: pytest.MonkeyPatch, tmp_path: pathlib.Path) -> None:
    options = combat_inputs(monkeypatch, tmp_path, "COMBAT tgun_vs_twall hits=2 first=1 dead=11\n")
    report = tmp_path / "combat.md"
    assert fidelity.main(["combat", *options, "--report", str(report), "--dry-run"]) == 1
    assert not report.exists()
    assert not (tmp_path / "private").exists()


def test_newest_log_takes_the_latest_kept_run(tmp_path: pathlib.Path) -> None:
    names = (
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
    with pytest.raises(CombatError, match=r"run_test_map\.py combat"):
        fidelity.newest_log(tmp_path)
