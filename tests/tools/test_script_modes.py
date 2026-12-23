"""The scripts under platform/ are run by their paths, so each has to be executable.

A script there that starts with `#!` is a program, which people and the other scripts run as
`platform/.../name.sh`; one without is a helper that the scripts source. A tool that writes a file anew can
drop the executable bit unnoticed, and git commits the mode it finds: six of M12's scripts reached a commit
that way. A checkout has the modes that git keeps, so CI sees what was committed.
"""

from __future__ import annotations

import pathlib
import stat

import pytest

REPO = pathlib.Path(__file__).resolve().parents[2]
SCRIPTS = sorted(path for path in (REPO / "platform").rglob("*.sh") if path.read_bytes().startswith(b"#!"))


def test_platform_has_scripts() -> None:
    assert SCRIPTS


@pytest.mark.parametrize("script", SCRIPTS, ids=lambda path: str(path.relative_to(REPO)))
def test_script_is_executable(script: pathlib.Path) -> None:
    assert script.stat().st_mode & stat.S_IXUSR, f"git update-index --chmod=+x {script.relative_to(REPO)}"
