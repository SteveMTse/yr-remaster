"""Tests for tools/import/install_content.py against a fake game folder."""

from __future__ import annotations

import hashlib
import json
import os
import pathlib
import shutil
import sys
from dataclasses import dataclass
from typing import Any

import pytest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / "tools" / "import"))

import install_content as ic
from content_spec import ContentFile, IdFile, Release

MOD_ID = "testmod"

# Destination name -> (name in the source folder, size in bytes).
SOURCE_FILES: dict[str, tuple[str, int]] = {
    "base.mix": ("base.mix", 3072),
    "lang.mix": ("lang.mix", 4096),
    "theme.mix": ("THEME.MIX", 5120),
}

CONTENT_MOD_ID = f"{MOD_ID}-content"

# Every release key the tests define; both packages list them all, so any identified release may install.
RELEASE_KEYS = ("testmod", "known", "first", "second", "other", "disc")

# The game mod defers its content to the content-installer mod (release-20250330 layout).
GAME_MOD_YAML = f"FileSystem: ContentInstallerFileSystem\n\tContentInstallerMod: {CONTENT_MOD_ID}\n"

# The content mod's definitions; `testmod|installer/...` resolves to mods/testmod/ through the alias.
MOD_YAML = """\
FileSystem: DefaultFileSystem
	Packages:
		$testmod: testmod
ModContent:
	Mod: testmod
	Packages:
		ContentPackage@base:
			Identifier: base
			TestFiles: ^SupportDir|Content/testmod/base.mix, ^SupportDir|Content/testmod/lang.mix
			Required: true
			Sources: SOURCES
		ContentPackage@music:
			Identifier: music
			TestFiles: ^SupportDir|Content/testmod/theme.mix
			Sources: SOURCES
	Sources:
		testmod|installer/src.yaml
""".replace("SOURCES", ", ".join(RELEASE_KEYS))

INSTALLER_YAML = """\
testmod: Test source
	Install:
		ContentPackage:
			Name: base
			Actions:
				Copy: .
					^SupportDir|Content/testmod/base.mix: base.mix
					^SupportDir|Content/testmod/lang.mix: lang.mix
		ContentPackage:
			Name: music
			Actions:
				Copy: .
					^SupportDir|Content/testmod/theme.mix: theme.mix
"""


def make_source(path: pathlib.Path) -> pathlib.Path:
    """Create a fake game folder holding every archive the mod wants."""
    path.mkdir(parents=True, exist_ok=True)
    for source_name, size in SOURCE_FILES.values():
        (path / source_name).write_bytes(os.urandom(size))
    return path


def manifest_data(env: Env) -> dict[str, Any]:
    data: dict[str, Any] = json.loads(env.manifest.read_text(encoding="utf-8"))
    return data


def entry_of(data: dict[str, Any]) -> dict[str, Any]:
    entry: dict[str, Any] = data["mods"][MOD_ID]
    return entry


def files_by_name(entry: dict[str, Any]) -> dict[str, dict[str, Any]]:
    return {file["name"]: file for file in entry["files"]}


def status_of(out: str, name: str) -> str:
    """The status printed on the one output line that reports on `name`."""
    matches = [line for line in out.splitlines() if line.split("  (")[0].rstrip().endswith(f" {name}")]
    assert len(matches) == 1, f"expected one line for {name}, got {matches}"
    return matches[0].split("  (")[0].rstrip().removesuffix(name).strip()


def all_files(folder: pathlib.Path) -> list[str]:
    """Every entry under `folder`, hidden ones included, relative to it."""
    return sorted(str(path.relative_to(folder)) for path in folder.rglob("*"))


@dataclass(frozen=True)
class Env:
    """The paths one test run works with."""

    mods_dir: pathlib.Path
    source_dir: pathlib.Path
    content_dir: pathlib.Path
    manifest: pathlib.Path

    def args(self, *extra: str) -> list[str]:
        return [
            "--mod",
            MOD_ID,
            "--mods-dir",
            str(self.mods_dir),
            "--content-dir",
            str(self.content_dir),
            "--manifest",
            str(self.manifest),
            *extra,
        ]

    def run(self, *extra: str) -> int:
        """Run main() with --source pointing at the fake game folder."""
        return ic.main([*self.args(), "--source", str(self.source_dir), *extra])


@pytest.fixture
def env(tmp_path: pathlib.Path, monkeypatch: pytest.MonkeyPatch) -> Env:
    monkeypatch.delenv("YR_ORIGINAL_DIR", raising=False)
    repo = tmp_path / "repo"
    repo.mkdir()
    monkeypatch.setattr(ic, "REPO_ROOT", repo)

    mods_dir = tmp_path / "mods"
    mod_dir = mods_dir / MOD_ID
    (mod_dir / "installer").mkdir(parents=True)
    (mod_dir / "mod.yaml").write_text(GAME_MOD_YAML, encoding="utf-8")
    (mods_dir / CONTENT_MOD_ID).mkdir()
    (mods_dir / CONTENT_MOD_ID / "mod.yaml").write_text(MOD_YAML, encoding="utf-8")
    (mod_dir / "installer" / "src.yaml").write_text(INSTALLER_YAML, encoding="utf-8")

    return Env(
        mods_dir=mods_dir,
        source_dir=make_source(tmp_path / "games"),
        content_dir=tmp_path / "content",
        manifest=tmp_path / "manifest.json",
    )


def test_install_copies_all_three(env: Env, capsys: pytest.CaptureFixture[str]) -> None:
    assert env.run() == ic.EXIT_OK

    out = capsys.readouterr().out
    for name in SOURCE_FILES:
        assert status_of(out, name) == "copied"
    for name, (source_name, _) in SOURCE_FILES.items():
        assert (env.content_dir / name).read_bytes() == (env.source_dir / source_name).read_bytes()


def test_manifest_after_install(env: Env) -> None:
    env.run()

    text = env.manifest.read_text(encoding="utf-8")
    data = json.loads(text)
    assert data["version"] == 1
    entry = entry_of(data)
    assert pathlib.Path(entry["source"]).resolve() == env.source_dir.resolve()
    assert pathlib.Path(entry["content_dir"]).resolve() == env.content_dir.resolve()

    expected = {
        "base.mix": ("base.mix", "base", True),
        "lang.mix": ("lang.mix", "base", True),
        "theme.mix": ("THEME.MIX", "music", False),
    }
    assert [file["name"] for file in entry["files"]] == sorted(SOURCE_FILES)
    files = files_by_name(entry)
    for name, (source_name, package, required) in expected.items():
        file = files[name]
        assert file["source_name"] == source_name
        assert file["package"] == package
        assert file["required"] is required
        installed = env.content_dir / name
        assert file["size"] == installed.stat().st_size
        assert file["sha256"] == hashlib.sha256(installed.read_bytes()).hexdigest()

    assert text.endswith("\n") and not text.endswith("\n\n")
    assert '\n  "mods": {' in text
    assert text.index('"version"') > text.index('"mods"')


def test_second_run_is_up_to_date(env: Env, capsys: pytest.CaptureFixture[str]) -> None:
    assert env.run() == ic.EXIT_OK
    first = env.manifest.read_bytes()
    capsys.readouterr()

    assert env.run() == ic.EXIT_OK
    out = capsys.readouterr().out
    for name in SOURCE_FILES:
        assert status_of(out, name) == "up-to-date"
    assert env.manifest.read_bytes() == first


def test_corrupted_destination_is_copied_again(env: Env, capsys: pytest.CaptureFixture[str]) -> None:
    env.run()

    original = (env.source_dir / "lang.mix").read_bytes()
    dest = env.content_dir / "lang.mix"
    assert len(original) == dest.stat().st_size
    dest.write_bytes(bytes(byte ^ 0xFF for byte in original))
    capsys.readouterr()

    assert env.run() == ic.EXIT_OK
    assert status_of(capsys.readouterr().out, "lang.mix") == "copied"
    assert dest.read_bytes() == original


def test_source_is_untouched(env: Env) -> None:
    def snapshot() -> dict[str, tuple[bytes, int, int]]:
        return {
            p.name: (p.read_bytes(), p.stat().st_mtime_ns, p.stat().st_mode)
            for p in sorted(env.source_dir.iterdir())
        }

    before = snapshot()
    env.run()
    assert snapshot() == before


def test_installed_files_get_normal_permissions(env: Env) -> None:
    """The private temp file's 0600 mode must not stick to the installed archive."""
    env.run()
    reference = env.content_dir / "reference"
    reference.write_bytes(b"")
    expected = reference.stat().st_mode & 0o777
    for name in SOURCE_FILES:
        assert (env.content_dir / name).stat().st_mode & 0o777 == expected


def test_no_temporary_files_left_behind(env: Env) -> None:
    env.run()
    (env.content_dir / "base.mix").write_bytes(b"stale")
    env.run()
    assert all_files(env.content_dir) == sorted(SOURCE_FILES)


def test_missing_required_source_file_stops_before_copying(
    env: Env, capsys: pytest.CaptureFixture[str]
) -> None:
    (env.source_dir / "lang.mix").unlink()

    assert env.run() == ic.EXIT_MISMATCH
    captured = capsys.readouterr()
    assert status_of(captured.out, "lang.mix") == "missing"
    # Files that are there must not be reported missing: the list tells Wenbo what to look for.
    assert status_of(captured.out, "base.mix") == "found"
    assert status_of(captured.out, "theme.mix") == "found"
    assert "nothing was copied" in captured.err
    assert not env.content_dir.exists()
    assert not env.manifest.exists()


def test_two_missing_required_files_are_both_named(env: Env, capsys: pytest.CaptureFixture[str]) -> None:
    (env.source_dir / "base.mix").unlink()
    (env.source_dir / "lang.mix").unlink()

    assert env.run() == ic.EXIT_MISMATCH
    out = capsys.readouterr().out
    assert status_of(out, "base.mix") == "missing"
    assert status_of(out, "lang.mix") == "missing"


def test_missing_optional_source_file(env: Env, capsys: pytest.CaptureFixture[str]) -> None:
    (env.source_dir / "THEME.MIX").unlink()

    assert env.run() == ic.EXIT_OK
    assert status_of(capsys.readouterr().out, "theme.mix") == "missing (optional)"
    files = files_by_name(entry_of(manifest_data(env)))
    assert sorted(files) == ["base.mix", "lang.mix"]
    for name in ("base.mix", "lang.mix"):
        assert (env.content_dir / name).read_bytes() == (env.source_dir / name).read_bytes()


def test_dry_run_writes_nothing(env: Env, capsys: pytest.CaptureFixture[str]) -> None:
    assert env.run("--dry-run") == ic.EXIT_OK

    out = capsys.readouterr().out
    for name in SOURCE_FILES:
        assert status_of(out, name) == "would copy"
    assert not env.content_dir.exists()
    assert not env.manifest.exists()


def case_insensitive(folder: pathlib.Path) -> bool:
    """Whether `folder`'s file system ignores letter case (APFS by default, not ext4)."""
    probe = folder / "case-probe"
    probe.write_bytes(b"")
    try:
        return (folder / "CASE-PROBE").exists()
    finally:
        probe.unlink()


@pytest.mark.parametrize(
    "kind",
    [
        "same-folder",
        "same-folder-by-case",
        "content-inside-source",
        "content-inside-source-by-case",
        "content-inside-source-by-symlink",
        "source-inside-content",
        "source-in-repo",
        "source-in-repo-by-symlink",
        "content-in-repo",
    ],
)
def test_unsafe_folder_layouts_exit_usage(env: Env, kind: str, tmp_path: pathlib.Path) -> None:
    """Folders are compared by identity, so letter case and symlinks can't sneak past the guard."""
    if kind.endswith("-by-case") and not case_insensitive(tmp_path):
        pytest.skip("the file system is case-sensitive, so the case variant is a different folder")
    source = env.source_dir
    content = env.content_dir
    swapped = env.source_dir.with_name(env.source_dir.name.swapcase())
    if kind == "same-folder":
        content = source
    elif kind == "same-folder-by-case":
        content = swapped
    elif kind == "content-inside-source":
        content = source / "inner"
        content.mkdir()
    elif kind == "content-inside-source-by-case":
        content = swapped / "inner"
    elif kind == "content-inside-source-by-symlink":
        alias = tmp_path / "alias"
        alias.symlink_to(source)
        content = alias / "inner"
    elif kind == "source-inside-content":
        content = tmp_path / "outer"
        source = make_source(content / "games")
    elif kind == "source-in-repo":
        source = make_source(ic.REPO_ROOT / "games")
    elif kind == "source-in-repo-by-symlink":
        make_source(ic.REPO_ROOT / "games")
        source = tmp_path / "games-link"
        source.symlink_to(ic.REPO_ROOT / "games")
    else:
        assert kind == "content-in-repo"
        content = ic.REPO_ROOT / "content"

    before = sorted(p.name for p in content.iterdir()) if content.exists() else []
    source_before = sorted(p.name for p in env.source_dir.iterdir())
    code = ic.main(
        [
            "--mod",
            MOD_ID,
            "--mods-dir",
            str(env.mods_dir),
            "--content-dir",
            str(content),
            "--manifest",
            str(env.manifest),
            "--source",
            str(source),
        ]
    )

    assert code == ic.EXIT_USAGE
    after = sorted(p.name for p in content.iterdir()) if content.exists() else []
    assert after == before
    assert not env.manifest.exists()
    assert sorted(p.name for p in env.source_dir.iterdir()) == source_before


@pytest.mark.parametrize("folder", ["build", "generated"])
def test_content_dir_in_the_repos_ignored_folders_is_allowed(env: Env, folder: str) -> None:
    content = ic.REPO_ROOT / folder / "content"
    code = ic.main([*env.args(), "--content-dir", str(content), "--source", str(env.source_dir)])
    assert code == ic.EXIT_OK
    assert sorted(p.name for p in content.iterdir()) == sorted(SOURCE_FILES)


def test_source_is_required_without_the_env_var(env: Env, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("YR_ORIGINAL_DIR", raising=False)
    assert ic.main(env.args()) == ic.EXIT_USAGE


def test_source_that_is_not_a_folder_exits_usage(env: Env) -> None:
    not_a_folder = env.source_dir / "base.mix"
    assert ic.main([*env.args(), "--source", str(not_a_folder)]) == ic.EXIT_USAGE
    assert not env.content_dir.exists()


def test_yr_original_dir_is_the_default_source(env: Env, monkeypatch: pytest.MonkeyPatch) -> None:
    home = env.source_dir.parent
    monkeypatch.setenv("HOME", str(home))
    monkeypatch.setenv("YR_ORIGINAL_DIR", "~/" + env.source_dir.name)

    assert ic.main(env.args()) == ic.EXIT_OK
    for name, (source_name, _) in SOURCE_FILES.items():
        assert (env.content_dir / name).read_bytes() == (env.source_dir / source_name).read_bytes()


def test_ambiguous_source_names_exit_usage(env: Env, tmp_path: pathlib.Path) -> None:
    probe = tmp_path / "probe"
    probe.write_bytes(b"x")
    if (tmp_path / "PROBE").exists():
        pytest.skip("the file system is case-insensitive")

    (env.source_dir / "BASE.MIX").write_bytes(os.urandom(1024))
    assert env.run() == ic.EXIT_USAGE
    assert not env.content_dir.exists()


def test_find_source_rejects_names_that_differ_only_in_case(
    tmp_path: pathlib.Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Runs on case-insensitive file systems too: the listing is faked, the files are real."""
    lower = tmp_path / "a" / "base.mix"
    upper = tmp_path / "b" / "BASE.MIX"
    for path in (lower, upper):
        path.parent.mkdir()
        path.write_bytes(b"data")
    source = tmp_path / "games"
    source.mkdir()
    real_iterdir = pathlib.Path.iterdir

    def fake_iterdir(self: pathlib.Path) -> Any:
        return iter([lower, upper]) if self == source else real_iterdir(self)

    monkeypatch.setattr(pathlib.Path, "iterdir", fake_iterdir)
    with pytest.raises(ic.InstallError, match=r"BASE\.MIX"):
        ic.find_source(source, "base.mix")


def test_find_source_ignores_directories_and_missing_names(tmp_path: pathlib.Path) -> None:
    source = tmp_path / "games"
    source.mkdir()
    (source / "base.mix").write_bytes(b"data")
    (source / "lang").mkdir()
    (source / "theme.mix").symlink_to(source / "base.mix")

    found = ic.find_source(source, "BASE.MIX")
    assert found is not None and found.name == "base.mix"
    assert found.read_bytes() == b"data"
    assert ic.find_source(source, "LANG") is None
    assert ic.find_source(source, "theme.mix") is None


def test_sha256_file_matches_hashlib_for_a_large_file(tmp_path: pathlib.Path) -> None:
    data = os.urandom(3 * 1024 * 1024)
    path = tmp_path / "big.bin"
    path.write_bytes(data)
    assert ic.sha256_file(path) == hashlib.sha256(data).hexdigest()


def test_install_with_a_spec_reports_the_result(env: Env) -> None:
    results = ic.install(
        [ContentFile(name="base.mix", package="base", required=True)],
        env.source_dir,
        env.content_dir,
    )

    assert [(r.file.name, r.status) for r in results] == [("base.mix", "copied")]
    source = (env.source_dir / "base.mix").read_bytes()
    assert results[0].size == len(source)
    assert results[0].sha256 == hashlib.sha256(source).hexdigest()
    assert (env.content_dir / "base.mix").read_bytes() == source


def test_verify_after_install_writes_nothing(env: Env, capsys: pytest.CaptureFixture[str]) -> None:
    env.run()
    before = (env.manifest.read_bytes(), env.manifest.stat().st_mtime_ns)
    capsys.readouterr()

    assert env.run("--verify") == ic.EXIT_OK
    out = capsys.readouterr().out
    for name in SOURCE_FILES:
        assert status_of(out, name) == "ok"
    assert (env.manifest.read_bytes(), env.manifest.stat().st_mtime_ns) == before


def test_verify_reports_a_mismatch(env: Env, capsys: pytest.CaptureFixture[str]) -> None:
    env.run()

    dest = env.content_dir / "base.mix"
    data = bytearray(dest.read_bytes())
    data[0] ^= 0xFF
    dest.write_bytes(bytes(data))
    capsys.readouterr()

    assert env.run("--verify") == ic.EXIT_MISMATCH
    assert status_of(capsys.readouterr().out, "base.mix") == "mismatch"


def test_verify_reports_a_missing_required_file(env: Env, capsys: pytest.CaptureFixture[str]) -> None:
    env.run()
    (env.content_dir / "lang.mix").unlink()
    capsys.readouterr()

    assert env.run("--verify") == ic.EXIT_MISMATCH
    assert status_of(capsys.readouterr().out, "lang.mix") == "missing"


def test_verify_accepts_an_absent_optional_file(env: Env, capsys: pytest.CaptureFixture[str]) -> None:
    (env.source_dir / "THEME.MIX").unlink()
    env.run()
    assert not (env.content_dir / "theme.mix").exists()
    capsys.readouterr()

    assert env.run("--verify") == ic.EXIT_OK
    assert status_of(capsys.readouterr().out, "theme.mix") == "absent (optional)"


def test_verify_flags_files_the_manifest_does_not_vouch_for(env: Env) -> None:
    """An unrecorded file is a mismatch; a recorded optional file that vanished is missing."""
    content = env.content_dir
    content.mkdir()
    (content / "base.mix").write_bytes(b"unrecorded")
    spec = [
        ContentFile(name="base.mix", package="base", required=True),
        ContentFile(name="theme.mix", package="music", required=False),
    ]
    theme = {
        "name": "theme.mix",
        "source_name": "THEME.MIX",
        "package": "music",
        "required": False,
        "size": 1,
        "sha256": hashlib.sha256(b"x").hexdigest(),
    }
    entry = {"source": str(env.source_dir), "content_dir": str(content), "files": [theme]}

    results = ic.verify(spec, content, entry)
    assert [(r.file.name, r.status) for r in results] == [("base.mix", "mismatch"), ("theme.mix", "missing")]


def test_verify_without_a_manifest_entry_is_a_usage_error(env: Env) -> None:
    env.run()
    data = manifest_data(env)
    del data["mods"][MOD_ID]
    env.manifest.write_text(json.dumps(data, indent=2, sort_keys=True) + "\n", encoding="utf-8")

    assert env.run("--verify") == ic.EXIT_USAGE


def test_verify_without_a_manifest_file_is_a_usage_error(env: Env) -> None:
    env.run()
    env.manifest.unlink()
    assert env.run("--verify") == ic.EXIT_USAGE


@pytest.mark.parametrize("flag", [(), ("--verify",)])
@pytest.mark.parametrize(
    "text",
    [
        "[]\n",
        "{not json\n",
        '{"version": 1, "mods": {"testmod": {"files": [{"size": 1}]}}}\n',
        '{"version": 1, "mods": {"testmod": {"files": "base.mix"}}}\n',
    ],
)
def test_malformed_manifest_exits_usage(
    env: Env, flag: tuple[str, ...], text: str, capsys: pytest.CaptureFixture[str]
) -> None:
    env.manifest.write_text(text, encoding="utf-8")
    assert env.run(*flag) == ic.EXIT_USAGE
    assert env.manifest.read_text(encoding="utf-8") == text
    assert "manifest" in capsys.readouterr().err
    # A bad manifest is caught before anything is copied, not after.
    assert not env.content_dir.exists()


@pytest.mark.parametrize("version", [None, 2, "1"])
def test_manifest_with_another_version_exits_usage(env: Env, version: object) -> None:
    data: dict[str, Any] = {"mods": {}}
    if version is not None:
        data["version"] = version
    text = json.dumps(data) + "\n"
    env.manifest.write_text(text, encoding="utf-8")
    assert env.run() == ic.EXIT_USAGE
    assert env.manifest.read_text(encoding="utf-8") == text
    assert not env.content_dir.exists()


def test_manifest_records_resolved_folders(env: Env, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.chdir(env.content_dir.parent)
    relative = env.content_dir.name
    assert ic.main([*env.args(), "--content-dir", relative, "--source", str(env.source_dir)]) == ic.EXIT_OK
    entry = entry_of(manifest_data(env))
    assert entry["content_dir"] == str(env.content_dir.resolve())
    assert entry["source"] == str(env.source_dir.resolve())


def test_manifest_gets_normal_permissions(env: Env) -> None:
    env.run()
    reference = env.manifest.with_name("reference")
    reference.write_bytes(b"")
    assert env.manifest.stat().st_mode & 0o777 == reference.stat().st_mode & 0o777


def test_empty_file_list_is_an_error(env: Env, capsys: pytest.CaptureFixture[str]) -> None:
    """A mod with ModContent but no files is far more likely a parsing regression than real."""
    (env.mods_dir / CONTENT_MOD_ID / "mod.yaml").write_text(
        f"ModContent:\n\tMod: {MOD_ID}\n", encoding="utf-8"
    )
    assert env.run() == ic.EXIT_USAGE
    assert "no content files" in capsys.readouterr().err


def test_nested_destination_cannot_escape_through_a_symlink(tmp_path: pathlib.Path) -> None:
    source = make_source(tmp_path / "games")
    content = tmp_path / "content"
    content.mkdir()
    outside = tmp_path / "outside"
    outside.mkdir()
    (content / "sub").symlink_to(outside)
    spec = [ContentFile(name="sub/base.mix", package="base", required=True)]

    with pytest.raises(ic.InstallError, match=r"sub/base\.mix"):
        ic.install(spec, source, content)
    assert list(outside.iterdir()) == []


def test_failed_copy_leaves_no_partial_file(
    env: Env, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    def failing_copy(_src: Any, dst: Any) -> None:
        pathlib.Path(dst).write_bytes(b"partial")
        raise OSError("disk full")

    monkeypatch.setattr(shutil, "copyfile", failing_copy)
    assert env.run() == ic.EXIT_USAGE
    assert all_files(env.content_dir) == []
    assert not env.manifest.exists()
    assert "disk full" in capsys.readouterr().err


def test_copy_that_does_not_match_the_source_is_rejected(env: Env, monkeypatch: pytest.MonkeyPatch) -> None:
    """The hash is checked before the rename, so a bad copy never replaces a good file."""
    env.run()
    good = (env.content_dir / "lang.mix").read_bytes()
    (env.source_dir / "lang.mix").write_bytes(os.urandom(len(good)))

    def corrupting_copy(_src: Any, dst: Any) -> None:
        pathlib.Path(dst).write_bytes(b"corrupt")

    monkeypatch.setattr(shutil, "copyfile", corrupting_copy)
    assert env.run() == ic.EXIT_USAGE
    assert (env.content_dir / "lang.mix").read_bytes() == good
    assert all_files(env.content_dir) == sorted(SOURCE_FILES)


def test_verify_needs_no_source(env: Env, monkeypatch: pytest.MonkeyPatch) -> None:
    env.run()
    monkeypatch.delenv("YR_ORIGINAL_DIR", raising=False)
    assert ic.main([*env.args(), "--verify"]) == ic.EXIT_OK


def test_writing_one_mod_keeps_the_other_mods(env: Env) -> None:
    other = {
        "name": "ra2.mix",
        "source_name": "RA2.MIX",
        "package": "base",
        "required": True,
        "size": 7,
        "sha256": hashlib.sha256(b"1234567").hexdigest(),
    }
    entry = {"source": "/games/RA2", "content_dir": "/content/ra2", "files": [other]}
    env.manifest.write_text(
        json.dumps({"version": 1, "mods": {"othermod": entry}}, indent=2) + "\n", encoding="utf-8"
    )

    assert env.run() == ic.EXIT_OK
    mods = manifest_data(env)["mods"]
    assert sorted(mods) == ["othermod", MOD_ID]
    assert mods["othermod"]["files"] == [other]


def test_unreadable_content_definitions_exit_usage(env: Env, capsys: pytest.CaptureFixture[str]) -> None:
    (env.mods_dir / MOD_ID / "mod.yaml").unlink()

    assert env.run() == ic.EXIT_USAGE
    assert not env.content_dir.exists()
    assert "mod.yaml" in capsys.readouterr().err


def test_help_exits_zero(capsys: pytest.CaptureFixture[str]) -> None:
    with pytest.raises(SystemExit) as excinfo:
        ic.main(["--help"])

    assert excinfo.value.code == 0
    out = capsys.readouterr().out
    for option in ("--mod", "--source", "--content-dir", "--mods-dir", "--manifest", "--verify", "--dry-run"):
        assert option in out


# --- release identification ---------------------------------------------------


def sha1(data: bytes) -> str:
    return hashlib.sha1(data, usedforsecurity=False).hexdigest()


def with_releases(env: Env, releases: str) -> None:
    """Prepend IDFiles-only release nodes to the fixture's installer file."""
    installer = env.mods_dir / MOD_ID / "installer" / "src.yaml"
    installer.write_text(releases + installer.read_text(encoding="utf-8"), encoding="utf-8")


def copy_install(folder: str = ".", sources: dict[str, str] | None = None, action: str = "Copy") -> str:
    """An Install node copying each destination from `folder/<source>`, as the Origin release does."""
    sources = sources if sources is not None else {name: name for name in SOURCE_FILES}
    lines = "".join(
        f"\t\t\t\t\t^SupportDir|Content/{MOD_ID}/{dest}: {src}\n" for dest, src in sources.items()
    )
    package = "\tInstall:\n\t\tContentPackage:\n\t\t\tName: base\n\t\t\tActions:\n"
    return f"{package}\t\t\t\t{action}: {folder}\n{lines}"


# Appended to release nodes: copies every fixture file from the top folder.
COPY_INSTALL = copy_install()


def theme_release(env: Env, key: str = "known", digest: str | None = None) -> str:
    """A copying release identified by the fixture's THEME.MIX, named in lower case as installers do."""
    digest = digest or sha1((env.source_dir / "THEME.MIX").read_bytes())
    return f"{key}: A release\n\tIDFiles:\n\t\ttheme.mix: {digest}\n" + COPY_INSTALL


def test_known_release_is_named_and_recorded(env: Env, capsys: pytest.CaptureFixture[str]) -> None:
    with_releases(env, theme_release(env, "other", "0" * 40) + theme_release(env))

    assert env.run() == ic.EXIT_OK
    assert capsys.readouterr().out.splitlines()[0] == "release: known"
    assert entry_of(manifest_data(env))["release"] == "known"


def test_unknown_release_copies_nothing(env: Env, capsys: pytest.CaptureFixture[str]) -> None:
    with_releases(env, theme_release(env, "first", "0" * 40) + theme_release(env, "second", "1" * 40))

    assert env.run() == ic.EXIT_MISMATCH
    assert "is not a release this mod knows (tried first, second)" in capsys.readouterr().err
    assert not env.content_dir.exists()
    assert not env.manifest.exists()


def test_releases_without_id_files_identify_nothing(env: Env) -> None:
    """The fixture's own release has no IDFiles: nothing to check, so the install goes ahead."""
    assert env.run() == ic.EXIT_OK
    assert entry_of(manifest_data(env))["release"] is None


def test_upper_case_hash_in_the_yaml_matches(env: Env) -> None:
    with_releases(env, theme_release(env, digest=sha1((env.source_dir / "THEME.MIX").read_bytes()).upper()))
    assert env.run() == ic.EXIT_OK


def test_id_file_in_a_sub_folder_is_found_ignoring_case(env: Env) -> None:
    data = b"readme text"
    (env.source_dir / "Docs").mkdir()
    (env.source_dir / "Docs" / "README.TXT").write_bytes(data)
    with_releases(env, f"known:\n\tIDFiles:\n\t\tdocs\\.\\readme.txt: {sha1(data)}\n" + COPY_INSTALL)

    assert env.run() == ic.EXIT_OK
    assert entry_of(manifest_data(env))["release"] == "known"


@pytest.mark.parametrize(
    ("offset", "length", "start", "end"),
    [("16", "32", 16, 48), ("16", None, 16, None), (None, "8", 0, 8), ("0", "0", 0, 0)],
)
def test_offset_and_length_hash_part_of_the_file(
    env: Env, offset: str | None, length: str | None, start: int, end: int | None
) -> None:
    data = (env.source_dir / "THEME.MIX").read_bytes()
    entry = f"\t\ttheme.mix: {sha1(data[start:end])}\n"
    if offset is not None:
        entry += f"\t\t\tOffset: {offset}\n"
    if length is not None:
        entry += f"\t\t\tLength: {length}\n"
    with_releases(env, "known:\n\tIDFiles:\n" + entry + COPY_INSTALL)

    assert env.run() == ic.EXIT_OK


def test_id_file_shorter_than_its_range_does_not_match(env: Env) -> None:
    size = SOURCE_FILES["theme.mix"][1]
    data = (env.source_dir / "THEME.MIX").read_bytes()
    with_releases(
        env, f"known:\n\tIDFiles:\n\t\ttheme.mix: {sha1(data[8:])}\n\t\t\tOffset: 8\n\t\t\tLength: {size}\n"
    )
    assert env.run() == ic.EXIT_MISMATCH


def test_missing_id_file_does_not_match(env: Env) -> None:
    with_releases(env, f"known:\n\tIDFiles:\n\t\tnot-there.bin: {'0' * 40}\n")
    assert env.run() == ic.EXIT_MISMATCH


def test_identify_release_skips_releases_without_id_files(env: Env) -> None:
    digest = sha1((env.source_dir / "THEME.MIX").read_bytes())
    releases = [Release("bare", None, ()), Release("known", None, (IdFile("theme.mix", digest, None, None),))]
    found = ic.identify_release(releases, env.source_dir)
    assert found is not None
    assert found.key == "known"
    assert ic.identify_release(releases[:1], env.source_dir) is None


def test_id_path_through_a_file_does_not_match(env: Env) -> None:
    with_releases(env, f"known:\n\tIDFiles:\n\t\ttheme.mix/inner.bin: {'0' * 40}\n")
    assert env.run() == ic.EXIT_MISMATCH


def test_offset_past_the_end_does_not_match(env: Env) -> None:
    size = SOURCE_FILES["theme.mix"][1]
    with_releases(env, f"known:\n\tIDFiles:\n\t\ttheme.mix: {sha1(b'')}\n\t\t\tOffset: {size + 1}\n")
    assert env.run() == ic.EXIT_MISMATCH


def test_failed_manifest_write_keeps_the_old_manifest(env: Env, monkeypatch: pytest.MonkeyPatch) -> None:
    assert env.run() == ic.EXIT_OK
    before = env.manifest.read_text(encoding="utf-8")
    (env.source_dir / "base.mix").write_bytes(b"changed")
    real_replace = pathlib.Path.replace

    def refuse_manifest(self: pathlib.Path, target: pathlib.Path) -> pathlib.Path:
        if pathlib.Path(target) == env.manifest:
            raise OSError("disk full")
        return real_replace(self, target)

    monkeypatch.setattr(pathlib.Path, "replace", refuse_manifest)
    assert env.run() == ic.EXIT_USAGE
    assert env.manifest.read_text(encoding="utf-8") == before
    assert [p.name for p in env.manifest.parent.iterdir() if p.name.endswith(".part")] == []


@pytest.mark.parametrize(
    ("install", "named"),
    [
        (
            "\tInstall:\n\t\tContentPackage:\n\t\t\tActions:\n\t\t\t\tExtractMscab: INSTALL/Game1.CAB\n",
            "ExtractMscab",
        ),
        ("\tInstall:\n\t\textract-iscab: data1.hdr\n", "no actions"),
        ("", "no actions"),
    ],
)
def test_release_that_does_not_copy_is_refused(
    env: Env, install: str, named: str, capsys: pytest.CaptureFixture[str]
) -> None:
    """The tool copies; a disc or First Decade release needs extraction it doesn't do."""
    digest = sha1((env.source_dir / "THEME.MIX").read_bytes())
    with_releases(env, f"disc: A disc\n\tIDFiles:\n\t\ttheme.mix: {digest}\n" + install)

    assert env.run() == ic.EXIT_MISMATCH
    err = capsys.readouterr().err
    assert "release disc" in err
    assert named in err
    assert "only copies" in err
    assert not env.content_dir.exists()


@pytest.mark.parametrize("mod", ["../testmod", "", ".", "a/b"])
def test_mod_id_must_be_a_plain_name(env: Env, mod: str) -> None:
    args = env.args()
    args[args.index("--mod") + 1] = mod
    assert ic.main([*args, "--source", str(env.source_dir)]) == ic.EXIT_USAGE
    assert not env.content_dir.exists()


def test_manifest_inside_the_source_is_refused(env: Env) -> None:
    manifest = env.source_dir / "manifest.json"
    code = ic.main([*env.args(), "--manifest", str(manifest), "--source", str(env.source_dir)])
    assert code == ic.EXIT_USAGE
    assert not manifest.exists()
    assert not env.content_dir.exists()


def test_symlinked_id_file_does_not_identify(env: Env) -> None:
    """find_source ignores symlinks, so identification must too, or a release is named but not copied."""
    real = env.source_dir.parent / "elsewhere.mix"
    (env.source_dir / "THEME.MIX").rename(real)
    (env.source_dir / "THEME.MIX").symlink_to(real)
    with_releases(env, theme_release(env, digest=sha1(real.read_bytes())))

    assert env.run() == ic.EXIT_MISMATCH


def test_verify_defaults_to_the_recorded_content_folder(env: Env, tmp_path: pathlib.Path) -> None:
    elsewhere = tmp_path / "elsewhere"
    assert (
        ic.main([*env.args(), "--content-dir", str(elsewhere), "--source", str(env.source_dir)]) == ic.EXIT_OK
    )
    args = env.args()
    del args[args.index("--content-dir") : args.index("--content-dir") + 2]
    assert ic.main([*args, "--verify"]) == ic.EXIT_OK


def test_install_defaults_to_the_mods_folder_under_the_content_root(
    env: Env, tmp_path: pathlib.Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(ic, "DEFAULT_CONTENT_ROOT", tmp_path / "Content")
    args = env.args()
    del args[args.index("--content-dir") : args.index("--content-dir") + 2]

    assert ic.main([*args, "--source", str(env.source_dir)]) == ic.EXIT_OK
    assert sorted(p.name for p in (tmp_path / "Content" / MOD_ID).iterdir()) == sorted(SOURCE_FILES)
    assert ic.main([*args, "--verify"]) == ic.EXIT_OK


def identified_by_readme(env: Env, install: str) -> None:
    """A release identified by a README that no content file is named after, installing with `install`."""
    (env.source_dir / "README.TXT").write_bytes(b"readme")
    with_releases(env, f"known: A release\n\tIDFiles:\n\t\treadme.txt: {sha1(b'readme')}\n" + install)


@pytest.mark.parametrize("action", ["Copy", "CopyWhole"])
def test_identified_release_copies_from_its_own_folder_and_names(env: Env, action: str) -> None:
    """Both actions read <source>/<their folder>/<entry value>, case-insensitively."""
    data = env.source_dir / "Data" / "Sub"
    data.mkdir(parents=True)
    for dest, (source_name, _) in SOURCE_FILES.items():
        (env.source_dir / source_name).rename(data / f"{dest.upper()}.ORIG")
    sources = {dest: f"{dest}.orig" for dest in SOURCE_FILES}
    identified_by_readme(env, copy_install("data/sub", sources, action))

    assert env.run() == ic.EXIT_OK
    for dest in SOURCE_FILES:
        assert (env.content_dir / dest).read_bytes() == (data / f"{dest.upper()}.ORIG").read_bytes()


def test_file_the_identified_release_does_not_copy_is_missing(
    env: Env, capsys: pytest.CaptureFixture[str]
) -> None:
    """Another release's destination is not looked up in the top folder for this one."""
    identified_by_readme(env, copy_install(sources={"base.mix": "base.mix", "lang.mix": "lang.mix"}))

    assert env.run() == ic.EXIT_OK
    assert status_of(capsys.readouterr().out, "theme.mix") == "missing (optional)"
    assert not (env.content_dir / "theme.mix").exists()


def test_copy_source_that_is_a_symlink_is_missing(env: Env, capsys: pytest.CaptureFixture[str]) -> None:
    real = env.source_dir.parent / "outside.mix"
    (env.source_dir / "lang.mix").rename(real)
    (env.source_dir / "lang.mix").symlink_to(real)
    identified_by_readme(env, COPY_INSTALL)

    assert env.run() == ic.EXIT_MISMATCH
    assert status_of(capsys.readouterr().out, "lang.mix") == "missing"
    assert not env.content_dir.exists()


def test_copy_folder_that_leaves_the_source_by_symlink_is_refused(
    env: Env, capsys: pytest.CaptureFixture[str]
) -> None:
    outside = env.source_dir.parent / "outside"
    outside.mkdir()
    for source_name, _ in SOURCE_FILES.values():
        (env.source_dir / source_name).rename(outside / source_name)
    (env.source_dir / "link").symlink_to(outside)
    identified_by_readme(env, copy_install("link", {d: s for d, (s, _) in SOURCE_FILES.items()}))

    assert env.run() == ic.EXIT_USAGE
    assert "outside the source folder" in capsys.readouterr().err
    assert not env.content_dir.exists()


def set_package_sources(env: Env, base: str, music: str) -> None:
    """Replace the Sources line of the base and music packages in the content mod."""
    content_yaml = env.mods_dir / CONTENT_MOD_ID / "mod.yaml"
    every = "\t\t\tSources: " + ", ".join(RELEASE_KEYS) + "\n"
    head, middle, tail = content_yaml.read_text(encoding="utf-8").split(every)
    content_yaml.write_text(
        f"{head}\t\t\tSources: {base}\n{middle}\t\t\tSources: {music}\n{tail}", encoding="utf-8"
    )


def test_only_packages_the_release_lists_are_installed(env: Env, capsys: pytest.CaptureFixture[str]) -> None:
    """ModPackage.Sources names the releases that can install a package; others never run it."""
    set_package_sources(env, base="known", music="other-release")
    with_releases(env, theme_release(env))

    assert env.run() == ic.EXIT_OK
    out = capsys.readouterr().out
    assert status_of(out, "base.mix") == "copied"
    assert status_of(out, "theme.mix") == "missing (optional)"
    assert not (env.content_dir / "theme.mix").exists()


def test_required_package_the_release_cannot_install_is_missing(env: Env) -> None:
    set_package_sources(env, base="other-release", music="known")
    with_releases(env, theme_release(env))

    assert env.run() == ic.EXIT_MISMATCH
    assert not env.content_dir.exists()
