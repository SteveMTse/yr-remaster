"""A fake LM Studio for the delegation tests: its HTTP API before a scripted model that continues any prompt.

The model's whole reply to its task is fixed: reasoning made of numbered steps, then an answer. Every request
is answered from what its prompt already holds, the way a real model continues text: a raw prompt that ends
inside the reasoning gets the rest of it, one that resumes from notes gets the steps after the last one the
notes name, and a compaction request gets notes naming every step its reasoning reached. A prompt that doesn't
continue the reply exactly where it stopped gets HTTP 500 and is recorded as a violation, so a runner that
loses or garbles text fails its test. So are requests that would run past the window and requests to a model
that isn't loaded. Faults are injected per streamed request.
"""

from __future__ import annotations

import json
import math
import pathlib
import re
import socket
import sys
import threading
import time
from collections.abc import Iterator
from dataclasses import dataclass, field
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / "tools" / "llm"))

import answers
import compaction
import formats

CHARS_PER_TOKEN = 4
# Odd, so that the markers arrive split across events.
CHUNK_CHARS = 7
# Longer than any control token of the formats, to find one that a cut would fall inside.
LONGEST_TOKEN_CHARS = 32
OVERFLOW_MESSAGE = "The number of tokens to keep from the initial prompt is greater than the context length."
# oMLX refuses a prompt whose prefill would take more memory than it may use, often because another model is
# loaded beside ours; its advice ends by naming the context length, as an overflow's does.
MEMORY_GUARD_MESSAGE = (
    "oMLX prefill memory guard rejected this prompt: Prefill would require ~31.54 GB peak (current 31.03 GB"
    " + KV+SDPA 523.60 MB) but the prefill limit is 26.11 GB. Close other apps to free RAM, or reduce context"
    " length."
)
# The errors a request can be answered with instead of a reply: (status, message). A model still listed but
# not served (not-loaded404), LM Link's answer for a linked Mac that is asleep or off (http502), and oMLX's
# memory guard (memory400).
HTTP_FAULTS = {
    "http500": (500, "fake engine failure"),
    "overflow400": (400, OVERFLOW_MESSAGE),
    "memory400": (400, MEMORY_GUARD_MESSAGE),
    "not-loaded404": (404, "No models loaded. Please load a model in the developer page."),
    "http502": (502, "Bad Gateway"),
    "bad400": (400, "Invalid request: 'max_tokens' must be a positive integer"),
}
# How LM Studio maps a request's reasoning_effort onto a model's options.
API_TO_OPTION = {
    "none": "off",
    "minimal": "low",
    "low": "low",
    "medium": "high",
    "high": "high",
    "xhigh": "xhigh",
}
# Notes name this many finished steps one by one, and sum up the earlier ones in a line.
NOTES_DETAILED_STEPS = 10
SERVER_POLL_SECONDS = 0.02
LOOP_PARAGRAPH = (
    "Wait, let me check again whether the train crosses midnight; it does not, so the time stands.\n\n"
)
# The line looping notes repeat, long enough for the loop check to count its repeats as a loop.
NOTES_LOOP_LINE = "The timetable agrees with the arrival times so far.\n"
_STEP = re.compile(r"Step (\d+)")
_WORDS = (
    "train",
    "timetable",
    "arrival",
    "minutes",
    "hours",
    "departure",
    "platform",
    "carry",
    "total",
    "day",
)


def tokens(text: str) -> int:
    """The fake's tokenizer: four characters a token."""
    return math.ceil(len(text) / CHARS_PER_TOKEN)


def last_step(text: str) -> int:
    return max((int(n) for n in _STEP.findall(text)), default=0)


def free_port() -> int:
    """A port nothing listens on, for a server that is down."""
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        port: int = sock.getsockname()[1]
    return port


@dataclass
class Fault:
    """Something that goes wrong with one streamed request.

    kind: "drop" (the connection closes after `after_chars`), "stall" (no token for `stall_seconds` after
    `after_chars`), "error-event" (the engine reports an error after `after_chars`), one of HTTP_FAULTS (the
    request is answered with that error), "unload-after" (the model is unloaded once the reply is sent),
    "overcount" (usage claims a full window, as from an engine that generated past it), "overrun" (usage puts
    the reply's last `extra_tokens` tokens past the window), "heavy-prompt" (usage
    counts `extra_tokens` more prompt tokens than the prompt has, as from a server that counts more than we
    do), "reasoning-count" (a chat reply's usage counts `extra_tokens` more reasoning tokens than its
    reasoning has, or fewer when negative, as LM Studio's llama.cpp engine counted for replies that ended
    inside their reasoning), "reasoning-share" (a chat reply's usage counts a fifth of its reasoning's tokens,
    as LM Studio's oMLX engine counted for replies with an answer), "odd-finish" (the reply ends with a finish
    reason other than stop or length), "odd-delta" (a chat reply's first event carries a delta that isn't an
    object, before the reply as usual).
    """

    kind: str
    after_chars: int = 0
    stall_seconds: float = 2.5
    extra_tokens: int = 0


@dataclass
class Model:
    """The scripted model and how LM Studio has it loaded."""

    id: str = "coder"
    # The loaded instance's id when LM Studio names it apart from the model, as `coder:2` for a second load.
    instance: str | None = None
    engine: str = "mlx-llm"
    architecture: str = "qwen4_moe"
    window: int = 8192
    # The largest window the model supports, as /api/v0/models reports it; None when it says nothing.
    max_context: int | None = 262144
    parallel: int = 4
    options: tuple[str, ...] = ("off", "low", "high", "xhigh", "on")
    default: str = "high"
    loaded: bool = True
    steps: int = 12
    step_chars: int = 200
    answer: str = "The train arrives at 19:49.\n\n```python\nprint('19:49')\n```\n"
    # The reasoning ends in this many copies of one paragraph.
    loop_rounds: int = 0
    # The first chat reply ends after its reasoning, with no answer.
    first_reply_ends_early: bool = False
    # The notes' code section holds a code block of about this many characters (none when 0).
    notes_code_chars: int = 0
    # The answer ends its turn on the line break before its next closing fence this many times (once a reply).
    block_stops: int = 0
    # Text the second step of the reasoning quotes, such as one of the template's control tokens.
    quoted: str = ""
    # The reasoning each compaction reply thinks before its notes, when the request's option isn't "off".
    compaction_reasoning: str = ""
    # Whether the server reports a chat reply's reasoning tokens.
    reports_reasoning: bool = True
    # Each compaction reply's notes break off after their results into this many copies of one line.
    notes_loop: int = 0
    # Each compaction reply's notes quote `quoted` in their next step, as notes on a task about it would.
    notes_quote: bool = False

    def step(self, number: int) -> str:
        head = f"Step {number}: "
        seed = number * 7919
        words: list[str] = []
        while len(head) + len(" ".join(words)) < self.step_chars - 2:
            seed = (seed * 1103515245 + 12345) % 2**31
            words.append(_WORDS[seed % len(_WORDS)])
        text = (head + " ".join(words))[: self.step_chars - 2]
        if number == 2 and self.quoted:
            text = text[: self.step_chars - 3 - len(self.quoted)] + " " + self.quoted
        return text + "\n\n"

    def reasoning_from(self, first: int) -> str:
        steps = "".join(self.step(n) for n in range(first, self.steps + 1))
        return steps + LOOP_PARAGRAPH * self.loop_rounds

    def option(self, api_effort: Any) -> str:
        """The model option a request's reasoning_effort selects."""
        if api_effort is None:
            return self.default
        option = API_TO_OPTION.get(str(api_effort), self.default)
        if option in self.options:
            return option
        return "off" if option == "off" else self.default


@dataclass
class Request:
    """One request the fake received."""

    path: str
    kind: str
    payload: dict[str, Any]
    prompt_tokens: int


@dataclass
class FakeLMStudio:
    """The fake server. `start()` serves it on 127.0.0.1; tests read `requests` and `violations`."""

    model: Model = field(default_factory=Model)
    faults: dict[int, Fault] = field(default_factory=dict)
    # Answers for the answer passes, in order (the last repeats); empty: the model's own answer.
    answers: list[str] = field(default_factory=list)
    # Added to the chat prompt count, to break the raw rendering's parity check.
    chat_count_offset: int = 0
    # False: the chat prompt count's reply has no usage, as from a server that doesn't count.
    count_usage: bool = True
    # Not 200: the raw prompt's count (the parity check) is answered with this error status.
    parity_status: int = 200
    # Errors the next parity checks are answered with, (status, message) one each, before they are answered as
    # usual.
    parity_errors: list[tuple[int, str]] = field(default_factory=list)
    # The compaction replies that come back empty, counted from 1.
    empty_compactions: set[int] = field(default_factory=set)
    has_v1: bool = True
    has_v0: bool = True
    requests: list[Request] = field(default_factory=list)
    violations: list[str] = field(default_factory=list)
    streams: int = 0
    compactions: int = 0
    answer_passes: int = 0
    chat_replies: int = 0
    block_stops_made: int = 0
    url: str = ""

    def __post_init__(self) -> None:
        self._lock = threading.Lock()
        self._server: ThreadingHTTPServer | None = None
        # The answer the reply in progress has; None until an answer pass picks one.
        self._answer: str | None = None

    # ------------------------------------------------------------------ serving

    def start(self, port: int = 0) -> str:
        fake = self

        class Handler(BaseHTTPRequestHandler):
            def log_message(self, *args: Any) -> None:
                pass

            def do_GET(self) -> None:
                fake.get(self)

            def do_POST(self) -> None:
                fake.post(self)

        self._server = ThreadingHTTPServer(("127.0.0.1", port), Handler)
        # A short poll keeps stop() quick: shutdown() waits for the serving loop's next poll.
        threading.Thread(target=self._server.serve_forever, args=(SERVER_POLL_SECONDS,), daemon=True).start()
        self.url = f"http://127.0.0.1:{self._server.server_address[1]}"
        return self.url

    def stop(self) -> None:
        if self._server is not None:
            self._server.shutdown()
            self._server.server_close()

    def streamed(self, kind: str | None = None) -> list[Request]:
        """The streamed requests, of one kind or all."""
        return [r for r in self.requests if r.payload.get("stream") is not False and (kind in (None, r.kind))]

    # ------------------------------------------------------------------ the model

    @property
    def fmt(self) -> formats.PromptFormat:
        return formats.GEMMA4 if self.model.architecture == "gemma4" else formats.QWEN4

    @property
    def visible(self) -> bool:
        return self.model.engine == "mlx-llm"

    def render(self, system: str, user: str, option: str) -> str:
        if option == "off":
            return self.fmt.render_chat(system, user, "off" if self.fmt is formats.QWEN4 else "")
        return self.fmt.chat(system, user, option)

    def generation_start(self) -> str:
        """Where a raw prompt's reply begins: the template's opening of the model's turn and of its reasoning.

        Built from the format, so this file never quotes a turn token: sent to a model as context, one would
        cut its prompt there.
        """
        chat = self.fmt.chat("", "", next(iter(self.fmt.effort_words)))
        turn_end = self.fmt.end_of_turn + "\n"
        return chat[chat.rindex(turn_end) + len(turn_end) :] + self.fmt.reasoning_open

    @property
    def current_answer(self) -> str:
        return self.model.answer if self._answer is None else self._answer

    def next_answer(self) -> str:
        self.answer_passes += 1
        if self.answers:
            self._answer = self.answers[min(self.answer_passes, len(self.answers)) - 1]
        return self.current_answer

    def notes(self, user: str) -> str:
        earlier = user.split("# EARLIER NOTES\n", 1)[1].split("\n\n# NEW REASONING\n", 1)[0]
        new = user.split("# NEW REASONING\n", 1)[1].split("\n\n# YOUR REPLY\n", 1)[0]
        done = max(last_step(earlier), last_step(new))
        first = max(1, done - NOTES_DETAILED_STEPS + 1)
        lines = [f"Steps 1 to {first - 1} are done and agree with the timetable."] if first > 1 else []
        lines += [
            f"Step {n} done: the timetable agrees with the arrival time worked out so far; nothing carries "
            "over to the next hour."
            for n in range(first, done + 1)
        ]
        results = "## Results\n" + "\n".join(lines)
        if self.model.notes_loop:
            return f"{results}\n{NOTES_LOOP_LINE * self.model.notes_loop}"
        return (
            results + "\n\n## Assumptions and constraints\nNone.\n\n## Rejected\nNone.\n\n"
            f"## Open problems and next step\nContinue with step {done + 1}{self.notes_quote()}.\n\n"
            f"## Code\n{self.notes_code()}\n"
        )

    def notes_quote(self) -> str:
        return f", which quotes {self.model.quoted}" if self.model.notes_quote else ""

    def notes_code(self) -> str:
        if not self.model.notes_code_chars:
            return "(none)"
        lines, size, n = [], 0, 0
        while size < self.model.notes_code_chars:
            lines.append(f"timetable.append(arrival({n}))  # stop {n} of the line\n")
            size, n = size + len(lines[-1]), n + 1
        return "```python\n" + "".join(lines) + "```"

    def chat_reply(self, payload: dict[str, Any]) -> tuple[str, str, str, int]:
        """(kind, reasoning, answer, prompt tokens) of a streamed chat request."""
        system, user = (str(m["content"]) for m in payload["messages"])
        option = self.model.option(payload.get("reasoning_effort"))
        prompt_tokens = tokens(self.render(system, user, option))
        thinking = option != "off"
        if system == compaction.SYSTEM:
            self.compactions += 1
            if self.compactions in self.empty_compactions:
                return "compaction", "", "", prompt_tokens
            reasoning = self.model.compaction_reasoning if thinking else ""
            return "compaction", reasoning, self.notes(user), prompt_tokens
        if compaction.CHAT_ANSWER_NOW in user:
            return "answer-pass-chat", "", self.answer_from(self.next_answer(), 0), prompt_tokens
        if compaction.CHAT_NOTES in user:
            done = last_step(user.split(compaction.CHAT_NOTES, 1)[1])
            reasoning = self.model.reasoning_from(done + 1) if thinking else ""
            return "restart", reasoning, self.answer_from(self.current_answer, 0), prompt_tokens
        self.chat_replies += 1
        ends_early = self.model.first_reply_ends_early and self.chat_replies == 1
        reasoning = self.model.reasoning_from(1) if thinking else ""
        return (
            "chat",
            reasoning,
            "" if ends_early else self.answer_from(self.current_answer, 0),
            prompt_tokens,
        )

    def raw_reply(self, prompt: str) -> tuple[str, str] | None:
        """(kind, text) of a streamed raw request; None when the prompt doesn't continue the reply."""
        start = prompt.find(self.generation_start())
        if start < 0:
            return None
        generated = prompt[start + len(self.generation_start()) :]
        close, end = self.fmt.reasoning_close, self.fmt.end_of_turn if self.visible else ""
        if self.fmt.control_token.search(generated.replace(close, "", 1)):
            self.violations.append("a raw prompt that quotes a control token in the reply it continues")
        if self.model.quoted:
            # The runner sends what the model quoted back as a stand-in; the model reads it as what it wrote.
            generated = generated.replace(self.fmt.defused(self.model.quoted), self.model.quoted)
        if close in generated:
            answer_so_far = generated.rsplit(close, 1)[1]
            kind = "answer-pass" if not answer_so_far else "raw-answer"
            target = self.next_answer() if kind == "answer-pass" else self.current_answer
            if not target.startswith(answer_so_far):
                return None
            return kind, self.answer_from(target, len(answer_so_far)) + end
        notes_end = generated.rfind(compaction.NOTES_CLOSE)
        if notes_end >= 0:
            rest = self.model.reasoning_from(last_step(generated[:notes_end]) + 1)
            partial = generated[notes_end + len(compaction.NOTES_CLOSE) :]
        else:
            rest, partial = self.model.reasoning_from(1), generated
        full = rest + (close if self.visible else "") + self.current_answer + end
        if not full.startswith(partial):
            return None
        return "raw-reasoning", full[len(partial) :]

    def answer_from(self, target: str, written: int) -> str:
        """What the model writes of `target` after its first `written` characters.

        While its block_stops last, the model ends its turn on the line break before the next closing fence.
        """
        if self.block_stops_made < self.model.block_stops:
            for line_start in _closing_fence_lines(target):
                if line_start > written:
                    self.block_stops_made += 1
                    return target[written : line_start - 1]
        return target[written:]

    # ------------------------------------------------------------------ HTTP

    def get(self, h: BaseHTTPRequestHandler) -> None:
        m = self.model
        if h.path == "/v1/models":
            self.send_json(h, {"data": [{"id": m.id}]})
        elif h.path == "/api/v0/models" and self.has_v0:
            entry: dict[str, Any] = {"id": m.id, "state": "loaded" if m.loaded else "not-loaded"}
            if m.max_context is not None:
                entry["max_context_length"] = m.max_context
            if m.loaded:
                entry["loaded_context_length"] = m.window
            self.send_json(h, {"data": [entry]})
        elif h.path == "/api/v1/models" and self.has_v1:
            instance = {
                "id": m.instance or m.id,
                "engine": m.engine,
                "config": {"context_length": m.window, "parallel": m.parallel},
            }
            self.send_json(
                h,
                {
                    "models": [
                        {
                            "key": m.id,
                            "architecture": m.architecture,
                            "capabilities": {
                                "reasoning": {"allowed_options": list(m.options), "default": m.default}
                            },
                            "loaded_instances": [instance] if m.loaded else [],
                        }
                    ]
                },
            )
        else:
            self.send_json(h, {"error": "not found"}, 404)

    def post(self, h: BaseHTTPRequestHandler) -> None:
        payload: dict[str, Any] = json.loads(h.rfile.read(int(h.headers["Content-Length"])))
        with self._lock:
            self.serve(h, payload)

    def serve(self, h: BaseHTTPRequestHandler, payload: dict[str, Any]) -> None:
        m, chat = self.model, h.path == "/v1/chat/completions"
        if not m.loaded:
            self.violations.append(f"{h.path} sent to a model that isn't loaded")
            self.send_json(h, {"error": "Model not loaded"}, 404)
            return
        if payload.get("stream") is False:
            self.serve_count(h, payload, chat=chat)
            return
        if chat:
            quoted = self.model.quoted
            if quoted and any(quoted in str(msg["content"]) for msg in payload["messages"]):
                self.violations.append("a chat that sends back a control token the model quoted")
            kind, reasoning, answer, prompt_tokens = self.chat_reply(payload)
        else:
            raw = self.raw_reply(str(payload["prompt"]))
            prompt_tokens = tokens(str(payload["prompt"]))
            if raw is None:
                self.requests.append(Request(h.path, "garbled", payload, prompt_tokens))
                self.violations.append("a raw prompt that doesn't continue the reply")
                self.send_json(h, {"error": "fake model: the prompt doesn't continue the reply"}, 500)
                return
            kind, reasoning, answer = raw[0], raw[1], ""
        self.requests.append(Request(h.path, kind, payload, prompt_tokens))
        if prompt_tokens > m.window:
            self.send_json(h, {"error": OVERFLOW_MESSAGE}, 400)
            return
        if int(payload["max_tokens"]) < 1:
            self.violations.append(f"{kind}: max_tokens {payload['max_tokens']}")
        if prompt_tokens + int(payload["max_tokens"]) > m.window:
            self.violations.append(f"{kind}: {prompt_tokens} + {payload['max_tokens']} is past the window")
        self.streams += 1
        fault = self.faults.get(self.streams)
        if fault is not None and fault.kind in HTTP_FAULTS:
            status, message = HTTP_FAULTS[fault.kind]
            self.send_json(h, {"error": message}, status)
            return
        self.send_stream(
            h,
            chat=chat,
            reasoning=reasoning,
            answer=answer,
            prompt_tokens=prompt_tokens,
            max_tokens=int(payload["max_tokens"]),
            fault=fault,
        )
        if fault is not None and fault.kind == "unload-after":
            m.loaded = False

    def serve_count(self, h: BaseHTTPRequestHandler, payload: dict[str, Any], *, chat: bool) -> None:
        if chat:
            system, user = (str(msg["content"]) for msg in payload["messages"])
            option = self.model.option(payload.get("reasoning_effort"))
            count = tokens(self.render(system, user, option)) + self.chat_count_offset
            self.requests.append(Request(h.path, "count", payload, count))
            if count > self.model.window:
                self.send_json(h, {"error": OVERFLOW_MESSAGE}, 400)
                return
            if not self.count_usage:
                self.send_json(h, {"choices": [{"text": "", "finish_reason": "length"}]})
                return
        else:
            count = tokens(str(payload["prompt"]))
            self.requests.append(Request(h.path, "parity", payload, count))
            status, message = (
                self.parity_errors.pop(0) if self.parity_errors else (self.parity_status, "Invalid request")
            )
            if status != 200:
                self.send_json(h, {"error": message}, status)
                return
        self.send_json(
            h, {"choices": [{"text": "", "finish_reason": "length"}], "usage": {"prompt_tokens": count}}
        )

    def send_json(self, h: BaseHTTPRequestHandler, obj: dict[str, Any], code: int = 200) -> None:
        body = json.dumps(obj).encode()
        h.send_response(code)
        h.send_header("Content-Type", "application/json")
        h.send_header("Content-Length", str(len(body)))
        h.end_headers()
        h.wfile.write(body)

    def send_stream(
        self,
        h: BaseHTTPRequestHandler,
        *,
        chat: bool,
        reasoning: str,
        answer: str,
        prompt_tokens: int,
        max_tokens: int,
        fault: Fault | None,
    ) -> None:
        budget = max_tokens * CHARS_PER_TOKEN
        shown_reasoning = cut_between_tokens(reasoning, budget, self.fmt.control_token)
        shown_answer = cut_between_tokens(
            answer, max(0, budget - len(shown_reasoning)), self.fmt.control_token
        )
        finish = (
            "stop" if len(shown_reasoning) + len(shown_answer) == len(reasoning) + len(answer) else "length"
        )
        h.send_response(200)
        h.send_header("Content-Type", "text/event-stream")
        h.end_headers()
        sent = 0
        try:
            if chat and fault is not None and fault.kind == "odd-delta":
                _write(h, {"choices": [{"index": 0, "delta": "noise"}]})
            for section, piece in _pieces(shown_reasoning, shown_answer):
                if (
                    fault is not None
                    and fault.kind in ("drop", "stall", "error-event")
                    and sent >= fault.after_chars
                ):
                    self.break_stream(h, fault)
                    return
                delta = {"reasoning_content" if section == "reasoning" else "content": piece}
                event = (
                    {"choices": [{"index": 0, "delta": delta}]} if chat else {"choices": [{"text": piece}]}
                )
                _write(h, event)
                sent += len(piece)
            if fault is not None and fault.kind == "odd-finish":
                finish = "content_filter"
            last = (
                {"index": 0, "delta": {}, "finish_reason": finish}
                if chat
                else {"text": "", "finish_reason": finish}
            )
            _write(h, {"choices": [last]})
            completion = tokens(shown_reasoning + shown_answer)
            usage: dict[str, Any] = {"prompt_tokens": prompt_tokens, "completion_tokens": completion}
            if fault is not None and fault.kind == "overcount":
                usage["prompt_tokens"] = self.model.window
            if fault is not None and fault.kind == "overrun":
                usage["prompt_tokens"] = self.model.window - completion + fault.extra_tokens
            if fault is not None and fault.kind == "heavy-prompt":
                usage["prompt_tokens"] += fault.extra_tokens
            if chat and self.model.reports_reasoning:
                counted = tokens(shown_reasoning)
                if fault is not None and fault.kind == "reasoning-count":
                    counted += fault.extra_tokens
                if fault is not None and fault.kind == "reasoning-share":
                    counted //= 5
                usage["completion_tokens_details"] = {"reasoning_tokens": counted}
            _write(h, {"choices": [], "usage": usage})
            h.wfile.write(b"data: [DONE]\n\n")
            h.wfile.flush()
        except (BrokenPipeError, ConnectionResetError):
            return

    def break_stream(self, h: BaseHTTPRequestHandler, fault: Fault) -> None:
        if fault.kind == "error-event":
            _write(h, {"error": {"message": "Metal: command buffer failed, out of memory"}})
        elif fault.kind == "stall":
            time.sleep(fault.stall_seconds)
            _write(h, {"choices": [{"text": "late"}]})
        # A drop: return without the last event; the connection closes.


def cut_between_tokens(text: str, budget: int, control_token: re.Pattern[str]) -> str:
    """`text` cut to `budget` characters, but not inside a control token: a server cuts between tokens."""
    for match in control_token.finditer(text, max(0, budget - LONGEST_TOKEN_CHARS)):
        if match.start() >= budget:
            break
        if match.end() > budget:
            return text[: match.start()]
    return text[:budget]


def _closing_fence_lines(text: str) -> Iterator[int]:
    """Where each line that closes a code block in `text` starts (the fake's lines end in line feeds)."""
    start, fence = 0, None
    for line, after in answers.fence_states(text):
        if fence is not None and after is None:
            yield start
        fence = after
        start += len(line) + 1


def _pieces(reasoning: str, answer: str) -> Iterator[tuple[str, str]]:
    for section, text in (("reasoning", reasoning), ("answer", answer)):
        for start in range(0, len(text), CHUNK_CHARS):
            yield section, text[start : start + CHUNK_CHARS]


def _write(h: BaseHTTPRequestHandler, event: dict[str, Any]) -> None:
    h.wfile.write(b"data: " + json.dumps(event).encode() + b"\n\n")
    h.wfile.flush()
