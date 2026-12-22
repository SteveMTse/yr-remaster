"""Tests for tools/llm/delegation_share.py, on small git repositories made for each test."""

from __future__ import annotations

import os
import pathlib
import shutil
import subprocess
import sys

import pytest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / "tools" / "llm"))

import delegation_share as ds

GIT = shutil.which("git") or "/usr/bin/git"
LEAD = "Lead <lead@example.com>"
UPSTREAM = "Upstream <upstream@example.com>"
TRAILER = "Delegated-To: some-model (task 0001, rounds 1, edited)"


def git(repo: pathlib.Path, *arguments: str) -> str:
    """Run git in `repo` and return its output."""
    done = subprocess.run([GIT, *arguments], cwd=repo, capture_output=True, text=True, check=True)
    return done.stdout


def commit(repo: pathlib.Path, files: dict[str, str | bytes | None], message: str, author: str = LEAD) -> str:
    """Write `files` into `repo` (None deletes one), commit them as `author` and return the commit."""
    for name, content in files.items():
        path = repo / name
        if content is None:
            path.unlink()
            continue

        path.parent.mkdir(parents=True, exist_ok=True)
        if isinstance(content, bytes):
            path.write_bytes(content)
        else:
            path.write_text(content)

    git(repo, "add", "--all", "--", *files)
    git(repo, "commit", "--quiet", "--no-verify", f"--author={author}", "--message", message)
    return git(repo, "rev-parse", "HEAD").strip()


@pytest.fixture
def repo(tmp_path: pathlib.Path, monkeypatch: pytest.MonkeyPatch) -> pathlib.Path:
    """An empty repository, with every git call of the test kept from the user's own git settings."""
    monkeypatch.setenv("GIT_CONFIG_GLOBAL", os.devnull)
    monkeypatch.setenv("GIT_CONFIG_NOSYSTEM", "1")
    monkeypatch.setenv("GIT_COMMITTER_NAME", "Committer")
    monkeypatch.setenv("GIT_COMMITTER_EMAIL", "committer@example.com")
    path = tmp_path / "repo"
    path.mkdir()
    git(path, "init", "--quiet", "--initial-branch=main")
    return path


@pytest.fixture
def milestone(repo: pathlib.Path) -> str:
    """A milestone in `repo` with one delegated commit among the kinds of change the share leaves out.

    Returns the commit the milestone started from. Task 0001's draft holds one of the two lines it
    left in tools/a.py, indented differently.
    """
    base = commit(repo, {"tools/a.py": "old_line = 0\n", "tools/gone.py": "gone_line = 1\n"}, "start")
    commit(
        repo,
        {"tools/a.py": "old_line = 0\n\talpha_line = 1\nbeta_line = 2\n}\n"},
        f"tools: add alpha\n\n{TRAILER}\n",
    )
    commit(
        repo, {"tests/test_a.py": "def test_alpha() -> None:\n    assert alpha_line == 1\n"}, "tests: alpha"
    )
    commit(repo, {"tools/b.py": "upstream_line = 1\n"}, "upstream: add b", author=UPSTREAM)
    commit(repo, {"tools/c.bin": b"\0\1\2\3", "tools/gone.py": None}, "tools: a binary, and no gone.py")
    commit(repo, {"mods/yr/rules/imported/units.yaml": "Imported: value\n"}, "rules: imported")
    drafts = repo / ds.DRAFTS
    drafts.mkdir(parents=True)
    (drafts / "0001.txt").write_text("```python\n    alpha_line = 1\nunrelated_line = 9\n```\n")
    return base


def test_tasks_in_reads_every_trailer_of_a_real_commit_message() -> None:
    """The share is only as right as the task ids read from each commit."""
    message = "\n".join(
        [
            "Subject line",
            "",
            "This is a Delegated-To line in the middle of a sentence.",
            "",
            "Delegated-To: qwen/qwen4-35b-a3b (task 0090, rounds 1, success)",
            "Delegated-To: qwen4-35b-a3b-uncensored (task 0091r, rounds 1, success)",
            "Co-Authored-By: User <user@example.com>",
            "Delegated-To: google/gemma-4-26b-a4b-qat (task 0093, rounds 1, success)",
            "Delegated-To: Qwen3.5-122B-A10B-5bit on the cluster (task m4f-6, rounds 1, accepted)",
        ]
    )
    assert ds.tasks_in(message) == ["0090", "0091r", "0093", "m4f-6"]


@pytest.mark.parametrize(
    "text, expected",
    [
        ("    return x + 1", True),
        ("x = 1", True),
        ("\t\tif (a) b();", True),
        ("}", False),
        ("", False),
        ("\t\t", False),
        ("});", False),
        ("else:", False),
        ("\t} else {", False),
        ("return;", False),
        ("    pass", False),
    ],
)
def test_is_counted_skips_lines_with_nothing_of_their_own(text: str, expected: bool) -> None:
    """Braces and bare keywords match any draft, so they would inflate the share."""
    assert ds.is_counted(text) == expected


@pytest.mark.parametrize(
    "path, tests, expected",
    [
        ("tools/perf/x.py", False, True),
        ("tools/perf/x.py", True, False),
        ("tests/tools/test_x.py", False, False),
        ("tests/tools/test_x.py", True, True),
        ("platform/apple/metal/Sources/YRMetal/Context.swift", False, True),
        ("platform/apple/metal/Tests/YRMetalTests/T.swift", False, False),
        ("platform/apple/metal/Tests/YRMetalTests/T.swift", True, True),
        ("mods/yr/rules/imported/infantry.yaml", False, False),
        ("docs/PLAN.md", False, False),
        ("OpenRA.Platforms.Metal.Tests/ScissorTests.cs", True, True),
    ],
)
def test_is_measured_splits_code_from_tests_and_skips_generated_rules(
    path: str, tests: bool, expected: bool
) -> None:
    """Each line must be counted once, in the right share, and never when no one wrote it."""
    assert ds.is_measured(path, tests) == expected


def test_blamed_lines_pairs_each_line_with_its_commit() -> None:
    """A line is credited to whoever last changed it, so the pairing must never slip."""
    first = "a" * 40
    second = "b" * 40
    porcelain = "\n".join(
        [
            f"{first} 1 1 2",
            "author Someone",
            "summary first",
            "filename x.py",
            "\tdef f():",
            f"{first} 2 2",
            "author Someone",
            "filename x.py",
            "\t\treturn 1\r",
            f"{second} 3 3 1",
            "author Other",
            "summary second",
            "filename x.py",
            "\t" + "c" * 40 + " looks like a header",
            "",
        ]
    )
    assert list(ds.blamed_lines(porcelain)) == [
        (first, "def f():"),
        (first, "\treturn 1\r"),
        (second, "c" * 40 + " looks like a header"),
    ]


@pytest.mark.parametrize(
    ("part", "whole", "expected"),
    [
        (1, 3, "33%"),
        (2, 3, "67%"),
        (0, 5, "0%"),
        (5, 5, "100%"),
        (0, 0, "n/a"),
    ],
)
def test_percent_rounds_to_a_whole_number(part: int, whole: int, expected: str) -> None:
    """The report quotes the share as a whole percentage."""
    assert ds.percent(part, whole) == expected


def test_drafts_of_a_task_include_its_later_rounds_only(tmp_path: pathlib.Path) -> None:
    """A task gets credit for its own rounds' lines, and for no other task's."""
    (tmp_path / "0044.txt").write_text("    x = 1\nreturn x\n")
    (tmp_path / "0044b.txt").write_text("y = 2\n")
    (tmp_path / "0045.txt").write_text("z = 3\n")
    (tmp_path / "0044.md").write_text("w = 4\n")
    (tmp_path / "m4f-1.txt").write_text("first = 1\n")
    (tmp_path / "m4f-12.txt").write_text("twelfth = 12\n")

    drafts = ds.Drafts(tmp_path)
    assert drafts.of("0044") == frozenset({"x = 1", "return x", "y = 2"})
    assert drafts.of("0046") == frozenset()
    assert drafts.of("m4f-1") == frozenset({"first = 1"})


def test_measure_counts_only_the_milestones_own_lines_in_measured_text_files(
    repo: pathlib.Path, milestone: str
) -> None:
    """Upstream's lines, binaries, deleted and generated files and the code before the milestone all
    stay out, and only a line its commit's task drafted counts as drafted."""
    drafts = ds.Drafts(repo / ds.DRAFTS)

    assert list(ds.measure(repo, milestone, "HEAD", False, drafts)) == [("tools/a.py", 1, 2)]
    assert list(ds.measure(repo, milestone, "HEAD", True, drafts)) == [("tests/test_a.py", 0, 2)]


def test_a_drafted_line_rewritten_later_counts_for_the_rewrite(repo: pathlib.Path, milestone: str) -> None:
    """Credit goes to the code that survives, not to every line a draft once held."""
    commit(
        repo,
        {"tools/a.py": "old_line = 0\n\talpha_line = 10\nbeta_line = 2\n}\n"},
        "tools: fix alpha by hand",
    )

    assert list(ds.measure(repo, milestone, "HEAD", False, ds.Drafts(repo / ds.DRAFTS))) == [
        ("tools/a.py", 0, 2)
    ]


def test_main_prints_each_file_and_the_share(
    repo: pathlib.Path, milestone: str, capsys: pytest.CaptureFixture[str]
) -> None:
    """The report quotes these lines, so their wording is part of the interface."""
    assert ds.main(["--repo", str(repo), "--files", milestone]) == ds.EXIT_OK

    assert capsys.readouterr().out == (
        "     1 /      2   50%  tools/a.py\n1 of 2 counted code lines started as a draft: 50%\n"
    )


def test_main_reads_the_drafts_from_the_folder_it_is_given(
    repo: pathlib.Path, milestone: str, tmp_path: pathlib.Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """Drafts kept elsewhere, here an empty folder, give no credit."""
    empty = tmp_path / "drafts"
    empty.mkdir()

    assert ds.main(["--repo", str(repo), "--drafts", str(empty), milestone, "HEAD"]) == ds.EXIT_OK

    assert capsys.readouterr().out == "0 of 2 counted code lines started as a draft: 0%\n"


@pytest.mark.usefixtures("milestone")
def test_main_reports_a_git_failure_as_an_error(
    repo: pathlib.Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """A wrong commit name must not read as a milestone with nothing delegated."""
    assert ds.main(["--repo", str(repo), "no-such-commit"]) == ds.EXIT_ERROR

    captured = capsys.readouterr()
    assert captured.out == ""
    assert captured.err.startswith("delegation_share: git rev-list ")


def test_git_without_git_on_the_path_is_an_error(
    tmp_path: pathlib.Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The measurement can't run without git, and must say why."""
    monkeypatch.setattr(shutil, "which", lambda _name: None)

    with pytest.raises(ds.ShareError, match="git is not on PATH"):
        ds.git(tmp_path, "status")
