"""Tests for tools/import/extract_game_files.py, with a fake engine utility."""

from __future__ import annotations

import pathlib
import subprocess
import sys
from collections.abc import Sequence
from typing import Any

import pytest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / "tools" / "import"))

import extract_game_files as egf


class FakeUtility:
    """Stands in for subprocess.run: records the call and writes files into cwd."""

    def __init__(self, *, writes: dict[str, bytes] | None = None, code: int = 0, stderr: str = "") -> None:
        self.writes = writes
        self.code = code
        self.stderr = stderr
        self.calls: list[tuple[list[str], dict[str, Any]]] = []

    def __call__(self, command: list[str], **kwargs: Any) -> subprocess.CompletedProcess[str]:
        self.calls.append((command, kwargs))
        cwd = pathlib.Path(kwargs["cwd"])
        names = command[command.index("--extract") + 1 :]
        writes = self.writes if self.writes is not None else dict.fromkeys(names, b"data")
        for name, data in writes.items():
            (cwd / name).write_bytes(data)
        return subprocess.CompletedProcess(command, self.code, "", self.stderr)


def _extract(repo: pathlib.Path, names: Sequence[str], run: FakeUtility) -> pathlib.Path:
    output = repo / "generated" / "extract"
    egf.extract(repo, "yr", names, output, dotnet="dotnet", run=run)
    return output


def test_command_and_environment(tmp_path: pathlib.Path) -> None:
    run = FakeUtility()
    _extract(tmp_path, ["rulesmd.ini"], run)

    ((command, kwargs),) = run.calls
    assert command == [
        "dotnet",
        str(tmp_path / "engine" / "bin" / "OpenRA.Utility.dll"),
        "yr",
        "--extract",
        "rulesmd.ini",
    ]
    assert kwargs["env"]["MOD_SEARCH_PATHS"] == f"{tmp_path / 'mods'},{tmp_path / 'engine' / 'mods'}"
    assert kwargs["env"]["ENGINE_DIR"] == str(tmp_path / "engine")
    assert pathlib.Path(kwargs["cwd"]).parent == tmp_path / "generated"
    assert kwargs["check"] is False


def test_files_land_in_the_output_and_the_scratch_folder_is_removed(tmp_path: pathlib.Path) -> None:
    output = _extract(tmp_path, ["a.ini", "b.csf"], FakeUtility())

    assert sorted(p.name for p in output.iterdir()) == ["a.ini", "b.csf"]
    assert sorted(p.name for p in (tmp_path / "generated").iterdir()) == ["extract"]


def test_a_failed_run_leaves_the_output_unchanged(tmp_path: pathlib.Path) -> None:
    output = tmp_path / "generated" / "extract"
    output.mkdir(parents=True)
    (output / "a.ini").write_bytes(b"old")
    run = FakeUtility(code=1, stderr="Unhandled exception.\n  File not found: a.ini\n\n")

    with pytest.raises(egf.ExtractError, match=r"failed \(exit 1\): File not found: a.ini$"):
        _extract(tmp_path, ["a.ini"], run)

    assert (output / "a.ini").read_bytes() == b"old"
    assert sorted(p.name for p in (tmp_path / "generated").iterdir()) == ["extract"]


def test_a_crash_is_told_by_its_exception_not_by_its_stack_trace(tmp_path: pathlib.Path) -> None:
    stderr = (
        "Unhandled exception. System.IO.IOException: Disk full\n"
        " ---> System.Exception: the inner one\n"
        "   at OpenRA.Program.Main(String[] args)\n"
    )
    with pytest.raises(egf.ExtractError, match=r"\(exit -6\): System.IO.IOException: Disk full$"):
        _extract(tmp_path, ["a.ini"], FakeUtility(code=-6, stderr=stderr))


def test_failure_without_stderr_reports_stdout_or_nothing(tmp_path: pathlib.Path) -> None:
    run = FakeUtility(code=3)
    with pytest.raises(egf.ExtractError, match=r"exit 3\): no output"):
        _extract(tmp_path, ["a.ini"], run)


@pytest.mark.parametrize("writes", [{}, {"a.ini": b"x"}, {"a.ini": b"x", "b.ini": b""}])
def test_every_file_must_be_written_and_non_empty(tmp_path: pathlib.Path, writes: dict[str, bytes]) -> None:
    output = tmp_path / "generated" / "extract"
    with pytest.raises(egf.ExtractError, match=r"did not write"):
        _extract(tmp_path, ["a.ini", "b.ini"], FakeUtility(writes=writes))
    assert not output.exists()


@pytest.mark.parametrize("name", ["", ".", "..", "../x.ini", "sub/x.ini", "sub\\x.ini"])
def test_names_must_be_plain_file_names(tmp_path: pathlib.Path, name: str) -> None:
    run = FakeUtility()
    with pytest.raises(egf.ExtractError, match=r"is not a plain file name"):
        _extract(tmp_path, ["a.ini", name], run)
    assert run.calls == []


def test_duplicate_names_are_extracted_once(tmp_path: pathlib.Path) -> None:
    run = FakeUtility()
    _extract(tmp_path, ["a.ini", "b.ini", "a.ini"], run)
    ((command, _),) = run.calls
    assert command[-2:] == ["a.ini", "b.ini"]


def test_missing_dotnet_is_an_extract_error(tmp_path: pathlib.Path) -> None:
    def no_dotnet(command: list[str], **_kwargs: Any) -> subprocess.CompletedProcess[str]:
        raise FileNotFoundError(command[0])

    with pytest.raises(egf.ExtractError, match=r"dotnet not found"):
        egf.extract(tmp_path, "yr", ["a.ini"], tmp_path / "generated" / "x", dotnet="dotnet", run=no_dotnet)
    assert sorted(p.name for p in (tmp_path / "generated").iterdir()) == []


# Command line ----------------------------------------------------------------


@pytest.fixture
def repo(tmp_path: pathlib.Path, monkeypatch: pytest.MonkeyPatch) -> pathlib.Path:
    monkeypatch.setattr(egf, "REPO_ROOT", tmp_path)
    utility = tmp_path / "engine" / "bin" / "OpenRA.Utility.dll"
    utility.parent.mkdir(parents=True)
    utility.write_bytes(b"")
    return tmp_path


def test_main_refuses_a_tracked_output(repo: pathlib.Path, capsys: pytest.CaptureFixture[str]) -> None:
    assert egf.main(["--output", str(repo / "tools")]) == 2
    assert "importers write only under" in capsys.readouterr().err


def test_main_needs_a_built_engine(repo: pathlib.Path, capsys: pytest.CaptureFixture[str]) -> None:
    (repo / "engine" / "bin" / "OpenRA.Utility.dll").unlink()
    assert egf.main([]) == 2
    assert "run make first" in capsys.readouterr().err


@pytest.mark.usefixtures("repo")
def test_main_refuses_a_path_name(capsys: pytest.CaptureFixture[str]) -> None:
    assert egf.main(["../x.ini"]) == 2
    assert "not a plain file name" in capsys.readouterr().err


def test_main_dry_run_lists_the_default_files(repo: pathlib.Path, capsys: pytest.CaptureFixture[str]) -> None:
    assert egf.main(["--dry-run", "--dotnet", "/opt/dotnet"]) == 0
    out = capsys.readouterr().out
    assert out.startswith("would run: /opt/dotnet ")
    assert out.rstrip().endswith(f"(files go to {repo / 'generated' / 'extract'})")
    assert all(name in out for name in egf.GAME_FILES)
    assert not (repo / "generated").exists()


@pytest.mark.usefixtures("repo")
def test_main_reports_a_failure(capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(subprocess, "run", FakeUtility(code=1, stderr="boom"))
    assert egf.main(["a.ini"]) == 1
    assert capsys.readouterr().err == "extract_game_files: the engine utility failed (exit 1): boom\n"


def test_main_extracts_and_reports(
    repo: pathlib.Path, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(subprocess, "run", FakeUtility())
    assert egf.main(["a.ini", "b.ini"]) == 0
    out = capsys.readouterr().out
    assert out.startswith(f"extracted 2 files -> {repo / 'generated' / 'extract'} (")
    assert (repo / "generated" / "extract" / "b.ini").read_bytes() == b"data"


def test_the_default_files_are_those_that_a_mission_is_read_with() -> None:
    read = {f"{file}{game}.ini" for file in ("rules", "art", "ai") for game in ("md", "")}
    lists = {"soundmd.ini", "evamd.ini", "thememd.ini", "ra2md.csf"}
    assert read | lists <= set(egf.GAME_FILES)
