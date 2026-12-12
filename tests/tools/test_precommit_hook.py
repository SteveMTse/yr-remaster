"""Tests for tools/git/pre-commit, run against throwaway git repositories.

Written from docs/design/pre-commit-hook.md before the hook existed, so they check
the design, not the implementation.
"""

from __future__ import annotations

import os
import pathlib
import shutil
import subprocess

import pytest

REPO_ROOT = pathlib.Path(__file__).resolve().parents[2]
HOOK = REPO_ROOT / "tools" / "git" / "pre-commit"
ALLOWED_SHP = "mods/ra2/bits/ammopips.shp"
# An absolute path, so the tests never pick up a stray git from the working directory.
GIT = shutil.which("git") or "/usr/bin/git"


def _git(repo: pathlib.Path, *args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run([GIT, "-C", str(repo), *args], check=True, capture_output=True, text=True)


def _write(repo: pathlib.Path, rel: str, data: bytes = b"x") -> None:
    path = repo / rel
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(data)


def _run_hook(
    repo: pathlib.Path, *args: str, cwd: pathlib.Path | None = None
) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [str(repo / "tools" / "git" / "pre-commit"), *args],
        cwd=cwd or repo,
        capture_output=True,
        text=True,
        check=False,
    )


@pytest.fixture
def repo(tmp_path: pathlib.Path) -> pathlib.Path:
    """A git repo holding the hook, an allowlist with one entry, and that allowlisted file."""
    _git(tmp_path, "init", "-q")
    _git(tmp_path, "config", "user.email", "test@example.invalid")
    _git(tmp_path, "config", "user.name", "Test")
    hook_dir = tmp_path / "tools" / "git"
    hook_dir.mkdir(parents=True)
    shutil.copy2(HOOK, hook_dir / "pre-commit")
    (hook_dir / "allowlist.txt").write_text(f"# comment line\n\n{ALLOWED_SHP}\n", encoding="utf-8")
    _write(tmp_path, ALLOWED_SHP)
    _write(tmp_path, "README.md", b"readme\n")
    _git(tmp_path, "add", "-A")
    _git(tmp_path, "commit", "-q", "--no-verify", "-m", "base")
    return tmp_path


def test_clean_commit_passes(repo: pathlib.Path) -> None:
    _write(repo, "mods/yr/rules/infantry.yaml", b"GI:\n")
    _git(repo, "add", "-A")
    result = _run_hook(repo)
    assert result.returncode == 0, result.stderr


def test_nothing_staged_passes(repo: pathlib.Path) -> None:
    assert _run_hook(repo).returncode == 0


@pytest.mark.parametrize(
    "rel",
    [
        "test.mix",
        "TEST.MIX",
        "deep/dir/Unit.Shp",
        "a.vxl",
        "a.hva",
        "a.tmp",
        "a.pal",
        "a.csf",
        "a.aud",
        "a.bag",
        "a.idx",
        "a.bik",
        "a.wav",
        "a.map",
        "a.mpr",
        "a.yrm",
    ],
)
def test_game_data_extensions_are_blocked(repo: pathlib.Path, rel: str) -> None:
    _write(repo, rel)
    _git(repo, "add", "-f", rel)
    result = _run_hook(repo)
    assert result.returncode == 1
    assert rel in result.stderr


@pytest.mark.parametrize(
    "rel",
    [
        "engine/OpenRA.Game.dll.txt",
        "engine_temp/x.txt",
        "generated/art/hd/gi.png",
        "build/screens/menu.png",
        ".delegation/log.jsonl",
        "mods/yr/rules/imported/values.yaml",
        "mods/yr/fluent/imported/game.ftl",
        "mods/yr/maps/campaign/all01/map.yaml",
    ],
)
def test_data_folders_are_blocked(repo: pathlib.Path, rel: str) -> None:
    _write(repo, rel)
    _git(repo, "add", "-f", rel)
    result = _run_hook(repo)
    assert result.returncode == 1
    assert rel in result.stderr


@pytest.mark.parametrize(
    "rel",
    [
        "mods/yr/maps/test/mind-control/map.yaml",
        "mods/ra2/maps/imported-looking-name/map.yaml",
        "docs/mixing-notes.md",
        "tools/import/mix_reader.py",
        "mods/yr/imported_rules_notes.md",
    ],
)
def test_lookalike_paths_pass(repo: pathlib.Path, rel: str) -> None:
    _write(repo, rel)
    _git(repo, "add", "-f", rel)
    result = _run_hook(repo)
    assert result.returncode == 0, result.stderr


def test_allowlisted_upstream_file_may_change(repo: pathlib.Path) -> None:
    _write(repo, ALLOWED_SHP, b"changed")
    _git(repo, "add", ALLOWED_SHP)
    assert _run_hook(repo).returncode == 0


def test_allowlist_is_exact_not_a_prefix(repo: pathlib.Path) -> None:
    rel = "mods/ra2/bits/ammopips.shp.bak/new.shp"
    _write(repo, rel)
    _git(repo, "add", "-f", rel)
    assert _run_hook(repo).returncode == 1


def test_deleting_game_data_is_never_blocked(repo: pathlib.Path) -> None:
    _write(repo, "mistake.mix")
    _git(repo, "add", "-f", "mistake.mix")
    _git(repo, "commit", "-q", "--no-verify", "-m", "oops")
    _git(repo, "rm", "-q", "mistake.mix")
    assert _run_hook(repo).returncode == 0


def test_rename_into_blocked_name_is_blocked(repo: pathlib.Path) -> None:
    _write(repo, "notes.txt", b"same content")
    _git(repo, "add", "notes.txt")
    _git(repo, "commit", "-q", "--no-verify", "-m", "notes")
    _git(repo, "mv", "-f", "notes.txt", "notes.mix")
    result = _run_hook(repo)
    assert result.returncode == 1
    assert "notes.mix" in result.stderr


def test_paths_with_spaces_and_newlines(repo: pathlib.Path) -> None:
    rel = "odd dir/new\nline.mix"
    _write(repo, rel)
    _git(repo, "add", "-f", rel)
    result = _run_hook(repo)
    assert result.returncode == 1
    assert "odd dir" in result.stderr


def test_reports_every_blocked_file(repo: pathlib.Path) -> None:
    for rel in ("one.mix", "two.csf", "generated/three.png"):
        _write(repo, rel)
        _git(repo, "add", "-f", rel)
    result = _run_hook(repo)
    assert result.returncode == 1
    for rel in ("one.mix", "two.csf", "generated/three.png"):
        assert rel in result.stderr


def test_runs_from_a_subdirectory(repo: pathlib.Path) -> None:
    _write(repo, "sub/x.mix")
    _git(repo, "add", "-f", "sub/x.mix")
    result = _run_hook(repo, cwd=repo / "sub")
    assert result.returncode == 1
    assert "sub/x.mix" in result.stderr


def test_all_mode_checks_tracked_files(repo: pathlib.Path) -> None:
    assert _run_hook(repo, "--all").returncode == 0
    _write(repo, "tracked.mix")
    _git(repo, "add", "-f", "tracked.mix")
    _git(repo, "commit", "-q", "--no-verify", "-m", "slipped in")
    result = _run_hook(repo, "--all")
    assert result.returncode == 1
    assert "tracked.mix" in result.stderr


def test_all_mode_includes_staged_additions(repo: pathlib.Path) -> None:
    """--all audits the index, so a staged but uncommitted addition counts too."""
    _write(repo, "staged.mix")
    _git(repo, "add", "-f", "staged.mix")
    assert _run_hook(repo, "--all").returncode == 1


def test_missing_allowlist_blocks_upstream_files(repo: pathlib.Path) -> None:
    (repo / "tools" / "git" / "allowlist.txt").unlink()
    _write(repo, ALLOWED_SHP, b"changed again")
    _git(repo, "add", ALLOWED_SHP)
    assert _run_hook(repo).returncode == 1


def test_bad_option_exits_2(repo: pathlib.Path) -> None:
    result = _run_hook(repo, "--bogus")
    assert result.returncode == 2


def test_help_exits_0(repo: pathlib.Path) -> None:
    result = _run_hook(repo, "--help")
    assert result.returncode == 0
    assert "--all" in result.stdout


def test_outside_a_git_repo_exits_2(repo: pathlib.Path, tmp_path_factory: pytest.TempPathFactory) -> None:
    outside = tmp_path_factory.mktemp("not-a-repo")
    env = {**os.environ, "GIT_CEILING_DIRECTORIES": str(outside.parent)}
    result = subprocess.run(
        [str(repo / "tools" / "git" / "pre-commit")],
        cwd=outside,
        capture_output=True,
        text=True,
        check=False,
        env=env,
    )
    assert result.returncode == 2


def test_installed_as_git_hook_blocks_commit(repo: pathlib.Path) -> None:
    hooks = repo / ".git" / "hooks"
    (hooks / "pre-commit").symlink_to(repo / "tools" / "git" / "pre-commit")
    _write(repo, "test.mix")
    _git(repo, "add", "-f", "test.mix")
    result = subprocess.run(
        [GIT, "-C", str(repo), "commit", "-q", "-m", "should fail"],
        capture_output=True,
        text=True,
        check=False,
    )
    assert result.returncode != 0
    assert "test.mix" in result.stderr


@pytest.mark.parametrize("args", [(), ("--all",)])
def test_git_failure_fails_closed(repo: pathlib.Path, args: tuple[str, ...]) -> None:
    """If git can't list the paths, the hook must block rather than wave the commit through."""
    (repo / ".git" / "index").write_bytes(b"not an index")
    assert _run_hook(repo, *args).returncode != 0
