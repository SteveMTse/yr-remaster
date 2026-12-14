#!/usr/bin/env python3
"""Delegate a bounded coding task to a local model served by LM Studio.

Claude Code stays in charge: it writes the task spec, calls this tool, then
reviews, builds and tests whatever comes back. The local model never writes
into the source tree directly; its answer lands in .delegation/out/ and Claude
Code decides what (if anything) to copy into the repo.

Standard library only, so it runs with any Python 3.11+.

Examples
--------
  # What models can LM Studio serve right now?
  python3 tools/llm/delegate.py --list-models

  # Delegate a task described in a file, with two context files
  python3 tools/llm/delegate.py \
      --task-file .delegation/tasks/0007-guardian-gi-yaml.md \
      --context mods/yr/rules/allied-infantry.yaml docs/FEATURES.md \
      --out .delegation/out/0007-guardian-gi.yaml

  # Quick one-liner task, waiting out a server that is still coming back up
  python3 tools/llm/delegate.py --task "Write NUnit tests for ..." \
      --context path/to/File.cs --retries 20

Environment
-----------
  LMSTUDIO_BASE_URL   default http://localhost:1234 (a trailing /v1 is tolerated)
  LMSTUDIO_MODEL      default model id (as shown by --list-models)
  LMSTUDIO_API_TOKEN  only if "Require Authentication" is on in LM Studio

Power cuts
----------
  A power cut takes down the Mac mini, which has no battery, and its server with it. When it
  comes back, the server holds no loaded model, and for a few minutes its .local name may not
  resolve. A delegation therefore checks the server before sending (--list-models shows what each
  one has loaded) and retries one that cannot be reached, or that went away in the middle of an
  answer, with waits of 10, 20, 40 … seconds, up to --retries times. Only those failures are
  retried: a model that is not loaded, a prompt too large for the loaded context or an HTTP error
  is refused at once, since waiting would not change it. Answers are written through a temporary
  file, so a delegation whose log has no summary was interrupted before it saved anything and is
  simply run again.

Exit codes: 0 ok, 1 bad arguments, 2 LM Studio unreachable after its retries, or errored.
"""

from __future__ import annotations

import argparse
import datetime as _dt
import hashlib
import http.client
import json
import math
import os
import pathlib
import re
import sys
import time
import urllib.error
import urllib.request
from dataclasses import dataclass
from typing import Any

REPO_ROOT = pathlib.Path(__file__).resolve().parents[2]
DELEGATION_DIR = REPO_ROOT / ".delegation"
DEFAULT_BASE_URL = "http://localhost:1234"
DEFAULT_MAX_CONTEXT_CHARS = 120_000
# A Mac that lost power needs a few minutes to come back with its model loaded.
DEFAULT_RETRIES = 6
RETRY_BASE_SECONDS = 10
RETRY_MAX_SECONDS = 300
CHARS_PER_TOKEN = 3.5

# Files that must never be sent to any model, local or not.
BLOCKED_NAME_PATTERNS = [
    re.compile(r"(^|/)\.env(\..*)?$"),
    re.compile(r"\.(mix|csf|shp|vxl|hva|tmp|aud|bik|bag|idx|pal)$", re.IGNORECASE),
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

# The values LM Studio accepts for "reasoning_effort" (OpenAI's, plus "none").
REASONING_EFFORTS = ("none", "low", "medium", "high")
_THINK_RE = re.compile(r"\A\s*<think>.*?</think>", re.DOTALL | re.IGNORECASE)
_FENCE_RE = re.compile(r"```[^\n`]*\n(.*?)```", re.DOTALL)


class DelegationError(RuntimeError):
    """LM Studio is unreachable, returned an error, or the request is invalid."""


class ServerUnreachable(DelegationError):
    """The server did not answer at all: down, restarting, or its name does not resolve.

    The only failure worth retrying; everything else means waiting would change nothing.
    """


class HttpStatusError(DelegationError):
    """LM Studio answered with an HTTP error status."""

    def __init__(self, message: str, *, status: int) -> None:
        super().__init__(message)
        self.status = status


@dataclass(frozen=True)
class Completion:
    """The parts of an LM Studio chat completion that the tool uses."""

    text: str
    finish_reason: str | None
    usage: dict[str, Any]
    seconds: float
    # Reasoning models put their thinking here, separate from the answer.
    reasoning: str = ""


# --------------------------------------------------------------------------- HTTP


def _base_url() -> str:
    url = os.environ.get("LMSTUDIO_BASE_URL", DEFAULT_BASE_URL).rstrip("/")
    return url.removesuffix("/v1")


def _headers() -> dict[str, str]:
    headers = {"Content-Type": "application/json"}
    token = os.environ.get("LMSTUDIO_API_TOKEN")
    if token:
        headers["Authorization"] = f"Bearer {token}"
    return headers


def _http_json(
    method: str, path: str, payload: dict[str, Any] | None = None, timeout: float = 30
) -> dict[str, Any]:
    url = _base_url() + path
    data = json.dumps(payload).encode("utf-8") if payload is not None else None
    req = urllib.request.Request(url, data=data, headers=_headers(), method=method)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            parsed: Any = json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        body = e.read().decode("utf-8", errors="replace")[:2000]
        raise HttpStatusError(f"LM Studio returned HTTP {e.code} for {path}: {body}", status=e.code) from e
    except http.client.IncompleteRead as e:
        raise ServerUnreachable(
            f"LM Studio at {_base_url()} went away in the middle of its answer to {path} ({e})."
        ) from e
    except OSError as e:  # urllib wraps most in URLError, but not a connection lost mid-answer
        reason = getattr(e, "reason", None)
        if isinstance(e, TimeoutError) or isinstance(reason, TimeoutError):
            raise DelegationError(
                f"LM Studio at {_base_url()} took longer than {timeout:g} seconds to answer {path}."
            ) from e
        raise ServerUnreachable(
            f"Cannot reach LM Studio at {_base_url()} ({e}). Start it with `lms server start` "
            "or the Developer tab's server switch, and check LMSTUDIO_BASE_URL."
        ) from e
    if not isinstance(parsed, dict):
        raise DelegationError(f"Unexpected non-object JSON from LM Studio for {path}.")
    return parsed


def list_models() -> list[str]:
    """Return the model ids LM Studio can serve."""
    data = _http_json("GET", "/v1/models")
    return [str(m["id"]) for m in data.get("data", []) if isinstance(m, dict) and m.get("id")]


@dataclass(frozen=True)
class ModelState:
    """One model as LM Studio's own API reports it, with its load state and context lengths."""

    id: str
    state: str
    loaded_context: int | None
    max_context: int | None


def _optional_int(value: Any) -> int | None:
    """Return `value` when LM Studio sent an integer, else None (missing or of another type)."""
    if not isinstance(value, int):
        return None
    return value


def model_states() -> list[ModelState] | None:
    """Return every model the server knows about; None when it has no /api/v0/models API."""
    try:
        data = _http_json("GET", "/api/v0/models", timeout=10)
    except HttpStatusError as e:
        if e.status == http.HTTPStatus.NOT_FOUND:
            return None
        raise
    states: list[ModelState] = []
    for entry in data.get("data") or []:
        if not isinstance(entry, dict) or not entry.get("id"):
            continue
        states.append(
            ModelState(
                id=str(entry["id"]),
                state=str(entry.get("state", "")),
                loaded_context=_optional_int(entry.get("loaded_context_length")),
                max_context=_optional_int(entry.get("max_context_length")),
            )
        )
    return states


def _complete(
    model: str,
    user_content: str,
    *,
    temperature: float,
    max_tokens: int,
    timeout: float,
    reasoning_effort: str | None = None,
) -> Completion:
    payload: dict[str, Any] = {
        "model": model,
        "messages": [
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": user_content},
        ],
        "temperature": temperature,
        "max_tokens": max_tokens,
        "stream": False,
    }
    if reasoning_effort is not None:
        payload["reasoning_effort"] = reasoning_effort
    started = time.monotonic()
    resp = _http_json("POST", "/v1/chat/completions", payload, timeout=timeout)
    seconds = round(time.monotonic() - started, 1)
    try:
        choice = resp["choices"][0]
        text = str(choice["message"]["content"] or "")
        reasoning = str(choice["message"].get("reasoning_content") or "")
        finish = choice.get("finish_reason")
    except (KeyError, IndexError, TypeError) as e:
        raise DelegationError(f"Unexpected response shape from LM Studio: {json.dumps(resp)[:1000]}") from e
    usage = resp.get("usage") or {}
    return Completion(text=text, finish_reason=finish, usage=usage, seconds=seconds, reasoning=reasoning)


# --------------------------------------------------------------------------- Context


def _is_blocked(path: pathlib.Path) -> bool:
    s = path.as_posix()
    return any(p.search(s) for p in BLOCKED_NAME_PATTERNS)


def _read_text(path: pathlib.Path) -> str:
    raw = path.read_bytes()
    if b"\x00" in raw[:8192]:
        raise DelegationError(f"{path} looks binary; only text files can be context.")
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
            raise DelegationError(f"Refusing to send {p}: secrets or original game data are never context.")
        if not path.exists():
            raise DelegationError(f"Context file not found: {p}")
        if path.is_dir():
            raise DelegationError(f"Context path is a directory, list files instead: {p}")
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
    """Return (code, number_of_blocks). With several blocks, keep them all, in order."""
    blocks = _FENCE_RE.findall(text)
    if not blocks:
        return text.strip() + "\n", 0
    return "".join(b.rstrip() + "\n" for b in blocks), len(blocks)


def _warnings(
    output: str, completion: Completion, n_blocks: int, manifest: list[dict[str, Any]]
) -> list[str]:
    warnings = []
    if not strip_thinking(completion.text):
        what = "only reasoning (see the raw file)" if completion.reasoning.strip() else "nothing at all"
        warnings.append(f"The model returned no answer, {what}. Retry, or split the task.")
    if completion.finish_reason == "length":
        warnings.append(
            "Output hit max_tokens and is probably cut off. Raise --max-tokens or split the task."
        )
    if "TODO(delegate)" in output:
        warnings.append("Model left TODO(delegate) markers: it lacked context for some parts.")
    if n_blocks == 0:
        warnings.append("No fenced code block found; saved the whole answer.")
    if any(m["truncated"] for m in manifest):
        warnings.append("Some context was truncated to fit the budget.")
    return warnings


# --------------------------------------------------------------------------- Main operation


def _task_id(task_text: str) -> str:
    stamp = _dt.datetime.now().strftime("%Y%m%d-%H%M%S")
    digest = hashlib.blake2s(task_text.encode("utf-8"), digest_size=3).hexdigest()
    return f"{stamp}-{digest}"


def _resolve_model(model: str | None) -> str:
    model = model or os.environ.get("LMSTUDIO_MODEL")
    if model:
        return model
    available = list_models()
    if not available:
        raise DelegationError("No model given and LM Studio lists none. Load a model first.")
    print(f"[delegate] LMSTUDIO_MODEL not set; using first listed model: {available[0]}", file=sys.stderr)
    return available[0]


def estimated_tokens(chars: int) -> int:
    """Rough token count for `chars` characters, used to check the context window."""
    return math.ceil(chars / CHARS_PER_TOKEN)


def retry_delay(attempt: int) -> int:
    """Seconds to wait before the retry numbered `attempt`, counting from zero."""
    return min(RETRY_BASE_SECONDS << attempt, RETRY_MAX_SECONDS)


def _check_server(model: str, prompt_chars: int, max_tokens: int) -> None:
    """Refuse a delegation the server cannot honour, before sending it."""
    states = model_states()
    if states is None:
        return  # No /api/v0/models on this server; nothing to check.
    url = _base_url()
    listed = next((s for s in states if s.id == model), None)
    if listed is None:
        raise DelegationError(f"LM Studio at {url} has no model {model!r}; see --list-models.")
    if listed.state != "loaded":
        raise DelegationError(
            f"{model} is not loaded on {url} (it is {listed.state}), as after a restart. Load it in "
            "LM Studio, then run this again: a request would load it with default settings."
        )
    estimate = estimated_tokens(prompt_chars)
    loaded = listed.loaded_context
    if loaded is not None and estimate + max_tokens > loaded:
        if estimate >= loaded:
            raise DelegationError(
                f"The prompt alone (about {estimate} tokens) does not fit the {loaded} tokens "
                f"{model} is loaded with on {url}. Split the task, or load the model with a larger "
                "context."
            )
        raise DelegationError(
            f"The prompt (about {estimate} tokens) and --max-tokens {max_tokens} do not fit the "
            f"{loaded} tokens {model} is loaded with on {url}. Lower --max-tokens to "
            f"{loaded - estimate} or less, split the task, or load the model with a larger context."
        )


def _write_atomically(path: pathlib.Path, text: str) -> None:
    """Write `text` through a temporary file in the same folder, so no half answer is left."""
    partial = path.with_name(path.name + ".partial")
    partial.write_text(text, encoding="utf-8")
    partial.replace(path)


def _write_outputs(
    task_id: str, out_path: str | None, output: str, prompt: str, completion: Completion
) -> pathlib.Path:
    out_file = pathlib.Path(out_path) if out_path else DELEGATION_DIR / "out" / f"{task_id}.txt"
    if not out_file.is_absolute():
        out_file = REPO_ROOT / out_file
    out_file.parent.mkdir(parents=True, exist_ok=True)
    _write_atomically(out_file, output)

    raw_file = DELEGATION_DIR / "raw" / f"{task_id}.md"
    raw_file.parent.mkdir(parents=True, exist_ok=True)
    _write_atomically(
        raw_file,
        f"# Task {task_id}\n\n## Prompt\n\n{prompt}\n\n"
        f"## Reasoning\n\n{completion.reasoning}\n\n## Response\n\n{completion.text}\n",
    )
    return out_file


def _append_log(result: dict[str, Any]) -> None:
    log = DELEGATION_DIR / "log.jsonl"
    log.parent.mkdir(parents=True, exist_ok=True)
    entry = {"time": _dt.datetime.now().isoformat(timespec="seconds"), **result}
    with log.open("a", encoding="utf-8") as fh:
        fh.write(json.dumps(entry) + "\n")


def delegate(
    task_text: str,
    *,
    context_paths: list[str] | None = None,
    model: str | None = None,
    out_path: str | None = None,
    task_id: str | None = None,
    temperature: float = 0.2,
    max_tokens: int = 8192,
    extract: bool = True,
    timeout: float = 900,
    retries: int = DEFAULT_RETRIES,
    max_context_chars: int = DEFAULT_MAX_CONTEXT_CHARS,
    reasoning_effort: str | None = None,
) -> dict[str, Any]:
    """Send one task to LM Studio, save the answer under .delegation/, and return a summary.

    reasoning_effort, when given, asks a reasoning model to think less ("none" to answer at once):
    with a small context window, the thinking would otherwise use up the tokens meant for the code.
    A server that cannot be reached is retried `retries` times; see "Power cuts" above.
    """
    if not task_text.strip():
        raise DelegationError("Task text is empty.")
    task_id = task_id or _task_id(task_text)
    context_text, manifest = build_context(context_paths or [], max_context_chars)
    model = _resolve_model(model)

    prompt = f"# TASK\n{task_text.strip()}\n"
    if context_text:
        prompt += f"\n# CONTEXT FILES\n{context_text}"

    attempt = 0
    while True:
        try:
            _check_server(model, len(SYSTEM_PROMPT) + len(prompt), max_tokens)
            completion = _complete(
                model,
                prompt,
                temperature=temperature,
                max_tokens=max_tokens,
                timeout=timeout,
                reasoning_effort=reasoning_effort,
            )
            break
        except ServerUnreachable as error:
            if attempt >= retries:
                raise
            delay = retry_delay(attempt)
            print(
                f"[delegate] {error} Retrying in {delay:g} s (retry {attempt + 1} of {retries}).",
                file=sys.stderr,
            )
            time.sleep(delay)
            attempt += 1

    cleaned = strip_thinking(completion.text)
    output, n_blocks = extract_code(cleaned) if extract else (cleaned + "\n", -1)
    out_file = _write_outputs(task_id, out_path, output, prompt, completion)

    result: dict[str, Any] = {
        "task_id": task_id,
        "model": model,
        "reasoning_effort": reasoning_effort,
        "out": _display_path(out_file),
        "raw": _display_path(DELEGATION_DIR / "raw" / f"{task_id}.md"),
        "finish_reason": completion.finish_reason,
        "code_blocks": n_blocks,
        "seconds": completion.seconds,
        "retries_used": attempt,
        "prompt_tokens": completion.usage.get("prompt_tokens"),
        "completion_tokens": completion.usage.get("completion_tokens"),
        "context": manifest,
        "warnings": _warnings(output, completion, n_blocks if extract else 1, manifest),
    }
    _append_log(result)
    return result


def _parser() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(description="Delegate a bounded coding task to a local LM Studio model.")
    ap.add_argument(
        "--list-models", action="store_true", help="List model ids LM Studio can serve, then exit."
    )
    g = ap.add_mutually_exclusive_group()
    g.add_argument("--task", help="Task text.")
    g.add_argument("--task-file", help="Path to a markdown file holding the task spec.")
    ap.add_argument("--context", nargs="*", default=[], help="Text files to include as context.")
    ap.add_argument("--out", help="Where to write the answer (default .delegation/out/<task-id>.txt).")
    ap.add_argument("--task-id", help="Stable id for logs and file names.")
    ap.add_argument("--model", help="Model id (default $LMSTUDIO_MODEL, else the first listed).")
    ap.add_argument("--temperature", type=float, default=0.2)
    ap.add_argument("--max-tokens", type=int, default=8192)
    ap.add_argument("--max-context-chars", type=int, default=DEFAULT_MAX_CONTEXT_CHARS)
    ap.add_argument("--timeout", type=float, default=900, help="Seconds to wait for the answer.")
    ap.add_argument(
        "--retries",
        type=int,
        default=DEFAULT_RETRIES,
        help="Times to retry a server that cannot be reached (0 disables).",
    )
    ap.add_argument("--raw", action="store_true", help="Keep the whole answer instead of extracting code.")
    ap.add_argument(
        "--reasoning-effort",
        choices=REASONING_EFFORTS,
        help="Ask a reasoning model to think less; 'none' leaves a small context window to the answer.",
    )
    return ap


def main(argv: list[str] | None = None) -> int:
    """Command-line entry point. Returns the process exit code."""
    ap = _parser()
    args = ap.parse_args(argv)
    if args.retries < 0:
        ap.error("--retries must not be negative")
    try:
        if args.list_models:
            states = model_states()
            if states is None:  # No /api/v0/models; fall back to the ids alone.
                print("\n".join(list_models()))
            else:
                for state in states:
                    line = f"{state.id}  {state.state}"
                    if state.loaded_context is not None:
                        limit = "" if state.max_context is None else f" of {state.max_context}"
                        line += f"  {state.loaded_context}{limit} tokens"
                    print(line)
            return 0
        if args.task_file:
            task_text = pathlib.Path(args.task_file).read_text(encoding="utf-8")
            task_id = args.task_id or pathlib.Path(args.task_file).stem
        elif args.task:
            task_text, task_id = args.task, args.task_id
        else:
            ap.print_usage(sys.stderr)
            print("[delegate] give --task, --task-file or --list-models", file=sys.stderr)
            return 1
        result = delegate(
            task_text,
            context_paths=args.context,
            model=args.model,
            out_path=args.out,
            task_id=task_id,
            temperature=args.temperature,
            max_tokens=args.max_tokens,
            extract=not args.raw,
            timeout=args.timeout,
            retries=args.retries,
            max_context_chars=args.max_context_chars,
            reasoning_effort=args.reasoning_effort,
        )
    except DelegationError as e:
        print(f"[delegate] ERROR: {e}", file=sys.stderr)
        return 2
    print(json.dumps(result, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
