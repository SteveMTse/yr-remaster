"""Tests for tools/fidelity/fidelity.py's command line, with every loader replaced by a fake."""

from __future__ import annotations

import pathlib
import sys

import pytest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / "tools" / "import"))
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / "tools" / "fidelity"))

import csf_to_fluent
import fidelity
import rules_from_ini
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
    monkeypatch.setattr(fidelity, "run_index", lambda _root, **_options: NO_RULES)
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

    monkeypatch.setattr(fidelity, "run_index", index_text)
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
    assert "utf-8" in capsys.readouterr().err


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
