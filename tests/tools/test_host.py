"""Tests for tools/llm/host.py: memory pressure, finding lms, the models on this Mac, and reloading one.

Every command goes to a fake subprocess.run, and HOME points at an empty folder, so no test runs lms or finds
the LM Studio installed on the machine running the tests.
"""

from __future__ import annotations

import pathlib
import shutil
import subprocess
import sys
from typing import TypeAlias

import pytest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / "tools" / "llm"))

import host

LMS = "/opt/lms/bin/lms"
SYSCTL = ["/usr/sbin/sysctl", "-n", "kern.memorystatus_vm_pressure_level"]
KEY, IDENTIFIER, WINDOW, PARALLEL = "vendor/model-a", "model-a", 8192, 4
SIZES = ["-c", str(WINDOW), "--parallel", str(PARALLEL)]
ESTIMATE = [LMS, "load", KEY, "--estimate-only", *SIZES]
LOAD = [LMS, "load", KEY, "--identifier", IDENTIFIER, *SIZES, "-y"]
FITS = "Estimate: This model may be loaded based on your resource guardrails settings."

# What one command did: its result, or the exception subprocess.run raised.
Outcome: TypeAlias = subprocess.CompletedProcess[str] | BaseException


def ran(stdout: str = "", returncode: int = 0, stderr: str = "") -> subprocess.CompletedProcess[str]:
    return subprocess.CompletedProcess([], returncode, stdout, stderr)


def fake_commands(monkeypatch: pytest.MonkeyPatch, *outcomes: Outcome) -> list[list[str]]:
    """Answer the commands host runs with `outcomes`, in order; returns the command lines as they are run."""
    calls: list[list[str]] = []
    queue = list(outcomes)

    def run(args: list[str], **_options: object) -> subprocess.CompletedProcess[str]:
        calls.append(list(args))
        outcome = queue.pop(0)
        if isinstance(outcome, BaseException):
            raise outcome
        return outcome

    monkeypatch.setattr(subprocess, "run", run)
    return calls


def lms_on_path(monkeypatch: pytest.MonkeyPatch, path: str | None) -> None:
    monkeypatch.setattr(shutil, "which", lambda _name: path)


@pytest.fixture(autouse=True)
def home(monkeypatch: pytest.MonkeyPatch, tmp_path: pathlib.Path) -> pathlib.Path:
    """An empty home folder, without LM Studio's own copy of lms."""
    monkeypatch.setenv("HOME", str(tmp_path))
    return tmp_path


def pressure(monkeypatch: pytest.MonkeyPatch, level: int | None) -> None:
    monkeypatch.setattr(host, "memory_pressure", lambda: level)


@pytest.mark.parametrize(
    ("outcome", "expected"),
    [
        (ran("1\n"), 1),
        (ran("4"), 4),
        (ran(returncode=1), None),
        (ran("not a number\n"), None),
        (OSError("no sysctl"), None),
        (subprocess.TimeoutExpired("sysctl", 10), None),
    ],
)
def test_memory_pressure_reads_sysctl(
    monkeypatch: pytest.MonkeyPatch, outcome: Outcome, expected: int | None
) -> None:
    """The level is what sysctl prints; a failing, unreadable or hung sysctl leaves it unknown."""
    calls = fake_commands(monkeypatch, outcome)
    assert host.memory_pressure() == expected
    assert calls == [SYSCTL]


def test_lms_path_prefers_path_then_the_install_folder(
    monkeypatch: pytest.MonkeyPatch, home: pathlib.Path
) -> None:
    """lms comes from PATH, else from LM Studio's install folder, else there is none."""
    lms_on_path(monkeypatch, None)
    assert host.lms_path() is None
    bundled = home / ".lmstudio" / "bin" / "lms"
    bundled.parent.mkdir(parents=True)
    bundled.write_text("")
    assert host.lms_path() == str(bundled)
    lms_on_path(monkeypatch, LMS)
    assert host.lms_path() == LMS


@pytest.mark.parametrize(
    ("outcome", "expected"),
    [
        (
            ran(
                '[{"identifier": "a", "deviceIdentifier": null},'
                ' {"identifier": "b", "deviceIdentifier": "mini"}]'
            ),
            {"a"},
        ),
        (ran('[{"deviceIdentifier": null}, {"identifier": ""}, "a"]'), set()),
        (ran(returncode=1), None),
        (ran("not JSON"), None),
        (ran('{"identifier": "a"}'), None),
        (subprocess.TimeoutExpired("lms", 60), None),
    ],
)
def test_models_on_this_mac_are_the_ones_without_a_device(
    monkeypatch: pytest.MonkeyPatch, outcome: Outcome, expected: set[str] | None
) -> None:
    """Models on a linked Mac name their device; anything lms can't answer leaves the list unknown."""
    lms_on_path(monkeypatch, LMS)
    calls = fake_commands(monkeypatch, outcome)
    assert host.models_on_this_mac() == expected
    assert calls == [[LMS, "ps", "--json"]]


def test_models_on_this_mac_are_unknown_without_lms(monkeypatch: pytest.MonkeyPatch) -> None:
    lms_on_path(monkeypatch, None)
    calls = fake_commands(monkeypatch)
    assert host.models_on_this_mac() is None
    assert calls == []


def test_reload_needs_lms(monkeypatch: pytest.MonkeyPatch) -> None:
    lms_on_path(monkeypatch, None)
    calls = fake_commands(monkeypatch)
    assert host.reload_model(KEY, IDENTIFIER, WINDOW, PARALLEL) == host.Outcome(
        ok=False, detail="the lms command is not installed"
    )
    assert calls == []


def test_reload_is_refused_under_critical_memory_pressure(monkeypatch: pytest.MonkeyPatch) -> None:
    lms_on_path(monkeypatch, LMS)
    pressure(monkeypatch, host.PRESSURE_CRITICAL)
    calls = fake_commands(monkeypatch)
    assert host.reload_model(KEY, IDENTIFIER, WINDOW, PARALLEL) == host.Outcome(
        ok=False, detail="memory pressure is critical"
    )
    assert calls == []


@pytest.mark.parametrize(
    ("estimate", "detail"),
    [
        (ran(FITS, returncode=1), "lms could not estimate the model's memory"),
        (OSError("lms is gone"), "lms could not estimate the model's memory"),
        (ran("Loading model..."), "LM Studio's estimate refuses it: no verdict"),
        (
            ran(stderr="Estimate: This model may not be loaded based on your resource guardrails settings."),
            "LM Studio's estimate refuses it: Estimate: This model may not be loaded",
        ),
    ],
)
def test_reload_stops_unless_the_estimate_says_the_model_fits(
    monkeypatch: pytest.MonkeyPatch, estimate: Outcome, detail: str
) -> None:
    """Only LM Studio's own estimate, run first and alone, can clear the model to load."""
    lms_on_path(monkeypatch, LMS)
    pressure(monkeypatch, 1)
    calls = fake_commands(monkeypatch, estimate)
    outcome = host.reload_model(KEY, IDENTIFIER, WINDOW, PARALLEL)
    assert not outcome.ok
    assert outcome.detail.startswith(detail)
    assert calls == [ESTIMATE]


@pytest.mark.parametrize("verdict", [FITS, f"\x1b[32m{FITS}\x1b[0m"])
def test_reload_loads_the_model_as_it_was_once_it_fits(monkeypatch: pytest.MonkeyPatch, verdict: str) -> None:
    """With the estimate's go-ahead, plain or coloured, the model loads with its own window and slots."""
    lms_on_path(monkeypatch, LMS)
    pressure(monkeypatch, None)
    calls = fake_commands(monkeypatch, ran(f"Resolving model...\n{verdict}\n"), ran("Model loaded."))
    outcome = host.reload_model(KEY, IDENTIFIER, WINDOW, PARALLEL)
    assert outcome.ok
    assert calls == [ESTIMATE, LOAD]


@pytest.mark.parametrize(
    ("load", "tail"),
    [
        (ran(returncode=1, stderr="\x1b[31mError: out of memory\x1b[0m\n"), "Error: out of memory"),
        (ran("x" * 400 + "the end", returncode=1), "x" * 293 + "the end"),
        (subprocess.TimeoutExpired("lms", host.LOAD_TIMEOUT), "no output"),
    ],
)
def test_a_failed_load_reports_the_end_of_what_lms_said(
    monkeypatch: pytest.MonkeyPatch, load: Outcome, tail: str
) -> None:
    lms_on_path(monkeypatch, LMS)
    pressure(monkeypatch, 1)
    fake_commands(monkeypatch, ran(FITS), load)
    assert host.reload_model(KEY, IDENTIFIER, WINDOW, PARALLEL) == host.Outcome(
        ok=False, detail=f"lms load failed: {tail}"
    )


def test_reload_never_passes_memory_or_offload_settings(monkeypatch: pytest.MonkeyPatch) -> None:
    """The memory share and offload stay as LM Studio keeps them: only the window and slots are sent."""
    lms_on_path(monkeypatch, LMS)
    pressure(monkeypatch, 1)
    calls = fake_commands(monkeypatch, ran(FITS), ran())
    host.reload_model(KEY, IDENTIFIER, WINDOW, PARALLEL)
    options = {part for call in calls for part in call if part.startswith("-")}
    assert options == {"--estimate-only", "-c", "--parallel", "--identifier", "-y"}
