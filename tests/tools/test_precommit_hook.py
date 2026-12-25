"""Tests for tools/git/pre-commit and its installer, run against throwaway git repositories.

Written from docs/design/pre-commit-hook.md before the code they test, so they check
the design, not the implementation.
"""

from __future__ import annotations

import os
import pathlib
import shutil
import subprocess
import sys

import pytest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / "tools" / "import"))

import csf_to_fluent
import rules_from_ini
import sequences_from_art
from csf import CsfTable

REPO_ROOT = pathlib.Path(__file__).resolve().parents[2]
GIT_TOOLS = REPO_ROOT / "tools" / "git"
GIT_TOOL_FILES = ("pre-commit", "hook-launcher", "install-hooks.sh")
ALLOWED_SHP = "mods/ra2/bits/ammopips.shp"
# An absolute path, so the tests never pick up a stray git from the working directory.
GIT = shutil.which("git") or "/usr/bin/git"
# The developer's own git config (a global core.hooksPath, say) must not change results.
ENV = {**os.environ, "GIT_CONFIG_GLOBAL": os.devnull, "GIT_CONFIG_NOSYSTEM": "1"}
# The original game's kinds of files. .gitignore keeps `git add .` from picking them up, and the hook stops
# what was added all the same.
GAME_FILES = [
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
    "rulesmd.ini",
    "a.mmx",
    "a.yro",
    "a.tem",
    "a.sno",
    "a.urb",
    "a.ubn",
    "a.des",
    "a.lun",
]
# What the game's files end up in, wherever it lies, which both hold back in the same way.
DATA_ANYWHERE = [
    "mods/yr/rules/imported/values.yaml",
    "mods/yr/fluent/imported/game.ftl",
    "mods/yr/rules/Imported/values.yaml",
    "staging/mods/yr/imported/values.yaml",
    "staging/mods/yr/rules/imported/values.yaml",
    "imported/values.yaml",
    "backup/yr/rules/imported/values.yaml",
    "mods/yr copy/uibits/imported/flags.png",
    "other-mods/yr/rules/imported/values.yaml",
    "mods/yr/rules/imported",
    "mods/yr/rules/imported copy/values.yaml",
    "backup/yr/uibits/Imported 2/flags.png",
    "mods/yr/rules/imported.bak/values.yaml",
    "YR Remaster.app/Contents/Info.plist",
    "packaging/macos/build/YR Remaster.App/Contents/Resources/VERSION",
    "packaging/macos/YR Remaster.dmg",
    "YR Remaster.app.zip",
    "backup/mods.ZIP",
    "packaging/macos/YR Remaster.pkg",
    "packaging/windows/YRRemaster-x64.Exe",
    "packaging/linux/YRRemaster-x86_64.AppImage",
    "backup/mods.tar",
    "backup/mods.tar.gz",
    "backup/mods.TGZ",
    "backup/mods.tar.bz2",
    "backup/mods.tar.XZ",
    "backup/mods.7Z",
    "backup/mods.rar",
    "backup/discs.iso",
    "platform/ios/YR Remaster.ipa",
]
# Names that look like those, and that neither may stop.
LOOKALIKES = [
    "mods/yr/maps/test/mind-control/map.yaml",
    "mods/yr/maps/menu/base/map.bin",
    "mods/yr/maps/campaign/README.md",
    "mods/ra2/maps/imported-looking-name/map.yaml",
    "docs/mixing-notes.md",
    "tools/import/mix_reader.py",
    "mods/yr/imported_rules_notes.md",
    "docs/reimported/notes.md",
    "staging/mods/yr/maps/test/mind-control/map.yaml",
    "other-mods/yr/maps/arena/map.yaml",
    "platform/macos/package-app.sh",
    "docs/mac.app.md",
    "docs/zip.md",
    "docs/imported.md",
    "docs/imported values.md",
]
# What the importers begin their text files with.
IMPORTED_TEXTS = [
    csf_to_fluent.to_fluent(CsfTable(3, 0, ()))[0],
    rules_from_ini.HEADER,
    sequences_from_art.HEADER,
]


def _git(repo: pathlib.Path, *args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run([GIT, "-C", str(repo), *args], check=True, capture_output=True, text=True, env=ENV)


def _git_status(repo: pathlib.Path, *args: str) -> subprocess.CompletedProcess[str]:
    """Like _git, but returns failures instead of raising."""
    return subprocess.run([GIT, "-C", str(repo), *args], capture_output=True, text=True, check=False, env=ENV)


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
        env=ENV,
    )


def _install(repo: pathlib.Path) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [str(repo / "tools" / "git" / "install-hooks.sh")],
        cwd=repo,
        capture_output=True,
        text=True,
        check=False,
        env=ENV,
    )


@pytest.fixture
def repo(tmp_path: pathlib.Path) -> pathlib.Path:
    """A git repo holding the hook, an allowlist with one entry, and that allowlisted file."""
    _git(tmp_path, "init", "-q")
    _git(tmp_path, "config", "user.email", "test@example.invalid")
    _git(tmp_path, "config", "user.name", "Test")
    hook_dir = tmp_path / "tools" / "git"
    hook_dir.mkdir(parents=True)
    for name in GIT_TOOL_FILES:
        shutil.copy2(GIT_TOOLS / name, hook_dir / name)
    (hook_dir / "allowlist.txt").write_text(f"# comment line\n\n{ALLOWED_SHP}\n", encoding="utf-8")
    _write(tmp_path, ALLOWED_SHP)
    _write(tmp_path, "README.md", b"readme\n")
    _git(tmp_path, "add", "-A")
    _git(tmp_path, "commit", "-q", "--no-verify", "-m", "base")
    return tmp_path


def test_clean_commit_passes(repo: pathlib.Path) -> None:
    _write(repo, "mods/yr/rules/infantry.yaml", b"TSOLDIER:\n")
    _git(repo, "add", "-A")
    result = _run_hook(repo)
    assert result.returncode == 0, result.stderr


def test_nothing_staged_passes(repo: pathlib.Path) -> None:
    assert _run_hook(repo).returncode == 0


@pytest.mark.parametrize("rel", GAME_FILES)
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
        "mods/yr/maps/campaign/all01/map.yaml",
        "mods/yr/maps/campaign/all01/README.md",
        "mods/yr/maps/menus/base/map.yaml",
        "GENERATED/art.png",
        "Engine/bin/x.txt",
        "mods/YR/maps/campaign/a.yaml",
        "staging/mods/yr/maps/campaign/all01/map.yaml",
        *DATA_ANYWHERE,
    ],
)
def test_data_folders_and_packages_are_blocked(repo: pathlib.Path, rel: str) -> None:
    _write(repo, rel)
    _git(repo, "add", "-f", rel)
    result = _run_hook(repo)
    assert result.returncode == 1
    assert rel in result.stderr


@pytest.mark.parametrize("rel", LOOKALIKES)
def test_lookalike_paths_pass(repo: pathlib.Path, rel: str) -> None:
    _write(repo, rel)
    _git(repo, "add", "-f", rel)
    result = _run_hook(repo)
    assert result.returncode == 0, result.stderr


@pytest.mark.parametrize(
    ("rel", "ignored"),
    [*((rel, True) for rel in [*GAME_FILES, *DATA_ANYWHERE]), *((rel, False) for rel in LOOKALIKES)],
)
def test_git_ignores_data_wherever_it_lies(repo: pathlib.Path, rel: str, ignored: bool) -> None:
    """The hook is the second line of defence: a plain `git add .` doesn't pick these up either."""
    shutil.copy2(REPO_ROOT / ".gitignore", repo)
    # Git itself ignores case on a Mac, but not in CI or in a clone made elsewhere, so the patterns must.
    _git(repo, "config", "core.ignoreCase", "false")
    assert _git_status(repo, "check-ignore", "--quiet", rel).returncode == (0 if ignored else 1)


@pytest.mark.parametrize("text", IMPORTED_TEXTS, ids=["texts", "values", "sequences"])
@pytest.mark.parametrize("rel", ["mods/yr/rules/imported-old/values.yaml", "notes\n1/values.txt"])
def test_an_importers_text_is_blocked_by_any_name(repo: pathlib.Path, text: str, rel: str) -> None:
    """Its first line says what wrote it, in what is staged: the file may have changed since."""
    _write(repo, rel, text.encode() + b"MTNK:\n\tValued:\n")
    _write(repo, "notes.md", b"nothing imported\n")
    _git(repo, "add", rel, "notes.md")
    _write(repo, rel, b"nothing imported\n")
    result = _run_hook(repo)
    assert result.returncode == 1
    assert f"{rel}  (written by an importer)" in result.stderr
    assert "notes.md" not in result.stderr


def test_an_importers_text_is_found_in_what_git_takes_for_binary(repo: pathlib.Path) -> None:
    """A NUL is enough for that. Nor may it hide the file that git names next."""
    header = rules_from_ini.HEADER.encode()
    _write(repo, "a.yaml", header.replace(b"\n", b"\0\n"))
    _write(repo, "b.yaml", header)
    _git(repo, "add", "a.yaml", "b.yaml")
    result = _run_hook(repo)
    assert result.returncode == 1
    for rel in ("a.yaml", "b.yaml"):
        assert f"{rel}  (written by an importer)" in result.stderr


def test_a_file_that_quotes_an_importers_first_line_passes(repo: pathlib.Path) -> None:
    """Within its own first line, or further down."""
    quoted = rules_from_ini.HEADER.encode()
    _write(repo, "docs/importers.md", b"The values begin with " + quoted + quoted)
    _git(repo, "add", "docs/importers.md")
    result = _run_hook(repo)
    assert result.returncode == 0, result.stderr


@pytest.mark.parametrize(
    ("setting", "value"),
    [("color.grep", "always"), ("grep.patternType", "fixed"), ("grep.column", "true")],
)
def test_the_users_own_search_settings_hide_nothing(repo: pathlib.Path, setting: str, value: str) -> None:
    _git(repo, "config", setting, value)
    _write(repo, "values.yaml", rules_from_ini.HEADER.encode())
    _git(repo, "add", "values.yaml")
    assert _run_hook(repo).returncode == 1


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


def test_all_mode_looks_into_tracked_files(repo: pathlib.Path) -> None:
    _write(repo, "values.yaml", rules_from_ini.HEADER.encode())
    _git(repo, "add", "values.yaml")
    _git(repo, "commit", "-q", "--no-verify", "-m", "slipped in")
    assert _run_hook(repo).returncode == 0
    result = _run_hook(repo, "--all")
    assert result.returncode == 1
    assert "values.yaml" in result.stderr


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


@pytest.mark.parametrize("args", [(), ("--all",)])
def test_git_failure_fails_closed(repo: pathlib.Path, args: tuple[str, ...]) -> None:
    """If git can't list the paths, the hook must block rather than wave the commit through."""
    (repo / ".git" / "index").write_bytes(b"not an index")
    assert _run_hook(repo, *args).returncode != 0


def test_search_failure_fails_closed(repo: pathlib.Path, tmp_path_factory: pytest.TempPathFactory) -> None:
    """The same when git lists the paths and can't look into the files."""
    tools = tmp_path_factory.mktemp("tools")
    _write(tools, "git", f'#!/bin/sh\n[ "$1" != grep ] || exit 128\nexec "{GIT}" "$@"\n'.encode())
    (tools / "git").chmod(0o755)
    hook = [str(repo / "tools" / "git" / "pre-commit")]
    env = {**ENV, "PATH": f"{tools}{os.pathsep}{ENV['PATH']}"}
    assert subprocess.run(hook, cwd=repo, env=env, check=False, capture_output=True).returncode == 2


@pytest.mark.parametrize(
    "name", ["engine", "generated", "build", "mods/yr/rules/imported", "YR Remaster.app"]
)
def test_data_folder_name_itself_is_blocked(repo: pathlib.Path, name: str) -> None:
    """A gitlink or symlink called exactly like a data folder is as bad as the folder."""
    head = _git(repo, "rev-parse", "HEAD").stdout.strip()
    _git(repo, "update-index", "--add", "--cacheinfo", f"160000,{head},{name}")
    result = _run_hook(repo)
    assert result.returncode == 1
    assert name in result.stderr


def test_type_change_is_checked(repo: pathlib.Path) -> None:
    """A tracked file replaced by a symlink (status T) is still checked."""
    _write(repo, "notes.mix.txt")
    _git(repo, "add", "notes.mix.txt")
    _git(repo, "commit", "-q", "--no-verify", "-m", "notes")
    _git(repo, "mv", "notes.mix.txt", "notes.mix")
    _git(repo, "commit", "-q", "--no-verify", "-m", "renamed")
    (repo / "notes.mix").unlink()
    (repo / "notes.mix").symlink_to("README.md")
    _git(repo, "add", "notes.mix")
    assert _run_hook(repo).returncode == 1


# --------------------------------------------------------------------------- installer


def _hooks_dir(repo: pathlib.Path) -> pathlib.Path:
    return repo / ".git" / "hooks"


def test_install_puts_launchers_in_place(repo: pathlib.Path) -> None:
    result = _install(repo)
    assert result.returncode == 0, result.stderr
    for name in ("pre-commit", "pre-merge-commit"):
        hook = _hooks_dir(repo) / name
        assert hook.is_file()
        assert not hook.is_symlink()
        assert os.access(hook, os.X_OK)


def test_install_is_idempotent(repo: pathlib.Path) -> None:
    assert _install(repo).returncode == 0
    assert _install(repo).returncode == 0


def test_install_replaces_an_old_symlink_to_our_hook(repo: pathlib.Path) -> None:
    hooks = _hooks_dir(repo)
    hooks.mkdir(exist_ok=True)
    (hooks / "pre-commit").symlink_to(repo / "tools" / "git" / "pre-commit")
    assert _install(repo).returncode == 0
    assert not (hooks / "pre-commit").is_symlink()


def test_install_refuses_a_foreign_hook(repo: pathlib.Path) -> None:
    hooks = _hooks_dir(repo)
    hooks.mkdir(exist_ok=True)
    foreign = hooks / "pre-merge-commit"
    foreign.write_text("#!/bin/sh\necho someone else's hook\n", encoding="utf-8")
    result = _install(repo)
    assert result.returncode != 0
    assert "pre-merge-commit" in result.stderr
    assert "someone else's hook" in foreign.read_text(encoding="utf-8")
    assert not (hooks / "pre-commit").exists(), "nothing is installed when any hook is foreign"


def test_install_refuses_core_hooks_path(repo: pathlib.Path) -> None:
    _git(repo, "config", "core.hooksPath", str(repo / "shared-hooks"))
    result = _install(repo)
    assert result.returncode != 0
    assert "core.hooksPath" in result.stderr
    assert not (repo / "shared-hooks").exists()


def test_installed_hook_blocks_commit(repo: pathlib.Path) -> None:
    assert _install(repo).returncode == 0
    _write(repo, "test.mix")
    _git(repo, "add", "-f", "test.mix")
    result = _git_status(repo, "commit", "-q", "-m", "should fail")
    assert result.returncode != 0
    assert "test.mix" in result.stderr


def test_installed_hook_survives_moving_the_repo(repo: pathlib.Path) -> None:
    assert _install(repo).returncode == 0
    moved = repo.with_name(repo.name + "-moved")
    repo.rename(moved)
    _write(moved, "moved.mix")
    _git(moved, "add", "-f", "moved.mix")
    result = _git_status(moved, "commit", "-q", "-m", "should fail")
    assert result.returncode != 0
    assert "moved.mix" in result.stderr


def test_missing_hook_script_refuses_every_commit(repo: pathlib.Path) -> None:
    assert _install(repo).returncode == 0
    (repo / "tools" / "git" / "pre-commit").unlink()
    _write(repo, "README.md", b"harmless change\n")
    _git(repo, "add", "README.md")
    result = _git_status(repo, "commit", "-q", "-m", "should fail closed")
    assert result.returncode != 0
    assert "pre-commit" in result.stderr


def test_merge_bringing_game_data_is_blocked(repo: pathlib.Path) -> None:
    assert _install(repo).returncode == 0
    base = _git(repo, "rev-parse", "--abbrev-ref", "HEAD").stdout.strip()
    _git(repo, "switch", "-q", "-c", "side")
    _write(repo, "side.mix")
    _git(repo, "add", "-f", "side.mix")
    _git(repo, "commit", "-q", "--no-verify", "-m", "side data")
    _git(repo, "switch", "-q", base)
    _write(repo, "other.txt", b"diverge\n")
    _git(repo, "add", "other.txt")
    _git(repo, "commit", "-q", "-m", "diverge")
    result = _git_status(repo, "merge", "--no-ff", "--no-edit", "side")
    assert result.returncode != 0
    assert "side.mix" in result.stderr


def test_install_refuses_empty_core_hooks_path(repo: pathlib.Path) -> None:
    """An empty core.hooksPath still stops git from running .git/hooks."""
    _git(repo, "config", "core.hooksPath", "")
    result = _install(repo)
    assert result.returncode != 0
    assert "core.hooksPath" in result.stderr
