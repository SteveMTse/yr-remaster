#!/usr/bin/env python3
"""How much of a milestone's hand-written code started as a local-model draft.

Every line of the text files that the milestone changed under the measured paths is blamed on the
commit that last changed it. A line counts when that commit is one of the milestone's (in BASE..HEAD,
by HEAD's author) and the line has something of its own: blank lines, braces and bare keywords would
match any draft. It started as a draft when the commit's Delegated-To trailers name a task whose
draft holds the same line, ignoring the whitespace around it. A task's drafts are the files in the
drafts folder whose names start with its id, so the files of its later rounds and parts (0044b,
0045.round1, 0100a) count for it too, but not those of an id that goes on with another digit (m4f-12
for m4f-1).

Counting by blame credits only what survives: a draft line that a later commit rewrote counts for
that commit instead. Matching by line is a lower bound for edited drafts, whose changed lines count
as written by hand, and generous for common lines such as `using System;`, which match a draft that
happens to hold them too.

Examples:
  tools/llm/delegation_share.py 07377ad
  tools/llm/delegation_share.py 07377ad HEAD --tests --files

Exit codes: 0 when the share was measured, 2 when git failed. argparse's own usage errors report the
same code.
"""

from __future__ import annotations

import argparse
import pathlib
import re
import shutil
import subprocess
import sys
from collections.abc import Iterator, Sequence

REPO = pathlib.Path(__file__).resolve().parents[2]
DRAFTS = pathlib.Path(".delegation") / "out"
# The milestone's own code; its tests are measured apart, with --tests.
CODE = (
    "tools/",
    "OpenRA.Mods.YR/",
    "OpenRA.Mods.RA2/",
    "OpenRA.Platforms.Metal/",
    "OpenRA.Platforms.Null/",
    "platform/",
    "mods/yr/",
    "engine-patches/",
    "Makefile",
    ".github/workflows/",
)
TESTS = ("tests/", "OpenRA.Mods.YR.Tests/", "OpenRA.Platforms.Metal.Tests/", "platform/apple/metal/Tests/")
# Generated from Wenbo's game files, so never hand-written.
GENERATED = ("mods/yr/rules/imported/",)
TRAILER = re.compile(r"^Delegated-To: .*?\(task ([\w-]+),", re.MULTILINE)
HEADER = re.compile(r"[0-9a-f]{40}")
# Shorter lines are braces, brackets and the like, which match any draft.
SHORTEST_COUNTED = 4
# Longer lines that say nothing of their own either.
TRIVIAL = frozenset(
    {
        "else",
        "else:",
        "} else {",
        "return",
        "return;",
        "break",
        "break;",
        "continue",
        "continue;",
        "default:",
        "pass",
    }
)
EXIT_OK = 0
EXIT_ERROR = 2  # argparse's own usage errors report the same code


class ShareError(Exception):
    """git could not answer a question the measurement needs."""


def git(repo: pathlib.Path, *arguments: str) -> str:
    """The output of a git command run in `repo`, its newlines untouched; ShareError when it fails."""
    executable = shutil.which("git")
    if executable is None:
        raise ShareError("git is not on PATH")

    try:
        done = subprocess.run([executable, *arguments], cwd=repo, capture_output=True, check=True)  # noqa: S603
    except subprocess.CalledProcessError as error:
        message = error.stderr.decode(errors="replace").strip()
        raise ShareError(f"git {' '.join(arguments)} failed: {message}") from error

    return done.stdout.decode(errors="replace")


def tasks_in(message: str) -> list[str]:
    """The task ids that a commit message's Delegated-To trailers name, in order."""
    return TRAILER.findall(message)


def is_counted(text: str) -> bool:
    """Whether a line has enough of its own to count as written."""
    stripped = text.strip()
    return len(stripped) >= SHORTEST_COUNTED and stripped not in TRIVIAL


def is_measured(path: str, tests: bool) -> bool:
    """Whether a changed file belongs to what is measured: the code, or with `tests` its tests."""
    if path.startswith(GENERATED):
        return False

    if tests:
        return path.startswith(TESTS)

    return path.startswith(CODE) and not path.startswith(TESTS)


def blamed_lines(porcelain: str) -> Iterator[tuple[str, str]]:
    """Each blamed line's commit and text, in order, from git blame --line-porcelain."""
    commit = ""
    for line in porcelain.split("\n"):
        if line.startswith("\t"):
            yield commit, line[1:]
        elif HEADER.fullmatch(line[:40]) and line[40:41] == " ":
            commit = line[:40]


def percent(part: int, whole: int) -> str:
    """`part` of `whole` as a whole percentage, or n/a when there is no whole."""
    return f"{100 * part / whole:.0f}%" if whole else "n/a"


class Drafts:
    """The stripped lines of each task's drafts, read once per task."""

    def __init__(self, folder: pathlib.Path) -> None:
        self.folder = folder
        self.lines: dict[str, frozenset[str]] = {}

    def of(self, task: str) -> frozenset[str]:
        """Every line of every draft of `task`, stripped."""
        if task not in self.lines:
            found: set[str] = set()
            for path in self.folder.glob(f"{task}*.txt"):
                if path.name[len(task)].isdigit():
                    continue

                found.update(line.strip() for line in path.read_text(errors="replace").split("\n"))

            found.discard("")
            self.lines[task] = frozenset(found)

        return self.lines[task]


def changed_text_files(repo: pathlib.Path, base: str, head: str) -> list[str]:
    """The text files changed between base and head that head still has; git counts no lines in binaries."""
    present = set(git(repo, "ls-tree", "-r", "-z", "--name-only", head).split("\0"))
    files = []
    for entry in git(repo, "diff", "--numstat", "-z", "--no-renames", f"{base}..{head}").split("\0"):
        if not entry:
            continue

        added, _removed, path = entry.split("\t", 2)
        if added != "-" and path in present:
            files.append(path)

    return files


def measure(
    repo: pathlib.Path, base: str, head: str, tests: bool, drafts: Drafts
) -> Iterator[tuple[str, int, int]]:
    """Each measured file with its lines that started as a draft and its counted lines."""
    author = git(repo, "log", "-1", "--format=%ae", head).strip()
    ours = set(git(repo, "rev-list", "--fixed-strings", f"--author={author}", f"{base}..{head}").split())
    tasks: dict[str, list[str]] = {}
    for path in changed_text_files(repo, base, head):
        if not is_measured(path, tests):
            continue

        drafted = counted = 0
        for commit, text in blamed_lines(git(repo, "blame", "--line-porcelain", head, "--", path)):
            if commit not in ours or not is_counted(text):
                continue

            if commit not in tasks:
                tasks[commit] = tasks_in(git(repo, "log", "-1", "--format=%B", commit))

            counted += 1
            if any(text.strip() in drafts.of(task) for task in tasks[commit]):
                drafted += 1

        if counted:
            yield path, drafted, counted


def _parse_args(argv: Sequence[str] | None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("base", help="the commit the milestone started from")
    parser.add_argument("head", nargs="?", default="HEAD", help="the milestone's last commit (default: HEAD)")
    parser.add_argument("--tests", action="store_true", help="measure the tests instead of the code")
    parser.add_argument("--files", action="store_true", help="print each file's share too, largest first")
    parser.add_argument("--repo", type=pathlib.Path, default=REPO, help="the repository (default: this one)")
    parser.add_argument(
        "--drafts", type=pathlib.Path, help=f"the folder of the drafts (default: {DRAFTS} in the repository)"
    )
    return parser.parse_args(argv)


def main(argv: Sequence[str] | None = None) -> int:
    """Print the share of the milestone's counted lines that started as a draft."""
    args = _parse_args(argv)
    drafts = Drafts(args.drafts if args.drafts is not None else args.repo / DRAFTS)
    try:
        rows = sorted(
            measure(args.repo, args.base, args.head, args.tests, drafts), key=lambda row: (-row[2], row[0])
        )
    except ShareError as error:
        print(f"delegation_share: {error}", file=sys.stderr)
        return EXIT_ERROR

    if args.files:
        for path, drafted, counted in rows:
            print(f"{drafted:6d} / {counted:6d}  {percent(drafted, counted):>4}  {path}")

    drafted = sum(row[1] for row in rows)
    counted = sum(row[2] for row in rows)
    kind = "test" if args.tests else "code"
    print(f"{drafted} of {counted} counted {kind} lines started as a draft: {percent(drafted, counted)}")
    return EXIT_OK


if __name__ == "__main__":
    sys.exit(main())
