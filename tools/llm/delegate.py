#!/usr/bin/env python3
r"""Delegate a bounded coding task to a local model served by LM Studio.

Claude Code stays in charge: it writes the task spec, calls this tool, then
reviews, builds and tests whatever comes back. The local model never writes
into the source tree directly; its answer lands in .delegation/out/ and Claude
Code decides what (if anything) to copy into the repo.

Standard library only, so it runs with any Python 3.11+.

Examples
--------
  # What models can LM Studio serve right now, with which window, engine and reasoning options?
  python3 tools/llm/delegate.py --list-models

  # Delegate a task described in a file, with two context files
  python3 tools/llm/delegate.py \
      --task-file .delegation/tasks/0007-guardian-gi-yaml.md \
      --context mods/yr/rules/allied-infantry.yaml docs/FEATURES.md \
      --out .delegation/out/0007-guardian-gi.yaml --expect-code-blocks 1

  # The same command again resumes the task where it stopped (killed, power cut); --fresh starts over
  python3 tools/llm/delegate.py --task-file .delegation/tasks/0007-guardian-gi-yaml.md ...

A task runs until its answer is complete and valid (docs/design/llm-continuation.md):
  - A reply that reaches its token limit while still reasoning is continued from the exact token where it
    stopped, as many times as the task needs. Nothing caps how long a model may reason, only how many requests
    a task may take (--max-rounds).
  - Before the reasoning outgrows the model's window, the model condenses it into notes (results, derivations,
    code, assumptions, open problems) and continues from them.
  - An answer counts only once it ends with the model's end of sequence, is not empty, closes its code blocks,
    doesn't loop, and matches --expect-regex / --expect-code-blocks. A reply that ends in its reasoning gets
    an answer pass: the model is asked for the answer behind its own reasoning.
  - A dropped connection, a stalled stream, a server error or a model that went away is waited out and the
    reply continued, keeping everything generated so far. Each request is checked against the loaded model
    first, so a model is never loaded by a request; --allow-reload lets this Mac's own model be reloaded as it
    was.
  - A run that can't finish ends with a diagnostic, and no answer file.
Every step is checkpointed under .delegation/state/ and logged under .delegation/events/.

Environment
-----------
  LMSTUDIO_BASE_URL   default http://localhost:1234 (a trailing /v1 is tolerated)
  LMSTUDIO_MODEL      default model id (as shown by --list-models)
  LMSTUDIO_API_TOKEN  only if "Require Authentication" is on in LM Studio

Exit codes: 0 a validated answer; 1 bad arguments (an empty task, a bad --expect-regex, a pattern too slow to
check the answer against, or a task or context file that is missing, unreadable, binary or refused; a run
stopped by a slow pattern keeps its answer, which a rerun with a faster pattern checks); 2 not served: refused
(a model that isn't loaded, a prompt too large or one that quotes a turn's token, a request the server
rejects), or LM Studio or the model gone, failing past the limits or back with a window too small for the run,
a run the same command takes up where it stopped; 3 no valid answer within the limits (see the diagnostic; a
run stopped by --max-rounds or --answer-attempts goes on when rerun with that limit raised).
"""

from __future__ import annotations

import argparse
import datetime as _dt
import hashlib
import json
import os
import pathlib
import re
import sys
import time
from collections.abc import Callable, Sequence
from typing import Any, NoReturn

import answers
from continuation import Limits, Runner, RunResult, Task
from lmstudio import DelegationError, Server
from recovery import RESUMABLE_FAILURES
from runstate import EventLog, write_atomically

REPO_ROOT = pathlib.Path(__file__).resolve().parents[2]
DELEGATION_DIR = REPO_ROOT / ".delegation"
DEFAULT_MAX_CONTEXT_CHARS = 120_000
EXIT_BAD_ARGUMENTS = 1
EXIT_NOT_SERVED = 2
EXIT_NO_ANSWER = 3
# Run failures that mean the task wasn't served, rather than answered badly.
NOT_SERVED = frozenset({"refused", *RESUMABLE_FAILURES})


class UsageError(DelegationError):
    """The task, its arguments or its files can't make a request: nothing was sent."""


# Files that must never be sent to any model, local or not.
BLOCKED_NAME_PATTERNS = [
    re.compile(r"(^|/)\.env(\..*)?$"),
    # The game's own formats: archives, strings, art, terrain, sound, video, rules and maps.
    re.compile(
        r"\.(mix|csf|shp|vxl|hva|tmp|aud|bik|bag|idx|pal|mmx|tem|sno|urb|ubn|des|lun|pcx|wav|vqa|ini|map|mpr|yrm)$",
        re.IGNORECASE,
    ),
    # What the importers make from the game, in the folders they write to.
    re.compile(r"(^|/)(generated|imported)/"),
    re.compile(r"(^|/)(id_rsa|id_ed25519)(\.pub)?$"),
    re.compile(r"\.(p12|mobileprovision|keychain|pem|key)$", re.IGNORECASE),
]

SYSTEM_PROMPT = """\
You are a code generator working under the direction of a lead engineer \
(Claude Code) on a personal OpenRA-based remaster of Red Alert 2: Yuri's Revenge. \
The lead engineer will review, compile and test everything you write.

Rules:
1. Do exactly the task. No extra features, no refactors outside the task.
2. Use only APIs, types, traits and YAML keys that appear in the provided \
context or that the task explicitly names. If something you need is missing, \
write a comment `TODO(delegate): <what is missing>` instead of guessing.
3. Match the style of the context files (indentation, naming, comment style). \
OpenRA YAML uses tabs for indentation.
4. If the task asks for one file, answer with the complete file inside a single \
fenced code block and nothing else. If it asks for several files, use one fenced \
block per file and put `// FILE: <relative path>` (or `# FILE:` for YAML/Lua/Python) \
as the first line of each block.
5. Never reproduce text, dialogue, or data from the original game files; refer \
to string IDs or values supplied in the task instead.
"""

# "max" takes the highest option the model offers; the others are LM Studio's names, mapped to the nearest
# option a model offers when it lacks one.
REASONING_EFFORTS = ("max", "xhigh", "high", "medium", "low", "on", "off", "none")
_THINK_RE = re.compile(r"\A\s*<think>.*?</think>", re.DOTALL | re.IGNORECASE)

__all__ = [
    "DelegationError",
    "Limits",
    "UsageError",
    "build_context",
    "delegate",
    "extract_code",
    "list_models",
    "main",
    "strip_thinking",
]


# --------------------------------------------------------------------------- Server


def list_models() -> list[str]:
    """Return the model ids LM Studio can serve."""
    return Server().list_models()


def _describe_models(server: Server) -> list[str]:
    """One line per model: its state, and for a loaded one its window, engine, slots and reasoning options."""
    states = server.model_states()
    if states is None:  # No /api/v0/models; the ids alone.
        return server.list_models()
    loaded = {model.id: model for model in server.loaded_models() or []}
    lines = []
    for state in states:
        line = f"{state.id}  {state.state}"
        if state.loaded_context is not None:
            limit = "" if state.max_context is None else f" of {state.max_context}"
            line += f"  {state.loaded_context}{limit} tokens"
        model = loaded.get(state.id)
        if model is not None:
            slots = "slot" if model.parallel == 1 else "slots"
            line += f"  {model.engine or 'engine?'}  {model.parallel} {slots}"
            if model.reasoning_options:
                line += f"  reasoning {'/'.join(model.reasoning_options)} (default {model.reasoning_default})"
        lines.append(line)
    return lines


# --------------------------------------------------------------------------- Context


def _game_folders() -> list[pathlib.Path]:
    """The folders of the game itself and of its installed content: nothing in them is ever context."""
    folders = [
        pathlib.Path.home() / "Games" / "RA2",
        pathlib.Path.home() / "Library" / "Application Support" / "OpenRA" / "Content",
    ]
    original = os.environ.get("YR_ORIGINAL_DIR")
    if original:
        folders.append(pathlib.Path(original).expanduser())
    return [folder.resolve() for folder in folders]


def _is_blocked(path: pathlib.Path) -> bool:
    """Whether `path`, or the file a link at it leads to, is a secret or the game's data, by its name or
    by the folder it is in."""
    real = path.resolve()
    return any(p.search(path.as_posix()) or p.search(real.as_posix()) for p in BLOCKED_NAME_PATTERNS) or any(
        real.is_relative_to(folder) for folder in _game_folders()
    )


def _read_text(path: pathlib.Path) -> str:
    try:
        raw = path.read_bytes()
    except OSError as e:
        raise UsageError(f"Can't read {path}: {e.strerror}") from e
    if b"\x00" in raw[:8192]:
        raise UsageError(f"{path} looks binary; only text files can be context.")
    return raw.decode("utf-8", errors="replace")


def _display_path(path: pathlib.Path) -> str:
    try:
        return path.relative_to(REPO_ROOT).as_posix()
    except ValueError:
        return path.as_posix()


def build_context(paths: list[str], max_chars: int) -> tuple[str, list[dict[str, Any]]]:
    """Concatenate context files with headers, within a character budget."""
    parts: list[str] = []
    manifest: list[dict[str, Any]] = []
    budget = max_chars
    for p in paths:
        path = pathlib.Path(p)
        if not path.is_absolute():
            path = (REPO_ROOT / path).resolve()
        if _is_blocked(path):
            raise UsageError(f"Refusing to send {p}: secrets or original game data are never context.")
        if not path.exists():
            raise UsageError(f"Context file not found: {p}")
        if path.is_dir():
            raise UsageError(f"Context path is a directory, list files instead: {p}")
        text = _read_text(path)
        truncated = len(text) > budget
        if truncated:
            text = text[:budget]
        shown = _display_path(path)
        parts.append(f"===== FILE: {shown}{' (TRUNCATED)' if truncated else ''} =====\n{text}\n")
        manifest.append({"path": shown, "chars": len(text), "truncated": truncated})
        budget -= len(text)
        if budget <= 0:
            break
    return "\n".join(parts), manifest


# --------------------------------------------------------------------------- Output handling


def strip_thinking(text: str) -> str:
    """Remove the <think>…</think> block that some local models put before their answer.

    Only a leading block goes: the answer itself may quote the tags, as code that parses them does.
    """
    return _THINK_RE.sub("", text, count=1).strip()


def extract_code(text: str) -> tuple[str, int]:
    """Return (code, number_of_blocks). With several blocks, keep them all, in order.

    Blocks are found by the CommonMark rules the answer was validated with: three backticks inside a line of
    code, in a string say, neither end a block nor start one.
    """
    blocks: list[list[str]] = []
    fence: str | None = None
    for line, (_, after) in zip(text.splitlines(keepends=True), answers.fence_states(text), strict=True):
        if fence is None and after is not None:
            blocks.append([])
        elif fence is not None and after is not None:
            blocks[-1].append(line)
        fence = after
    if not blocks:
        return text.strip() + "\n", 0
    return "".join("".join(block).rstrip() + "\n" for block in blocks), len(blocks)


def _warnings(output: str, n_blocks: int, manifest: list[dict[str, Any]]) -> list[str]:
    warnings = []
    if "TODO(delegate)" in output:
        warnings.append("Model left TODO(delegate) markers: it lacked context for some parts.")
    if n_blocks == 0:
        warnings.append("No fenced code block found; saved the whole answer.")
    if any(m["truncated"] for m in manifest):
        warnings.append("Some context was truncated to fit the budget.")
    return warnings


def _out_file(task_id: str, out_path: str | None) -> pathlib.Path:
    out_file = pathlib.Path(out_path) if out_path else DELEGATION_DIR / "out" / f"{task_id}.txt"
    return out_file if out_file.is_absolute() else REPO_ROOT / out_file


def _write_raw(task_id: str, prompt: str, result: RunResult) -> pathlib.Path:
    """The whole exchange, for review: prompt, all the reasoning, notes, answer and diagnostic."""
    sections = [f"# Task {task_id}", "## Prompt", prompt, "## Reasoning", result.reasoning]
    if result.notes:
        sections += ["## Notes", result.notes]
    sections += ["## Response", result.answer]
    if not result.validated:
        sections += ["## Diagnostic", result.diagnostic, *result.problems]
    raw_file = DELEGATION_DIR / "raw" / f"{task_id}.md"
    write_atomically(raw_file, "\n\n".join(sections) + "\n")
    return raw_file


def _append_log(result: dict[str, Any]) -> None:
    log = DELEGATION_DIR / "log.jsonl"
    log.parent.mkdir(parents=True, exist_ok=True)
    entry = {"time": _dt.datetime.now().isoformat(timespec="seconds"), **result}
    with log.open("a", encoding="utf-8") as fh:
        fh.write(json.dumps(entry) + "\n")


# --------------------------------------------------------------------------- Main operation


def _task_id(task_text: str) -> str:
    stamp = _dt.datetime.now().strftime("%Y%m%d-%H%M%S")
    digest = hashlib.blake2s(task_text.encode("utf-8"), digest_size=3).hexdigest()
    return f"{stamp}-{digest}"


def _resolve_model(model: str | None, server: Server) -> str:
    model = model or os.environ.get("LMSTUDIO_MODEL")
    if model:
        return model
    available = server.list_models()
    if not available:
        raise DelegationError("No model given and LM Studio lists none. Load a model first.")
    print(f"[delegate] LMSTUDIO_MODEL not set; using first listed model: {available[0]}", file=sys.stderr)
    return available[0]


def _compile(patterns: Sequence[str]) -> tuple[re.Pattern[str], ...]:
    try:
        return tuple(re.compile(p, re.MULTILINE) for p in patterns)
    except re.error as e:
        raise UsageError(f"--expect-regex: {e}") from e


def delegate(
    task_text: str,
    *,
    context_paths: list[str] | None = None,
    model: str | None = None,
    out_path: str | None = None,
    task_id: str | None = None,
    temperature: float = 0.2,
    extract: bool = True,
    max_context_chars: int = DEFAULT_MAX_CONTEXT_CHARS,
    reasoning_effort: str = "max",
    limits: Limits | None = None,
    expect_regex: Sequence[str] = (),
    expect_code_blocks: int = 0,
    fresh: bool = False,
    server: Server | None = None,
    sleep: Callable[[float], None] = time.sleep,
) -> dict[str, Any]:
    """Run one task to a validated answer, save it under .delegation/, and return a summary.

    The summary's "validated" says whether there is an answer; without one, "failure" and "diagnostic" say why
    and no answer file is written. Raises UsageError for a task that can't make a request, and DelegationError
    for one the server can't take.
    """
    if not task_text.strip():
        raise UsageError("Task text is empty.")
    patterns = _compile(expect_regex)
    task_id = task_id or _task_id(task_text)
    context_text, manifest = build_context(context_paths or [], max_context_chars)
    server = server or Server()
    model = _resolve_model(model, server)

    prompt = f"# TASK\n{task_text.strip()}\n"
    if context_text:
        prompt += f"\n# CONTEXT FILES\n{context_text}"
    task = Task(
        system=SYSTEM_PROMPT,
        user=prompt,
        task=task_text.strip(),
        model=model,
        effort=reasoning_effort,
        temperature=temperature,
        expect_regex=patterns,
        expect_code_blocks=expect_code_blocks,
        files=tuple(entry["path"] for entry in manifest),
    )
    events_file = DELEGATION_DIR / "events" / f"{task_id}.jsonl"
    runner = Runner(
        server,
        task,
        limits or Limits(),
        task_id=task_id,
        state_path=DELEGATION_DIR / "state" / f"{task_id}.json",
        events=EventLog(events_file, task_id),
        fresh=fresh,
        sleep=sleep,
    )
    started = time.monotonic()
    result = runner.run()
    seconds = round(time.monotonic() - started, 1)

    out_file: pathlib.Path | None = None
    n_blocks = 0
    warnings = list(result.warnings)
    if result.validated:
        cleaned = strip_thinking(result.answer)
        output, n_blocks = extract_code(cleaned) if extract else (cleaned + "\n", -1)
        out_file = _out_file(task_id, out_path)
        write_atomically(out_file, output)
        warnings += _warnings(output, n_blocks if extract else 1, manifest)
    raw_file = _write_raw(task_id, prompt, result)

    summary: dict[str, Any] = {
        "task_id": task_id,
        "model": model,
        "reasoning_effort": result.effort,
        "validated": result.validated,
        "failure": result.failure,
        "diagnostic": result.diagnostic,
        "problems": list(result.problems),
        "out": _display_path(out_file) if out_file else None,
        "raw": _display_path(raw_file),
        "events": _display_path(events_file),
        "code_blocks": n_blocks,
        "seconds": seconds,
        "rounds": result.rounds,
        "continuations": result.continuations,
        "compactions": result.compactions,
        "recoveries": result.recoveries,
        "answer_attempts": result.answer_attempts,
        "prompt_tokens": result.prompt_tokens,
        "completion_tokens": result.totals["completion"],
        "reasoning_tokens": result.totals["reasoning"],
        "answer_tokens": result.totals["answer"],
        "peak_context": result.peak_context,
        "context": manifest,
        "warnings": warnings,
    }
    _append_log(summary)
    return summary


def _positive(kind: type[int] | type[float]) -> Callable[[str], int | float]:
    def parse(text: str) -> int | float:
        value = kind(text)
        if value <= 0:
            raise argparse.ArgumentTypeError(f"must be positive, not {text}")
        return value

    return parse


def _not_negative(text: str) -> int:
    value = int(text)
    if value < 0:
        raise argparse.ArgumentTypeError(f"must not be negative, not {text}")
    return value


class _HelpFormatter(argparse.RawDescriptionHelpFormatter, argparse.ArgumentDefaultsHelpFormatter):
    """Each option's default, and the epilog as it is written."""


def _epilog() -> str:
    """The module's docstring from its examples on: how a run goes, the environment and the exit codes."""
    doc = __doc__ or ""
    start = doc.find("Examples\n")
    return doc[start:] if start >= 0 else ""


class _Parser(argparse.ArgumentParser):
    """An argument parser that exits with EXIT_BAD_ARGUMENTS, not argparse's 2: here that means not served."""

    def error(self, message: str) -> NoReturn:
        self.print_usage(sys.stderr)
        self.exit(EXIT_BAD_ARGUMENTS, f"{self.prog}: error: {message}\n")


def _parser() -> argparse.ArgumentParser:
    defaults = Limits()
    ap = _Parser(
        description="Delegate a bounded coding task to a local LM Studio model, to a validated answer.",
        epilog=_epilog(),
        formatter_class=_HelpFormatter,
    )
    ap.add_argument(
        "--list-models", action="store_true", help="List the models LM Studio can serve, then exit."
    )
    g = ap.add_mutually_exclusive_group()
    g.add_argument("--task", help="Task text.")
    g.add_argument("--task-file", help="Path to a markdown file holding the task spec.")
    ap.add_argument("--context", nargs="*", default=[], help="Text files to include as context.")
    ap.add_argument("--out", help="Where to write the answer (default .delegation/out/<task-id>.txt).")
    ap.add_argument("--task-id", help="Stable id for logs, checkpoints and file names.")
    ap.add_argument("--model", help="Model id (default $LMSTUDIO_MODEL, else the first listed).")
    ap.add_argument(
        "--temperature",
        type=float,
        default=0.2,
        help="Sampling temperature; each answer pass after the first is 0.2 hotter, up to 1.5.",
    )
    ap.add_argument(
        "--max-context-chars",
        type=_positive(int),
        default=DEFAULT_MAX_CONTEXT_CHARS,
        help="Characters of context files sent in all: the file that reaches it is cut, later ones left out.",
    )
    ap.add_argument("--raw", action="store_true", help="Keep the whole answer instead of extracting code.")
    ap.add_argument(
        "--reasoning-effort",
        choices=REASONING_EFFORTS,
        default="max",
        help="How hard the model reasons; 'max' takes the highest option the model offers.",
    )
    ap.add_argument(
        "--expect-regex",
        action="append",
        default=[],
        help=(
            "A regular expression the answer must match; repeat for several. Anchor it with \\A, and keep "
            "each repeated group to one way of matching: an unbounded quantifier inside a repeated group, as "
            "in (?:\\n## [^\\n]+[\\s\\S]*){8,}, can backtrack for hours on an answer it doesn't match, and "
            f"the run then ends after {answers.PATTERN_SECONDS:g} s as unchecked."
        ),
    )
    ap.add_argument(
        "--expect-code-blocks", type=_not_negative, default=0, help="Fenced code blocks the answer must have."
    )
    ap.add_argument(
        "--fresh", action="store_true", help="Start over instead of resuming this task's checkpoint."
    )
    limits = ap.add_argument_group("limits")
    limits.add_argument(
        "--max-tokens",
        type=_positive(int),
        help="Largest single request, in tokens (default: all the window leaves). The run continues past it.",
    )
    limits.add_argument(
        "--context-limit", type=_positive(int), help="Use at most this many tokens of the model's window."
    )
    limits.add_argument(
        "--answer-reserve",
        type=_positive(int),
        help="Tokens kept free for the answer (default a quarter of the window, at least 1024).",
    )
    limits.add_argument(
        "--max-rounds",
        type=_positive(int),
        default=defaults.max_rounds,
        help="Requests per task whose replies come back; a failed one counts toward --max-recoveries.",
    )
    limits.add_argument(
        "--max-compactions",
        type=_not_negative,
        default=defaults.max_compactions,
        help="Compactions that free room to reason on; once they are spent, the model is asked for its "
        "answer when it next runs out of room.",
    )
    limits.add_argument(
        "--max-recoveries",
        type=_not_negative,
        default=defaults.max_recoveries,
        help="Failures recovered from per task, an outage counting once; past them the run stops, resumable.",
    )
    limits.add_argument(
        "--answer-attempts",
        type=_positive(int),
        default=defaults.answer_attempts,
        help="Answer passes per task.",
    )
    limits.add_argument(
        "--timeout",
        type=_positive(float),
        default=defaults.first_token_timeout,
        help="Seconds to wait for a request's first token, prompt processing included.",
    )
    limits.add_argument(
        "--idle-timeout",
        type=_positive(float),
        default=defaults.idle_timeout,
        help="Seconds without a token before a stream counts as stalled.",
    )
    limits.add_argument(
        "--retries",
        type=_not_negative,
        default=defaults.retries,
        help="Times to wait for a server that went away (0 disables).",
    )
    limits.add_argument(
        "--max-wait",
        type=_positive(float),
        default=defaults.max_wait,
        help="Seconds to wait for a server or a model that went away, in each outage.",
    )
    limits.add_argument(
        "--allow-reload",
        action="store_true",
        help="Reload the model if it is on this Mac and goes away, with the context and slots it had.",
    )
    limits.add_argument(
        "--chat-only", action="store_true", help="Chat requests only: never resume a reply from a raw prompt."
    )
    return ap


def _limits(args: argparse.Namespace) -> Limits:
    return Limits(
        max_rounds=args.max_rounds,
        max_compactions=args.max_compactions,
        max_recoveries=args.max_recoveries,
        answer_attempts=args.answer_attempts,
        retries=args.retries,
        max_wait=args.max_wait,
        first_token_timeout=args.timeout,
        idle_timeout=args.idle_timeout,
        answer_reserve=args.answer_reserve,
        context_limit=args.context_limit,
        max_segment=args.max_tokens,
        allow_reload=args.allow_reload,
        raw=not args.chat_only,
    )


def _read_task_file(path: pathlib.Path) -> str:
    """The task in `path`; a file that is missing, unreadable or not UTF-8, or one that would be refused as
    context, is a usage error."""
    if _is_blocked(path):
        raise UsageError(
            f"Refusing to send the task file {path}: secrets and original game data never go to a model."
        )
    try:
        return path.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError) as e:
        raise UsageError(f"Can't read the task file {path}: {e}") from e


def main(argv: list[str] | None = None) -> int:
    """Command-line entry point. Returns the process exit code."""
    ap = _parser()
    args = ap.parse_args(argv)
    try:
        if args.list_models:
            print("\n".join(_describe_models(Server())))
            return 0
        if args.task_file:
            task_text = _read_task_file(pathlib.Path(args.task_file))
            task_id = args.task_id or pathlib.Path(args.task_file).stem
        elif args.task:
            task_text, task_id = args.task, args.task_id
        else:
            ap.print_usage(sys.stderr)
            print("[delegate] give --task, --task-file or --list-models", file=sys.stderr)
            return EXIT_BAD_ARGUMENTS
        result = delegate(
            task_text,
            context_paths=args.context,
            model=args.model,
            out_path=args.out,
            task_id=task_id,
            temperature=args.temperature,
            extract=not args.raw,
            max_context_chars=args.max_context_chars,
            reasoning_effort=args.reasoning_effort,
            limits=_limits(args),
            expect_regex=args.expect_regex,
            expect_code_blocks=args.expect_code_blocks,
            fresh=args.fresh,
        )
    except UsageError as e:
        print(f"[delegate] ERROR: {e}", file=sys.stderr)
        return EXIT_BAD_ARGUMENTS
    except DelegationError as e:
        print(f"[delegate] ERROR: {e}", file=sys.stderr)
        return EXIT_NOT_SERVED
    print(json.dumps(result, indent=2))
    if result["validated"]:
        return 0
    print(f"[delegate] ERROR: {result['diagnostic']}", file=sys.stderr)
    return _failure_exit(result["failure"])


def _failure_exit(failure: str | None) -> int:
    """The exit code of a run that ended without a valid answer."""
    if failure == "unchecked":
        # The answer is kept; a pattern too slow to check it against is the caller's to fix.
        return EXIT_BAD_ARGUMENTS
    return EXIT_NOT_SERVED if failure in NOT_SERVED else EXIT_NO_ANSWER


if __name__ == "__main__":
    sys.exit(main())
