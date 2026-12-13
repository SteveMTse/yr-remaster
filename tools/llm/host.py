"""This Mac's side of delegation: its memory pressure, and reloading a model loaded on it.

A model is reloaded only when it is loaded on this Mac, and only with the context length and parallel slots it
had: memory and offload settings stay as LM Studio keeps them (docs/design/llm-continuation.md). Models on the
other Macs are never loaded or unloaded from here.
"""

from __future__ import annotations

import json
import pathlib
import re
import shutil
import subprocess
from dataclasses import dataclass

# kern.memorystatus_vm_pressure_level: 1 normal, 2 warning, 4 critical.
PRESSURE_CRITICAL = 4
COMMAND_TIMEOUT = 60
LOAD_TIMEOUT = 900
_ANSI = re.compile(r"\x1b\[[0-9;]*m")


@dataclass(frozen=True)
class Outcome:
    """Whether a host action worked, and what it said."""

    ok: bool
    detail: str


def _run(args: list[str], timeout: float) -> subprocess.CompletedProcess[str] | None:
    try:
        # The commands are fixed paths and arguments of this module's own, never text from a reply.
        return subprocess.run(  # noqa: S603
            args, capture_output=True, text=True, timeout=timeout, check=False
        )
    except (OSError, subprocess.SubprocessError):
        return None


def memory_pressure() -> int | None:
    """The kernel's memory pressure level (1 normal, 2 warning, 4 critical); None where it can't be read."""
    done = _run(["/usr/sbin/sysctl", "-n", "kern.memorystatus_vm_pressure_level"], 10)
    if done is None or done.returncode != 0:
        return None
    try:
        return int(done.stdout.strip())
    except ValueError:
        return None


def lms_path() -> str | None:
    """LM Studio's command-line tool, from PATH or its install folder."""
    found = shutil.which("lms")
    if found:
        return found
    bundled = pathlib.Path.home() / ".lmstudio" / "bin" / "lms"
    return str(bundled) if bundled.is_file() else None


def models_on_this_mac() -> set[str] | None:
    """Identifiers of the models loaded on this Mac itself, not on a linked one; None when lms can't tell."""
    lms = lms_path()
    if lms is None:
        return None
    done = _run([lms, "ps", "--json"], COMMAND_TIMEOUT)
    if done is None or done.returncode != 0:
        return None
    try:
        entries = json.loads(done.stdout)
    except ValueError:
        return None
    if not isinstance(entries, list):
        return None
    return {
        str(entry["identifier"])
        for entry in entries
        if isinstance(entry, dict) and entry.get("identifier") and entry.get("deviceIdentifier") is None
    }


def reload_model(key: str, identifier: str, window: int, parallel: int) -> Outcome:
    """Load model `key` on this Mac again as `identifier`, with the window and slots it had.

    Refused while memory pressure is critical, or when LM Studio's own estimate says the model won't fit.
    """
    lms = lms_path()
    if lms is None:
        return Outcome(ok=False, detail="the lms command is not installed")
    if (memory_pressure() or 0) >= PRESSURE_CRITICAL:
        return Outcome(ok=False, detail="memory pressure is critical")
    sizes = ["-c", str(window), "--parallel", str(parallel)]
    estimate = _run([lms, "load", key, "--estimate-only", *sizes], COMMAND_TIMEOUT)
    if estimate is None or estimate.returncode != 0:
        return Outcome(ok=False, detail="lms could not estimate the model's memory")
    verdict = next(
        (
            line
            for line in _ANSI.sub("", estimate.stdout + estimate.stderr).splitlines()
            if "Estimate:" in line
        ),
        "",
    )
    if "may be loaded" not in verdict or " not " in verdict:
        return Outcome(ok=False, detail=f"LM Studio's estimate refuses it: {verdict.strip() or 'no verdict'}")
    done = _run([lms, "load", key, "--identifier", identifier, *sizes, "-y"], LOAD_TIMEOUT)
    if done is None or done.returncode != 0:
        tail = "" if done is None else _ANSI.sub("", done.stderr or done.stdout).strip()[-300:]
        return Outcome(ok=False, detail=f"lms load failed: {tail or 'no output'}")
    return Outcome(
        ok=True, detail=f"reloaded {key} as {identifier} with {window} tokens and {parallel} slots"
    )
