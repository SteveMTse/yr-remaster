"""Runs one delegation to its end: a complete, validated answer, or an explicit diagnostic.

docs/design/llm-continuation.md describes what this carries out. A task is a sequence of streamed requests
("segments"). After each one the runner looks at how it ended and picks the next step: continue the reasoning
or the answer from the exact token where it stopped, compact the reasoning into notes, ask for the answer, or
recover from a failure. It stops at an answer that passes validation, or at a limit with a diagnostic. Every
step is checkpointed, so a run that is killed resumes where it was.
"""

from __future__ import annotations

import dataclasses
import hashlib
import math
import pathlib
import re
import time
from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Any

import answers
import compaction
import host
from budget import MAX_NOTES, MIN_ANSWER_RESERVE, MIN_SEGMENT, Budget
from effort import API_EFFORT, choose_effort
from formats import PromptFormat, ReplySplitter, format_for
from lmstudio import DelegationError, HttpStatusError, LoadedModel, Server
from modelwatch import UNKNOWN_WINDOW, ModelWatch
from recovery import MODEL_OUTAGES, RESUMABLE_FAILURES, RunFailed, failure_kind, retry_delay
from runstate import EventLog, RunState, load_state, save_state

# The margin grows when the server counts more than we did, up to this share of the window: a count far off is
# an anomaly, and a larger margin would leave no room to work in.
MAX_MARGIN_DIVISOR = 8
# Characters per token assumed for text no server has counted: few, so that counts come out high.
SAFE_CHARS_PER_TOKEN = 3.0
CHECKPOINT_SECONDS = 10.0
LOOP_CHECK_CHARS = 400
# A server's count of a reply's reasoning tokens is taken only within this factor of the characters' share:
# LM Studio's oMLX engine counted about a fifth of them in chat replies that had an answer too.
REPORTED_REASONING_FACTOR = 2
# The end of each section a loop check looks at: room for the longest unit at an answer's count of rounds.
LOOP_TAIL_CHARS = answers.LOOP_MAX_PERIOD * answers.ANSWER_LOOP_REPEATS
TEMPERATURE_STEP = 0.2
MAX_TEMPERATURE = 1.5
MIN_BUDGET_SCALE = 0.125
MAX_EMPTY_SEGMENTS = 3
# Compactions in a row whose notes can't be used, empty or written past the window, before the run stops.
MAX_COMPACTION_FAILURES = 2
MAX_STALLED_COMPACTIONS = 2
# A reasoning loop is cut and compacted away; the next one ends the reasoning.
MAX_REASONING_LOOPS = 2
# How often one answer may go on from a line break after stopping inside an open code block.
MAX_STOP_NUDGES = 2
# Compute errors in a row before each request's budget is halved: a long generation can exhaust GPU memory.
COMPUTE_ERRORS_BEFORE_SHRINKING = 2
# What a run that no longer fits its model's window says it can do: it fails as "outgrown", which keeps it.
RESUME_IN_A_LARGER_WINDOW = (
    "The same command goes on with the run once the model is loaded with a larger window; or split the task."
)
# What a run that reached a limit says it can do: it keeps its work, for a rerun with the limit raised.
RAISE_TO_GO_ON = "A rerun with the limit raised goes on from here; one without starts over."
# Requests in a row that must succeed before a halved budget is doubled back, after its first halving.
RESTORE_AFTER = 4
# The requests that take up the reasoning or the answer where an earlier one stopped: from its last token in
# a raw prompt, or from the notes in a new chat, which is how a run without raw prompts goes on.
CONTINUATIONS = frozenset({"reasoning", "answer", "restart"})
# Engines whose raw replies show the reasoning's close marker and the end of turn. llama.cpp drops special
# tokens from raw text, so where its reply turned from reasoning to answer can't be seen there.
VISIBLE_MARKER_ENGINES = frozenset({"mlx-llm"})
# Failures that last only a while, whatever the request: the model away, or the memory its prefill needs held
# by another model. They are waited out, and say nothing about the request that met them.
_PASSING_FAILURES = MODEL_OUTAGES | {"memory"}


class _CompactionFailed(Exception):
    """A compaction whose notes can't be used, and why."""

    def __init__(self, reason: str) -> None:
        super().__init__(reason)
        self.reason = reason


@dataclass(frozen=True)
class Limits:
    """What bounds a run. Every field is a command-line flag of delegate.py."""

    max_rounds: int = 40
    max_compactions: int = 12
    max_recoveries: int = 24
    answer_attempts: int = 3
    retries: int = 30
    max_wait: float = 7200.0
    first_token_timeout: float = 3600.0
    idle_timeout: float = 600.0
    answer_reserve: int | None = None
    context_limit: int | None = None
    max_segment: int | None = None
    allow_reload: bool = False
    raw: bool = True


@dataclass(frozen=True)
class Task:
    """One delegation: the chat to send, and what its answer must satisfy."""

    system: str
    user: str
    # The task text alone, without the context files: compaction sends it for reference.
    task: str
    model: str
    effort: str = "max"
    temperature: float = 0.2
    expect_regex: tuple[re.Pattern[str], ...] = ()
    expect_code_blocks: int = 0
    # The paths of the context files in `user`, which a compaction request leaves out and names.
    files: tuple[str, ...] = ()

    def digest(self) -> str:
        """Identifies the chat, so a checkpoint resumes only the run it came from."""
        text = "\x00".join((self.system, self.user, self.model, self.effort))
        return hashlib.sha256(text.encode("utf-8")).hexdigest()


@dataclass(frozen=True)
class RunResult:
    """How a run ended."""

    answer: str
    reasoning: str
    notes: str
    validated: bool
    failure: str | None
    diagnostic: str
    problems: tuple[str, ...]
    effort: str | None
    rounds: int
    continuations: int
    compactions: int
    recoveries: int
    answer_attempts: int
    totals: dict[str, int]
    peak_context: float
    prompt_tokens: int | None
    warnings: tuple[str, ...] = ()


@dataclass(frozen=True)
class _Prompt:
    """A request's prompt in tokens: what the server counted, and the model's text that the run sends back,
    counted from the replies that wrote it, which the margin allows for."""

    counted: int
    fed: int

    @property
    def tokens(self) -> int:
        return self.counted + self.fed


@dataclass
class _Segment:
    """What one streamed request produced, gathered without copying the whole text on every event."""

    kind: str
    chat: bool
    reasoning_base: str
    answer_base: str
    reasoning_parts: list[str] = field(default_factory=list)
    answer_parts: list[str] = field(default_factory=list)
    finish: str | None = None
    usage: dict[str, Any] = field(default_factory=dict)
    looped: str | None = None
    # The engine generated past the window, losing the start of the context.
    overflowed: bool = False
    reasoning_tail: str = ""
    answer_tail: str = ""
    unchecked: int = 0

    def reasoning(self) -> str:
        return self.reasoning_base + "".join(self.reasoning_parts)

    def answer(self) -> str:
        return self.answer_base + "".join(self.answer_parts)

    def new_chars(self) -> tuple[int, int]:
        return sum(map(len, self.reasoning_parts)), sum(map(len, self.answer_parts))

    def add(self, reasoning: str, answer: str) -> None:
        """Take new text; if its section now ends in a loop, cut the loop off and set `looped`."""
        if reasoning:
            self.reasoning_parts.append(reasoning)
            self.reasoning_tail = (self.reasoning_tail + reasoning)[-LOOP_TAIL_CHARS:]
        if answer:
            self.answer_parts.append(answer)
            self.answer_tail = (self.answer_tail + answer)[-LOOP_TAIL_CHARS:]
        self.unchecked += len(reasoning) + len(answer)
        if self.unchecked < LOOP_CHECK_CHARS:
            return
        self.unchecked = 0
        for section, tail in (("answer", self.answer_tail), ("reasoning", self.reasoning_tail)):
            cut = _loop_in(section, tail)
            if cut is not None:
                parts = self.reasoning_parts if section == "reasoning" else self.answer_parts
                text = "".join(parts)
                parts[:] = [text[: max(0, len(text) - (len(tail) - cut))]]
                self.looped = section
                return


def _loop_in(section: str, tail: str) -> int | None:
    """Where to cut the end of a reply's `section` if it ends in a loop, else None (answers.find_loop)."""
    if section == "answer":
        return answers.find_loop(tail, lines=False, repeats=answers.ANSWER_LOOP_REPEATS)
    return answers.find_loop(tail)


class Runner:
    """Carries one task through its segments; see the module's docstring."""

    def __init__(
        self,
        server: Server,
        task: Task,
        limits: Limits,
        *,
        task_id: str,
        state_path: pathlib.Path | None,
        events: EventLog,
        fresh: bool = False,
        sleep: Callable[[float], None] = time.sleep,
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        self._server = server
        self._task = task
        self._limits = limits
        self._state_path = state_path
        self._events = events
        self._sleep = sleep
        self._clock = clock
        self._last_save = clock()
        self._model: LoadedModel | None = None
        # The format raw prompts are rendered in, None when the run only sends chats.
        self._fmt: PromptFormat | None = None
        # The model's control tokens, to spell them as stand-ins in text sent back to it, raw or in a chat.
        self._tokens: PromptFormat | None = None
        self._send_effort: str | None = None
        self._prepared = False
        # The raw prompt's check met an engine error, and is retried once.
        self._raw_check_failed = False
        self._steps: dict[str, Callable[[], None]] = {
            "first": self._first_segment,
            "restart": self._restart_segment,
            "reasoning": self._raw_reasoning,
            "answer": self._raw_answer,
            "answer-pass": self._answer_pass,
            "compact": self._compact,
        }
        saved = None if fresh or state_path is None else load_state(state_path)
        resumed = _to_resume(saved, task.digest(), limits)
        self.state = resumed or RunState(task_id=task_id, prompt_hash=task.digest(), model=task.model)
        self._resumed = resumed is not None
        self._watch = ModelWatch(
            server,
            task.model,
            self.state,
            retries=limits.retries,
            max_wait=limits.max_wait,
            allow_reload=limits.allow_reload,
            log=self._log,
            sleep=sleep,
        )
        if resumed is not None and saved is not None and saved.phase == "failed":
            self._log("reopen", phase=resumed.phase, after=saved.failure)

    # ------------------------------------------------------------------ the loop

    def run(self) -> RunResult:
        """Run to a validated answer, or to a diagnostic."""
        st = self.state
        try:
            while st.phase != "done":
                try:
                    # A whole answer kept from a run whose check failed is checked before anything else: it
                    # needs neither the server nor the model, which may be gone by the time it is checked.
                    if not self._prepared and not (st.phase == "answer" and st.answer_finished):
                        self._prepare()
                    self._step()
                except RunFailed:
                    raise
                except DelegationError as error:
                    self._recover(error)
                self._save()
        except RunFailed as error:
            if error.kind in RESUMABLE_FAILURES or error.limit:
                st.resume_phase = st.phase
            st.limit_reached, st.limit_at = error.limit or (None, 0)
            st.phase, st.failure, st.diagnostic = "failed", error.kind, str(error)
            self._log(
                "failed",
                failure=error.kind,
                diagnostic=st.diagnostic,
                problems=st.problems,
                **self._counters(),
            )
        except KeyboardInterrupt:
            self._save()
            raise
        else:
            self._log("done", **self._counters())
        self._save()
        return self._result()

    def _prepare(self) -> None:
        st = self.state
        self._log("resume" if self._resumed else "start", model=self._task.model, server=self._server.url)
        model = self._watch.find()
        if model is None:
            if not self._resumed:
                raise RunFailed(self._watch.not_loaded_message(), kind="refused")
            model = self._watch.wait_for_model()
        self._model = model
        self._take_model(model)
        # Recorded once: a reload restores the model as the run found it. A window that changed later most
        # likely came from a request loading the model with default settings, not from a choice to keep.
        if st.model_key is None:
            local = host.models_on_this_mac()
            st.model_key, st.model_window, st.model_parallel = model.key, model.window, model.parallel
            st.model_local = local is not None and model.id in local
        # The compaction's count goes first, so that the first segment finds the task's prompt still cached
        # from its own count.
        if st.compaction_base_tokens is None:
            st.compaction_base_tokens = self._count_compaction_base()
        if st.prompt_tokens is None:
            st.prompt_tokens = self._count_prompt()
        self._check_fit(keep_run=self._resumed)
        self._prepared = True
        self._watch.away = False
        self._log(
            "plan",
            engine=model.engine,
            window=model.window,
            context_limit=self._limits.context_limit,
            effort=st.effort,
            format=self._fmt.name if self._fmt else None,
            prompt_tokens=st.prompt_tokens,
            compaction_base=st.compaction_base_tokens,
            answer_reserve=self._answer_reserve(),
            notes_cap=self._budget().notes_cap(),
            local=st.model_local,
            markers="visible" if self._markers_visible() else "hidden",
            phase=st.phase,
            rounds=st.rounds,
        )

    def _take_model(self, model: LoadedModel) -> None:
        """Take what depends on how the model is served: its control tokens, the effort it offers, the format
        of its raw prompts, and whether the engine takes them.

        Found at the start of each run, a resumed one too, and again once the model is back from an outage:
        reloaded since, it may have another template, and LM Link may serve the same model from another Mac.
        """
        st = self.state
        self._tokens = format_for(model.architecture)
        self._check_control_tokens(model)
        self._send_effort, chosen = choose_effort(
            self._task.effort, model.reasoning_options, model.reasoning_default
        )
        if self._task.effort not in ("max", chosen):
            self._log(
                "effort-mapped", requested=self._task.effort, used=chosen, options=model.reasoning_options
            )
        st.effort = chosen
        self._fmt = self._raw_format(model, chosen)
        st.raw_verified = None
        self._raw_check_failed = False

    def _check_control_tokens(self, model: LoadedModel) -> None:
        """Note whether the prompt quotes one of the model's control tokens; refuse one that bounds a turn.

        The server parses them as markers even inside a message, so the model never sees them as text. No
        recovery helps a turn's boundary: the model reads the task only up to it, and ends its reply each time
        it writes the token back.
        """
        fmt = format_for(model.architecture)
        prompt = self._task.system + self._task.user
        found = fmt.control_token.search(prompt) if fmt else None
        self.state.quoted_token = found.group(0) if found else None
        if fmt is None or found is None:
            return
        self._log("control-tokens", token=self.state.quoted_token)
        boundary = fmt.turn_token.search(prompt)
        if boundary is not None:
            raise RunFailed(
                f"The prompt quotes {boundary.group(0)!r}, which {model.id} reads as the start or end of a "
                "turn even inside a message: it would see the task cut there, and end its reply where it "
                "wrote the token. Describe the token, or name a constant that holds it, instead of quoting "
                "it.",
                kind="refused",
            )

    def _raw_format(self, model: LoadedModel, effort: str | None) -> PromptFormat | None:
        if not self._limits.raw:
            return None
        fmt = format_for(model.architecture)
        if fmt is None or effort is None or not fmt.supports(effort):
            self._log("raw-unavailable", architecture=model.architecture, effort=effort)
            return None
        if self.state.quoted_token is not None:
            self._log("raw-unavailable", reason="the prompt holds the template's control tokens")
            return None
        return fmt

    def _step(self) -> None:
        st = self.state
        if st.phase == "answer" and st.answer_finished:
            self._validate()
            return
        self._enforce_limits()
        self._watch.guard_memory()
        self._refresh_model()
        self._steps[self._next_kind()]()

    def _enforce_limits(self) -> None:
        st, limits = self.state, self._limits
        if st.rounds >= limits.max_rounds:
            raise RunFailed(
                f"No valid answer within {limits.max_rounds} requests (--max-rounds). {RAISE_TO_GO_ON}"
                f"{self._problems()}",
                limit=("max_rounds", limits.max_rounds),
            )
        if st.phase != "reasoning" or st.force_answer:
            return
        if st.rounds >= limits.max_rounds - 2:
            self._force_answer("the request limit is near")

    def _next_kind(self) -> str:
        st = self.state
        # A compaction once begun runs to its end, so that no other step finds the reasoning half condensed.
        if st.notes_before_compaction is not None:
            return "compact"
        if st.phase == "answer":
            kind = self._next_in_answer()
            if kind is not None:
                return kind
        if st.must_compact and st.reasoning_tokens > 0:
            # Condensed all the same: once the compactions are spent, for the answer, which comes next.
            if not self._may_compact_to_reason():
                self._force_answer("the compaction limit is reached")
            return "compact"
        if st.force_answer:
            return self._next_toward_answer()
        if st.rounds == 0 and not st.reasoning and not st.notes:
            return "first"
        return self._next_in_reasoning()

    def _next_in_answer(self) -> str | None:
        """The step that continues an unfinished answer; None when it must be asked for again instead."""
        if not self._raw_ok():
            self._force_answer("an answer can only be continued from a raw prompt")
            return None
        if self._answer_room() >= MIN_SEGMENT:
            return "answer"
        # Reasoning worth keeping is condensed; a scrap of it isn't worth a request.
        if self.state.reasoning_tokens >= MIN_SEGMENT:
            return "compact"
        if self._make_answer_room():
            return "answer"
        raise RunFailed(
            "The answer has outgrown the window: the prompt and the answer alone leave no room to go on. "
            "Split the task, or send it to a model with a larger window."
        )

    def _restore_kept_notes(self) -> None:
        """Put back the notes trimmed for an answer's room, if the answer pass about to start keeps its
        reserve with them; otherwise they stay kept."""
        st = self.state
        if not st.kept_notes:
            return
        budget = self._budget()
        fed = budget.fed(st.kept_notes_tokens, st.reasoning_tokens + self._retry_tokens())
        if budget.room(fed) >= self._answer_reserve():
            self._take_kept_notes()

    def _take_kept_notes(self) -> None:
        st = self.state
        st.notes, st.notes_tokens = st.kept_notes, st.kept_notes_tokens
        st.kept_notes, st.kept_notes_tokens = "", 0
        self._log("notes-restored", notes_tokens=st.notes_tokens)

    def _make_answer_room(self) -> bool:
        """Free room for an answer that has outgrown its window: the notes' code first, then all the notes.

        By now the answer holds the code, and the task says what is left to write.
        """
        st = self.state
        if st.notes and not st.kept_notes:
            st.kept_notes, st.kept_notes_tokens = st.notes, st.notes_tokens
        trimmed = compaction.without_code(st.notes)
        if len(trimmed) < len(st.notes.strip()):
            st.notes_tokens = math.ceil(st.notes_tokens * len(trimmed) / len(st.notes))
            st.notes = trimmed
            self._log("notes-trimmed", reason="the answer needs the room", notes_tokens=st.notes_tokens)
            if self._answer_room() >= MIN_SEGMENT:
                return True
        if not st.notes and not st.reasoning:
            return False
        if st.reasoning:
            st.archive.append(st.reasoning)
        st.reasoning, st.reasoning_tokens = "", 0
        st.notes, st.notes_tokens = "", 0
        self._log("notes-dropped", reason="the answer needs the room")
        return self._answer_room() >= MIN_SEGMENT

    def _next_in_reasoning(self) -> str:
        st = self.state
        has_room = self._reasoning_room() >= self._budget().min_segment
        if self._raw_ok():
            if has_room:
                return "reasoning"
        elif st.reasoning_tokens == 0 and has_room:
            return "restart"
        # A chat reply can't be resumed mid-reasoning, so its reasoning is condensed before the next one.
        if st.reasoning_tokens > 0:
            if self._may_compact_to_reason():
                return "compact"
            self._force_answer("the compaction limit is reached")
            return self._next_toward_answer()
        self._force_answer("no room is left to reason in")
        return "answer-pass"

    def _may_compact_to_reason(self) -> bool:
        """Whether a compaction may free room to reason on: --max-compactions bounds those, and only those.

        The limit is applied here rather than once it is reached, so that the room the last compaction freed
        is reasoned in; a compaction that frees room for the answer is made past it, or the reasoning since
        the last one would be lost.
        """
        return self.state.compactions < self._limits.max_compactions

    def _next_toward_answer(self) -> str:
        """The step toward an answer the run has been told to give: the answer pass, after a compaction if
        the pass would have too little room, or can't take the reasoning back (a chat)."""
        st = self.state
        needs_room = not self._raw_ok() or self._answer_pass_room() < self._answer_reserve()
        return "compact" if st.reasoning_tokens > 0 and needs_room else "answer-pass"

    def _force_answer(self, reason: str) -> None:
        st = self.state
        if not st.force_answer:
            self._log("force-answer", reason=reason)
        st.force_answer = True
        st.phase = "reasoning"
        st.answer_finished = False

    # ------------------------------------------------------------------ segments

    def _first_segment(self) -> None:
        self._chat_segment("chat", self._task.user)

    def _restart_segment(self) -> None:
        notes = self.state.notes
        self._chat_segment(
            "restart", self._task.user + (compaction.CHAT_NOTES + self._defuse(notes) if notes else "")
        )

    def _chat_segment(self, kind: str, user: str) -> None:
        room = self._reasoning_room()
        payload = self._chat_payload(self._task.system, user, room, self._task.temperature, self._send_effort)
        expected = self._task_prompt()
        self._after_generation(self._stream(kind, "/v1/chat/completions", payload, expected, _chat_text))

    def _raw_reasoning(self) -> None:
        fmt = self._require_fmt()
        prompt = fmt.in_reasoning(self._task.system, self._task.user, self._effort(), self._fed_text())
        payload = self._raw_payload(prompt, self._reasoning_room(), self._task.temperature)
        splitter = ReplySplitter(fmt, in_answer=False)
        expected = self._task_prompt()
        self._after_generation(self._stream("reasoning", "/v1/completions", payload, expected, splitter))

    def _raw_answer(self) -> None:
        st, fmt = self.state, self._require_fmt()
        prompt = fmt.in_answer(
            self._task.system, self._task.user, self._effort(), self._fed_text(), self._defuse(st.answer)
        )
        payload = self._raw_payload(prompt, self._answer_room(), self._answer_temperature())
        splitter = ReplySplitter(fmt, in_answer=True)
        expected = self._task_prompt(st.answer_tokens)
        self._after_generation(self._stream("answer", "/v1/completions", payload, expected, splitter))

    def _answer_pass(self) -> None:
        st, task = self.state, self._task
        if st.answer_attempts >= self._limits.answer_attempts:
            raise self._passes_spent()
        st.answer_pass = st.answer_attempts + 1
        st.force_answer = False
        st.phase = "answer"
        st.answer, st.answer_tokens, st.answer_finished, st.stop_nudges = "", 0, False, 0
        self._restore_kept_notes()
        if self._answer_pass_room() < MIN_SEGMENT and not self._make_answer_room():
            raise RunFailed(
                f"No room is left for the answer: the prompt and what the last answer failed leave less than "
                f"{MIN_SEGMENT} tokens. Split the task, or send it to a model with a larger window."
            )
        temperature = self._answer_temperature()
        self._log("answer-pass", attempt=st.answer_pass, temperature=temperature, told=st.problems)
        expected = self._task_prompt()
        room = self._answer_pass_room()
        if self._raw_ok():
            fmt = self._require_fmt()
            reasoning = self._fed_text()
            prompt = fmt.in_reasoning(task.system, task.user, self._effort(), reasoning) + fmt.reasoning_close
            payload = self._raw_payload(prompt, room, temperature)
            splitter = ReplySplitter(fmt, in_answer=True)
            seg = self._stream("answer-pass", "/v1/completions", payload, expected, splitter)
        else:
            notes = compaction.CHAT_NOTES + self._defuse(st.notes) if st.notes else ""
            told = compaction.CHAT_RETRY.format(problems="; ".join(st.problems)) if st.problems else ""
            told = self._defuse(told)
            user = task.user + notes + told + compaction.CHAT_ANSWER_NOW
            # Its whole room, whatever the budget's scale or --max-tokens: a chat answer cut short can't be
            # continued, only asked for again, and with a smaller room it would be cut again.
            payload = self._chat_payload(
                task.system, user, room, temperature, self._quiet_effort(), exact=True
            )
            seg = self._stream("answer-pass", "/v1/chat/completions", payload, expected, _chat_text)
        self._after_generation(seg)

    def _validate(self) -> None:
        st = self.state
        try:
            problems = answers.check_answer(
                st.answer,
                finished=True,
                expect_regex=self._task.expect_regex,
                expect_code_blocks=self._task.expect_code_blocks,
            )
        except answers.PatternCheckError as error:
            raise RunFailed(
                f"{error} A pattern with an unbounded quantifier inside a repeated group can backtrack "
                "without end on an answer it doesn't match: anchor it, and keep each repeated group to one "
                "way of matching. The answer is kept: a rerun of the same task with new patterns checks it "
                "without asking the model again.",
                kind="unchecked",
            ) from error
        st.problems = [f"{p.code}: {p.detail}" for p in problems]
        self._log("validation", ok=not problems, problems=st.problems, answer_chars=len(st.answer))
        if not problems:
            st.phase = "done"
            return
        if st.answer_attempts >= self._limits.answer_attempts:
            raise self._passes_spent()
        self._force_answer("the answer failed validation")

    def _passes_spent(self) -> RunFailed:
        return RunFailed(
            f"No valid answer after {self.state.answer_attempts} answer passes (--answer-attempts). "
            f"{RAISE_TO_GO_ON}{self._problems()}",
            limit=("answer_attempts", self._limits.answer_attempts),
        )

    def _after_generation(self, seg: _Segment) -> None:
        """Classify how a generation segment ended, and set up the next step."""
        st = self.state
        # The answer pass under way counts once its reply has ended: one cut short is sent again as that pass.
        st.answer_attempts = max(st.answer_attempts, st.answer_pass)
        reasoning_chars, answer_chars = seg.new_chars()
        st.empty_segments = 0 if reasoning_chars or answer_chars else st.empty_segments + 1
        if st.empty_segments >= MAX_EMPTY_SEGMENTS:
            raise RunFailed(f"{MAX_EMPTY_SEGMENTS} requests in a row produced no text.")
        if seg.overflowed:
            # It ended past the window, where nothing it did counts: the overflow has set the next step.
            return
        if seg.looped:
            st.loops += 1
            if seg.looped == "answer" or st.loops >= MAX_REASONING_LOOPS:
                self._force_answer(f"the {seg.looped} looped")
            else:
                st.looped = st.must_compact = True
            return
        if seg.finish == "stop":
            if st.phase == "answer" and st.answer.strip():
                st.answer_finished = not self._stopped_inside_a_block()
            else:
                self._log("end-without-answer", kind=seg.kind)
                self._force_answer("the reply ended without an answer")
        elif seg.finish == "length":
            self._compact_if_markers_hidden(seg)
        else:
            self._log("finish-unknown", kind=seg.kind, finish=seg.finish)

    def _compact_if_markers_hidden(self, seg: _Segment) -> None:
        """Compact before a raw reasoning segment cut short goes on, on an engine that hides the markers.

        The reply may have closed its reasoning unseen and be in its answer: continued as reasoning, the model
        would take its answer for a draft and start over. Its notes keep either. That is for what the reply
        holds, not for room, so a run taken up in a larger window compacts it too."""
        if seg.kind == "reasoning" and not self._markers_visible():
            self._log("hidden-markers", detail="compacting before the reply continues")
            self.state.must_compact = True

    def _restore_budget(self) -> None:
        """Double a budget halved for compute errors back, once enough requests in a row have succeeded.

        A passing fault costs RESTORE_AFTER short requests. A size the engine can't hold fails again once
        restored, so each halving doubles the successes the next restore waits for: doubled back after every
        success, a budget the engine failed at past some length had every other request fail, until the run
        ran out of recoveries.
        """
        st = self.state
        if st.budget_scale >= 1.0:
            return
        st.budget_successes += 1
        if st.budget_successes < RESTORE_AFTER << max(0, st.budget_halvings - 1):
            return
        st.budget_scale = min(1.0, st.budget_scale * 2)
        st.budget_successes = 0
        self._log("budget-restored", budget_scale=st.budget_scale, halvings=st.budget_halvings)

    def _stopped_inside_a_block(self) -> bool:
        """True when the answer ended inside an open code block and goes on from a line break added to it.

        Qwen4 on MLX ends its turn there, before the closing fence, after copying code out of its reasoning,
        and does so again however often the answer is asked for; from the line break it closes the block. An
        answer that already ends in a line break would only be sent again as it was, so it is left to
        validation, as is a stop past MAX_STOP_NUDGES.
        """
        st = self.state
        if (
            st.answer.endswith("\n")
            or st.stop_nudges >= MAX_STOP_NUDGES
            or answers.open_fence(st.answer) is None
            or not self._raw_ok()
        ):
            return False
        st.stop_nudges += 1
        st.answer += "\n"
        st.answer_tokens += 1
        self._log("stopped-in-block", nudges=st.stop_nudges, detail="the answer goes on from a line break")
        return True

    # ------------------------------------------------------------------ compaction

    def _compact(self) -> None:
        st = self.state
        if st.kept_notes:
            # Merged whole: condensed from the trimmed notes, the new ones would replace the kept ones,
            # code and all.
            self._take_kept_notes()
        budget = self._budget()
        cap = budget.notes_cap()
        pieces = self._compaction_pieces(cap)
        # Each piece is a request, and one must be left for the answer.
        left = self._limits.max_rounds - st.rounds
        if len(pieces) >= left:
            requests = _plural(len(pieces), "compaction request")
            shortfall = (
                f"The reasoning takes {requests} in the {budget.window}-token window and the answer one "
                f"more, but --max-rounds leaves {left}."
            )
            # A model back with a smaller window than the run had is what made the pieces too many: its
            # window back lets the same command go on, and so do more requests. With the window as it was,
            # only more requests can.
            if self._model is not None and self._model.window < (st.model_window or 0):
                raise RunFailed(
                    f"{shortfall} The same command goes on with the run once the model is loaded with a "
                    "larger window, and a rerun with --max-rounds raised goes on in this one; or split "
                    "the task.",
                    kind="outgrown",
                )
            raise RunFailed(f"{shortfall} {RAISE_TO_GO_ON}", limit=("max_rounds", self._limits.max_rounds))
        # Kept in the state across the steps a compaction can take (a new window, a failed piece or a stopped
        # run ends one early), so that its progress is judged against the notes it began with.
        before = st.notes_before_compaction
        if before is None:
            before = st.notes
            st.notes_before_compaction = before
        for index, piece in enumerate(pieces):
            if index and self._replanned(budget, condensed=index, left=len(pieces) - index):
                return
            # A loop cut off the reasoning was at its end, so only the last piece holds it.
            looped = st.looped and index == len(pieces) - 1
            try:
                notes, notes_tokens = self._compact_once(st.notes, st.notes_tokens, piece, cap, looped=looped)
            except _CompactionFailed as failure:
                self._compaction_failed(failure)
                return
            self._land_piece(piece, notes, notes_tokens)
            # Recorded in the checkpoint of its last piece: a run stopped after that save must never resume
            # with every piece landed but the compaction unrecorded.
            if index == len(pieces) - 1:
                self._finish_compaction(before)
            self._save()

    def _replanned(self, budget: Budget, *, condensed: int, left: int) -> bool:
        """Whether the pieces left must be planned again before the next is sent.

        Each piece is a request like any other. The model may have come back with another window since the
        last one, or its count widened the margin, and the pieces left were sized for the old budget: the
        rest is planned again from what has landed.
        """
        self._watch.guard_memory()
        self._refresh_model()
        if self._budget() == budget:
            return False
        self._log(
            "compaction-replanned",
            condensed=condensed,
            left=left,
            window=self._window(),
            margin_extra=self.state.margin_extra,
        )
        return True

    def _compaction_failed(self, failure: _CompactionFailed) -> None:
        """Count a piece whose notes can't be used; only failures in a row stop the run."""
        st = self.state
        st.compaction_failures += 1
        self._log("compaction-failed", reason=failure.reason, count=st.compaction_failures)
        if st.compaction_failures >= MAX_COMPACTION_FAILURES:
            raise RunFailed(
                f"Compaction failed {st.compaction_failures} times, the last because {failure.reason}."
            ) from None

    def _land_piece(self, piece: str, notes: str, notes_tokens: int) -> None:
        """Take a condensed piece off the reasoning, and its notes in.

        Each piece lands before the next is sent, its request counted with it: after a failure, a new window
        or a stop, the run goes on from the pieces left.
        """
        st = self.state
        rest = st.reasoning[len(piece) :]
        rest_tokens = self._piece_tokens(rest)
        # The pieces of one compaction are one stretch of reasoning, archived as one.
        if st.compaction_pieces:
            st.archive[-1] += piece
        else:
            st.archive.append(piece)
        st.reasoning, st.reasoning_tokens = rest, rest_tokens
        st.notes, st.notes_tokens = notes, notes_tokens
        st.compaction_failures = 0
        st.compaction_pieces += 1

    def _finish_compaction(self, before: str) -> None:
        """Record the compaction whose last piece has landed; `before` is the notes it began with."""
        st = self.state
        progressed = compaction.made_progress(before, st.notes)
        st.compactions += 1
        self._log(
            "compaction",
            count=st.compactions,
            pieces=st.compaction_pieces,
            notes_tokens=st.notes_tokens,
            progressed=progressed,
        )
        st.must_compact = st.looped = False
        st.notes_before_compaction = None
        st.compaction_pieces = 0
        # A compaction that frees room for the answer says nothing about whether the reasoning moves on.
        if st.phase == "answer":
            return
        st.stalled_compactions = 0 if progressed else st.stalled_compactions + 1
        if st.stalled_compactions >= MAX_STALLED_COMPACTIONS:
            self._force_answer(f"{MAX_STALLED_COMPACTIONS} compactions in a row added nothing to the notes")

    def _compaction_pieces(self, cap: int) -> list[str]:
        """The reasoning cut into pieces that one compaction each can take.

        A segment is sized so that one compaction takes it whole, so pieces are needed only when the margin
        has grown or the window shrunk since: a model reloaded with a smaller window may hold many windows of
        reasoning, and notes written for the larger one. The first piece is merged with the notes as they
        are, each later one with the notes the piece before it wrote, which the cap bounds; notes at the cap
        leave room for a minimum segment.
        """
        st, budget = self.state, self._budget()
        total = self._piece_tokens(st.reasoning)
        first = budget.compaction_room(st.notes_tokens, cap)
        if total <= first:
            return [st.reasoning]
        if first <= 0:
            raise RunFailed(
                f"The notes can't be compacted in the {self._window()}-token window: at {st.notes_tokens} "
                f"tokens, over the {cap} it allows them, they leave no room for the reasoning beside the "
                f"task. {RESUME_IN_A_LARGER_WINDOW}",
                kind="outgrown",
            )
        chars_per_token = len(st.reasoning) / total
        rest = budget.compaction_room(cap, cap)
        return compaction.cut_for_compaction(
            st.reasoning, max(1, int(first * chars_per_token)), max(1, int(rest * chars_per_token))
        )

    def _piece_tokens(self, piece: str) -> int:
        st = self.state
        if st.reasoning and st.reasoning_tokens > 0:
            return math.ceil(st.reasoning_tokens * len(piece) / len(st.reasoning))
        return self._estimate(piece)

    def _compact_once(
        self, notes: str, notes_tokens: int, reasoning: str, cap: int, *, looped: bool
    ) -> tuple[str, int]:
        """`notes` merged with `reasoning`, and their tokens; raises _CompactionFailed for notes of no use.
        `looped` says `reasoning` ends in the loop that was cut off it."""
        st = self.state
        user = self._defuse(
            compaction.user_message(
                self._task.task, notes, reasoning, cap, looped=looped, files=self._task.files
            )
        )
        # Notes stopped short get the cut mark on top, so the limit leaves room for the mark within the cap.
        # They get that limit exactly: --max-tokens, there to test continuation, must not cut them.
        reply_cap = cap - self._estimate(compaction.CUT_MARK)
        payload = self._chat_payload(
            compaction.SYSTEM, user, reply_cap, self._task.temperature, self._quiet_effort(), exact=True
        )
        expected = _Prompt(st.compaction_base_tokens or 0, notes_tokens + self._piece_tokens(reasoning))
        seg = self._stream("compaction", "/v1/chat/completions", payload, expected, _chat_text, bind=False)
        if seg.overflowed:
            raise _CompactionFailed(
                "the request ran past the window, so the notes lost the start of their input"
            )
        text = seg.answer().strip()
        if not text:
            raise _CompactionFailed(
                "the reply fell into a loop before any notes" if seg.looped else "the notes came back empty"
            )
        # A loop cuts notes short as their limit does: either way they are kept up to there and marked, so
        # that no later request takes them to be whole.
        cut = "loop" if seg.looped else ("limit" if seg.finish == "length" else None)
        # The reply may reason before its notes, and only the notes are notes.
        _, answer_tokens = _split_completion(seg, _int(seg.usage.get("completion_tokens")))
        tokens = max(answer_tokens, self._estimate(text, safe=False))
        if cut is not None:
            self._log("notes-cut", cap=cap, reason=cut)
            note = compaction.LOOP_CUT_NOTE if cut == "loop" else compaction.CUT_NOTE
            marked = compaction.mark_cut(text, note)
            tokens += self._estimate(marked[len(text) :])
            text = marked
        return text, tokens

    # ------------------------------------------------------------------ streaming

    def _stream(
        self,
        kind: str,
        path: str,
        payload: dict[str, Any],
        expected: _Prompt,
        reader: ReplySplitter | Callable[[dict[str, Any]], tuple[str, str]],
        *,
        bind: bool = True,
    ) -> _Segment:
        st = self.state
        chat = path.endswith("/chat/completions")
        seg = _Segment(kind, chat, st.reasoning if bind else "", st.answer if bind else "")
        self._log(
            "segment-start",
            kind=kind,
            # The round this request is: one that fails is sent again as the same round.
            round=st.rounds + 1,
            max_tokens=payload["max_tokens"],
            expected_prompt=expected.tokens,
            window=self._window(),
        )
        started = self._clock()

        def on_event(event: dict[str, Any]) -> bool:
            usage = event.get("usage")
            if isinstance(usage, dict) and usage:
                seg.usage = usage
            choices = event.get("choices")
            if isinstance(choices, list) and choices and isinstance(choices[0], dict):
                choice = choices[0]
                if isinstance(reader, ReplySplitter):
                    seg.add(*reader.feed(str(choice.get("text") or "")))
                else:
                    seg.add(*reader(choice))
                if choice.get("finish_reason"):
                    seg.finish = str(choice["finish_reason"])
            if bind and self._clock() - self._last_save >= CHECKPOINT_SECONDS:
                self._save_partial(seg)
            return seg.looped is None

        outcome = "ok"
        try:
            ended = self._server.stream(
                path,
                payload,
                on_event=on_event,
                first_token_timeout=self._limits.first_token_timeout,
                idle_timeout=self._limits.idle_timeout,
            )
            if ended and isinstance(reader, ReplySplitter):
                seg.add(*reader.flush())
        except DelegationError as error:
            outcome = type(error).__name__
            raise
        finally:
            if bind:
                self._store(seg)
            self._account(seg, expected, outcome, self._clock() - started)
        self._replied()
        if kind in CONTINUATIONS:
            st.continuations += 1
        return seg

    def _replied(self) -> None:
        """Count a request that ended without an error, and start again what counts failures in a row.

        Only such requests count toward --max-rounds. A failed one counts toward --max-recoveries, and the
        polls of an outage toward --max-wait: counted as requests as well, a model outage that the waits
        allow used up the requests first and failed the run as spent, which the same command doesn't resume.
        """
        st = self.state
        st.rounds += 1
        st.compute_errors = 0
        st.memory_waits = 0
        st.model_waited = 0.0
        self._restore_budget()

    def _store(self, seg: _Segment) -> None:
        st = self.state
        st.reasoning = seg.reasoning()
        st.answer = seg.answer()
        if seg.answer_parts:
            st.phase = "answer"

    def _save_partial(self, seg: _Segment) -> None:
        """Checkpoint a segment still streaming, with its tokens estimated until the server counts them."""
        st = self.state
        self._last_save = self._clock()
        if self._state_path is None:
            return
        reasoning_chars, answer_chars = seg.new_chars()
        snapshot = dataclasses.replace(
            st,
            reasoning=seg.reasoning(),
            answer=seg.answer(),
            reasoning_tokens=st.reasoning_tokens + self._estimate_generated(reasoning_chars),
            answer_tokens=st.answer_tokens + self._estimate_generated(answer_chars),
            phase="answer" if seg.answer_parts else st.phase,
        )
        save_state(self._state_path, snapshot)

    def _account(self, seg: _Segment, expected: _Prompt, outcome: str, seconds: float) -> None:
        """Count the segment's tokens, check it against the window, and log it."""
        st = self.state
        reasoning_chars, answer_chars = seg.new_chars()
        prompt = _int(seg.usage.get("prompt_tokens"))
        completion = _int(seg.usage.get("completion_tokens"))
        if completion:
            reasoning_tokens, answer_tokens = _split_completion(seg, completion)
            st.generated_chars += reasoning_chars + answer_chars
            st.counted_tokens += completion
        else:
            reasoning_tokens = self._estimate_generated(reasoning_chars)
            answer_tokens = self._estimate_generated(answer_chars)
        st.totals["prompt"] += prompt
        st.totals["completion"] += reasoning_tokens + answer_tokens
        if seg.kind != "compaction":
            st.totals["reasoning"] += reasoning_tokens
            st.totals["answer"] += answer_tokens
            st.reasoning_tokens += reasoning_tokens
            st.answer_tokens += answer_tokens
        used = prompt + completion if prompt else expected.tokens + reasoning_tokens + answer_tokens
        # The share of the window the run plans with (--context-limit may narrow it); overflow is the engine's
        # own window's.
        share = round(used / self._window(), 3)
        st.peak_context = max(st.peak_context, share)
        self._log(
            "segment",
            kind=seg.kind,
            outcome=outcome,
            finish=seg.finish,
            looped=seg.looped,
            prompt_tokens=prompt or None,
            expected_prompt=expected.tokens,
            completion_tokens=completion or None,
            reasoning_tokens=reasoning_tokens,
            answer_tokens=answer_tokens,
            reported_reasoning=_reported_reasoning(seg.usage) or None,
            context_used=share,
            seconds=round(seconds, 1),
        )
        overflow = used - (self._model.window if self._model else UNKNOWN_WINDOW) if prompt else 0
        condense = False
        if overflow > 0 and seg.kind == "compaction":
            # Its notes were written without the start of what they condense: the compaction is done again.
            self._log("overflow", kind=seg.kind, tokens=overflow)
            seg.overflowed = True
        elif overflow > 0:
            condense = self._overflowed(seg, overflow, reasoning_tokens, answer_tokens)
        # The margin of the text sent back allows for the server's count of it to be above ours; a count
        # further above means the margin is too small, as does an overflow.
        undercount = prompt - expected.tokens
        undercounted = undercount > self._budget().margin(expected.fed)
        widen = max(undercount if undercounted else 0, overflow)
        if widen > 0:
            self._widen_margin(widen)
        if undercounted:
            self._log(
                "prompt-undercounted", expected=expected.tokens, actual=prompt, margin_extra=st.margin_extra
            )
        # Checked once the overflow is settled: a margin the window can't give fails the run, whose
        # checkpoint must keep none of the reply past the window.
        if widen > 0:
            self._check_fit(keep_run=True)
        # Only a run that goes on in this window condenses for room: one that failed goes on in a larger
        # window, which has room for what it keeps.
        st.must_compact = st.must_compact or condense

    def _overflowed(self, seg: _Segment, overflow: int, reasoning_tokens: int, answer_tokens: int) -> bool:
        """The engine generated past the window and lost context: the reply's last `overflow` tokens can't be
        trusted. The reply ends with its answer, so they come off the answer first, then off the reasoning,
        and never off what the request was sent with.

        An answer cut alone came after whole reasoning, and is asked for again. Reasoning cut was still going
        on where the window ended, the answer with it: the reasoning goes on from there rather than to an
        answer it didn't reach. Where any of it is left, it is condensed first for room, which this returns,
        and, from a raw segment on an engine that hides the markers, as at the segment's token limit. In an
        answer pass, though, reasoning only leads to the answer the run asked for: it is asked for again."""
        st = self.state
        reasoning_chars, answer_chars = seg.new_chars()
        per_token = st.chars_per_token()
        answer_drop, answer_cut = _overrun(answer_chars, answer_tokens, overflow, per_token)
        reasoning_drop, reasoning_cut = _overrun(
            reasoning_chars, reasoning_tokens, overflow - answer_cut, per_token
        )
        self._log(
            "overflow",
            tokens=overflow,
            answer_chars_dropped=answer_drop,
            reasoning_chars_dropped=reasoning_drop,
        )
        st.answer = st.answer[: len(st.answer) - answer_drop]
        st.answer_tokens -= answer_cut
        st.reasoning = st.reasoning[: len(st.reasoning) - reasoning_drop]
        st.reasoning_tokens -= reasoning_cut
        seg.overflowed = True
        if reasoning_drop and seg.kind != "answer-pass":
            st.phase, st.answer_finished = "reasoning", False
            if st.reasoning_tokens > 0:
                self._compact_if_markers_hidden(seg)
            return st.reasoning_tokens > 0
        if reasoning_drop:
            self._force_answer("the answer pass's reasoning ran past the window")
        elif answer_drop:
            self._force_answer("the answer ran past the window")
        return False

    # ------------------------------------------------------------------ recovery

    def _recover(self, error: DelegationError) -> None:
        st, limits = self.state, self._limits
        failure = failure_kind(error)
        # One model outage is one recovery, however many polls it takes: --max-wait bounds those.
        if failure not in MODEL_OUTAGES or st.model_waited == 0:
            st.recoveries += 1
        self._log("recovery", failure=failure, error=str(error)[:400], count=st.recoveries)
        # The budget comes back after requests that succeed in a row, and this one didn't.
        st.budget_successes = 0
        if st.recoveries > limits.max_recoveries:
            raise RunFailed(
                f"Gave up after {limits.max_recoveries} recoveries (--max-recoveries); the same command "
                f"resumes the run. The last: {error}",
                kind="unstable",
            )
        if failure == "refused":
            raise RunFailed(str(error), kind="refused")
        if failure == "overflow":
            if not self._prepared:
                raise RunFailed(f"The prompt alone doesn't fit the model's window: {error}", kind="refused")
            self._widen_margin(st.margin_extra + max(128, self._window() // 32))
            self._check_fit(keep_run=True)
            # Only once the run goes on in this window, as after an overrun.
            st.must_compact = st.reasoning_tokens > 0
        elif failure == "compute":
            st.compute_errors += 1
            if st.compute_errors >= COMPUTE_ERRORS_BEFORE_SHRINKING and st.budget_scale > MIN_BUDGET_SCALE:
                st.budget_scale = max(MIN_BUDGET_SCALE, st.budget_scale / 2)
                st.budget_halvings += 1
            delay = retry_delay(st.compute_errors - 1)
            self._log("compute-wait", seconds=delay, budget_scale=st.budget_scale)
            self._sleep(delay)
        elif failure == "memory":
            # The memory comes back once whatever holds it lets go. The prompt fits, so nothing shrinks.
            st.memory_waits += 1
            delay = retry_delay(st.memory_waits - 1)
            self._log("memory-wait", seconds=delay)
            self._sleep(delay)
        elif failure in MODEL_OUTAGES:
            # The model list can't say when a model it still shows is served again: only a request can. One
            # gone from the list is waited for, or reloaded, by the model check before the next request.
            self._watch.poll(str(error))
        else:
            self._watch.wait_for_server(error)

    def _refresh_model(self) -> None:
        """Check before a request that the model is still loaded, and its window; reload or wait if not."""
        model = self._watch.find() or self._watch.wait_for_model()
        if self._model is not None and model.window != self._model.window:
            self._log("window-changed", old=self._model.window, new=model.window)
            self._model = model
            self._check_fit(keep_run=True)
        self._model = model
        if self._watch.away:
            self._watch.away = False
            self._log("model-retaken", model=model.id, engine=model.engine, window=model.window)
            self._take_model(model)

    # ------------------------------------------------------------------ token arithmetic

    def _window(self) -> int:
        window = self._model.window if self._model else UNKNOWN_WINDOW
        limit = self._limits.context_limit
        return min(window, limit) if limit else window

    def _budget(self) -> Budget:
        st = self.state
        return Budget(
            window=self._window(),
            prompt=st.prompt_tokens or 0,
            compaction_base=st.compaction_base_tokens or 0,
            answer_reserve=self._answer_reserve(),
            margin_extra=st.margin_extra,
        )

    def _widen_margin(self, tokens: int) -> None:
        """Keep at least `tokens` more free below the window from now on. The caller checks the prompt still
        fits once what the run keeps is settled."""
        st = self.state
        st.margin_extra = min(max(st.margin_extra, tokens), self._window() // MAX_MARGIN_DIVISOR)

    def _answer_reserve(self) -> int:
        return self._limits.answer_reserve or max(MIN_ANSWER_RESERVE, self._window() // 4)

    def _base_tokens(self) -> int:
        return self.state.prompt_tokens or 0

    def _fed_tokens(self) -> int:
        st = self.state
        return self._budget().fed(st.notes_tokens, st.reasoning_tokens + self._retry_tokens())

    def _task_prompt(self, answer_tokens: int = 0) -> _Prompt:
        """The prompt of a request on the task's chat: the chat, then the notes, the reasoning and
        `answer_tokens` of the answer sent back with it."""
        return _Prompt(self._base_tokens(), self._fed_tokens() + answer_tokens)

    def _fed_text(self) -> str:
        """What a raw prompt resumes the reply after: the notes and the reasoning since, and, in an answer
        pass and its continuations alike, what the last answer failed."""
        st = self.state
        return self._defuse(compaction.notes_block(st.notes) + st.reasoning + self._retry_note())

    def _retry_note(self) -> str:
        """What the last answer failed, at the end of the reasoning an answer pass writes it again from.

        Problems are set only when an answer fails validation, after which the run only compacts and answers.
        """
        problems = self.state.problems
        return compaction.RETRY_NOTE.format(problems="; ".join(problems)) if problems else ""

    def _retry_tokens(self) -> int:
        return self._estimate(self._retry_note())

    def _defuse(self, text: str) -> str:
        """Text the model wrote, with its control tokens spelt as stand-ins, to send back to it."""
        return self._tokens.defused(text) if self._tokens else text

    def _reasoning_room(self) -> int:
        st = self.state
        return self._budget().reasoning_room(st.notes_tokens, st.reasoning_tokens)

    def _answer_pass_room(self) -> int:
        return self._budget().room(self._fed_tokens())

    def _answer_room(self) -> int:
        st = self.state
        return self._budget().answer_room(
            st.notes_tokens, st.reasoning_tokens + self._retry_tokens(), st.answer_tokens
        )

    def _max_tokens(self, room: int) -> int:
        """max_tokens for `room` free tokens: --max-tokens caps it, compute errors scale it down."""
        if self._limits.max_segment:
            room = min(room, self._limits.max_segment)
        return max(1, int(room * self.state.budget_scale))

    def _check_fit(self, *, keep_run: bool) -> None:
        """Fail a run whose prompt the window can't hold. `keep_run` says the run has work to keep, which a
        smaller window or a wider margin since it began mustn't throw away: such a run fails as "outgrown",
        and the same command takes it up again."""
        budget = self._budget()
        problem = budget.problem()
        if problem is None:
            return
        message = f"The prompt ({budget.prompt} tokens) leaves {problem} in the {budget.window}-token window"
        if keep_run:
            raise RunFailed(
                f"{message} that {self._task.model} is loaded with now. {RESUME_IN_A_LARGER_WINDOW}",
                kind="outgrown",
            )
        raise RunFailed(
            f"{message} of {self._task.model}. Split the task, or send it to a model with a larger window.",
            kind="refused",
        )

    def _estimate(self, text: str, *, safe: bool = True) -> int:
        ratio = SAFE_CHARS_PER_TOKEN if safe else self.state.chars_per_token()
        return math.ceil(len(text) / ratio)

    def _estimate_generated(self, chars: int) -> int:
        """Tokens of `chars` generated characters the server didn't count, from the ratio seen so far."""
        return math.ceil(chars / min(self.state.chars_per_token(), SAFE_CHARS_PER_TOKEN + 0.5))

    # ------------------------------------------------------------------ requests

    def _count_prompt(self) -> int:
        count = self._count(self._task.system, self._task.user, self._send_effort)
        if not count:
            count = self._estimate(self._task.system + self._task.user)
            self._log("prompt-estimated", tokens=count)
        return count

    def _count_compaction_base(self) -> int:
        """A compaction request's tokens without notes or reasoning: its instructions and the task it
        carries.

        Counted once, like the prompt: the MLX engine runs on past the window without an error, so a
        compaction sized from an estimate that fell short would condense what it no longer holds. The count
        takes the longest form of the instructions, with the loop note and the largest notes cap.
        """
        user = self._defuse(
            compaction.user_message(self._task.task, "", "", MAX_NOTES, looped=True, files=self._task.files)
        )
        count = self._count(compaction.SYSTEM, user, self._quiet_effort())
        if not count:
            count = self._estimate(compaction.SYSTEM + user)
            self._log("compaction-estimated", tokens=count)
        return count

    def _count(self, system: str, user: str, effort: str | None) -> int:
        """The prompt tokens the server counts for this chat, or 0 where it doesn't say."""
        payload = self._chat_payload(system, user, 1, self._task.temperature, effort, stream=False)
        reply = self._server.request_json(
            "POST", "/v1/chat/completions", payload, self._limits.first_token_timeout
        )
        return _int((reply.get("usage") or {}).get("prompt_tokens"))

    def _raw_ok(self) -> bool:
        """True when the next request can resume the reply from a raw prompt; verified once per run."""
        st, fmt = self.state, self._fmt
        if fmt is None:
            return False
        if st.raw_verified is None:
            prompt = fmt.chat(self._task.system, self._task.user, self._effort())
            payload = {
                "model": self._task.model,
                "prompt": prompt,
                "max_tokens": 1,
                "temperature": 0,
                "stream": False,
            }
            try:
                reply = self._server.request_json(
                    "POST", "/v1/completions", payload, self._limits.first_token_timeout
                )
            except HttpStatusError as error:
                failure = failure_kind(error)
                # An outage or a memory guard's refusal says nothing about raw prompts, and one engine error
                # may be a passing fault: the runner recovers as after any other request, then makes the check
                # again. A second engine error in a row, or any other answer to this one-token request, says
                # the engine won't take the raw prompt: the run goes on over chats, rather than resending it
                # until the recoveries run out.
                if failure in _PASSING_FAILURES or (failure == "compute" and not self._raw_check_failed):
                    self._raw_check_failed = failure == "compute"
                    raise
                self._log("raw-count-failed", status=error.status, error=str(error)[:400])
                reply = {}
            raw_count = _int((reply.get("usage") or {}).get("prompt_tokens"))
            st.raw_verified = raw_count == st.prompt_tokens
            self._log(
                "raw-format",
                format=fmt.name,
                chat_tokens=st.prompt_tokens,
                raw_tokens=raw_count,
                ok=st.raw_verified,
            )
        return bool(st.raw_verified)

    def _chat_payload(
        self,
        system: str,
        user: str,
        room: int,
        temperature: float,
        effort: str | None,
        *,
        stream: bool = True,
        exact: bool = False,
    ) -> dict[str, Any]:
        payload: dict[str, Any] = {
            "model": self._task.model,
            "messages": [{"role": "system", "content": system}, {"role": "user", "content": user}],
            "max_tokens": max(1, room) if exact or not stream else self._max_tokens(room),
            "temperature": temperature,
        }
        if stream:
            payload["stream_options"] = {"include_usage": True}
        else:
            payload["stream"] = False
        if effort is not None:
            payload["reasoning_effort"] = effort
        return payload

    def _raw_payload(self, prompt: str, room: int, temperature: float) -> dict[str, Any]:
        return {
            "model": self._task.model,
            "prompt": prompt,
            "max_tokens": self._max_tokens(room),
            "temperature": temperature,
            "stream_options": {"include_usage": True},
        }

    def _markers_visible(self) -> bool:
        return self._model is not None and self._model.engine in VISIBLE_MARKER_ENGINES

    def _quiet_effort(self) -> str | None:
        """The effort for requests that need no reasoning: off where the model allows it."""
        if self._model is not None and "off" in self._model.reasoning_options:
            return API_EFFORT["off"]
        return self._send_effort

    def _effort(self) -> str:
        if self.state.effort is None:  # pragma: no cover - a raw format is only chosen for a known effort
            raise RunFailed("No reasoning option is known for a raw prompt.")
        return self.state.effort

    def _require_fmt(self) -> PromptFormat:
        if self._fmt is None:  # pragma: no cover - raw steps are only planned with a format
            raise RunFailed("A raw step was planned without a prompt format.")
        return self._fmt

    def _answer_temperature(self) -> float:
        """The task's temperature, 0.2 hotter for each answer pass after the first, up to MAX_TEMPERATURE.

        Rounded, so that the third pass is sent and logged as 0.6, not as 0.6000000000000001.
        """
        bump = TEMPERATURE_STEP * max(0, self.state.answer_pass - 1)
        return round(min(MAX_TEMPERATURE, self._task.temperature + bump), 2)

    # ------------------------------------------------------------------ bookkeeping

    def _save(self) -> None:
        self._last_save = self._clock()
        if self._state_path is not None:
            save_state(self._state_path, self.state)

    def _log(self, event: str, **fields: Any) -> None:
        self._events.write(event, **fields)

    def _problems(self) -> str:
        return f" Last problems: {'; '.join(self.state.problems)}." if self.state.problems else ""

    def _counters(self) -> dict[str, Any]:
        st = self.state
        return {
            "rounds": st.rounds,
            "continuations": st.continuations,
            "compactions": st.compactions,
            "recoveries": st.recoveries,
            "answer_attempts": st.answer_attempts,
            "totals": st.totals,
            "peak_context": st.peak_context,
        }

    def _result(self) -> RunResult:
        st = self.state
        return RunResult(
            answer=st.answer.strip(),
            reasoning=st.full_reasoning(),
            notes=st.notes,
            validated=st.phase == "done",
            failure=st.failure,
            diagnostic=st.diagnostic,
            problems=tuple(st.problems),
            effort=st.effort,
            rounds=st.rounds,
            continuations=st.continuations,
            compactions=st.compactions,
            recoveries=st.recoveries,
            answer_attempts=st.answer_attempts,
            totals=dict(st.totals),
            peak_context=st.peak_context,
            prompt_tokens=st.prompt_tokens,
            warnings=self._result_warnings(),
        )

    def _result_warnings(self) -> tuple[str, ...]:
        token = self.state.quoted_token
        if token is None:
            return ()
        return (
            f"The prompt quotes {token!r}, one of the model's own control tokens: the model "
            "reads it as a marker, not as text, and may misread the task. Describe such tokens instead of "
            "quoting them.",
        )


def _chat_text(choice: dict[str, Any]) -> tuple[str, str]:
    """(reasoning, answer) that one streamed chat event adds."""
    delta = choice.get("delta")
    if not isinstance(delta, dict):
        return "", ""
    reasoning = delta.get("reasoning_content") or delta.get("reasoning") or ""
    content = delta.get("content") or ""
    return (reasoning if isinstance(reasoning, str) else ""), (content if isinstance(content, str) else "")


def _int(value: Any) -> int:
    return value if isinstance(value, int) and not isinstance(value, bool) else 0


def _split_completion(seg: _Segment, completion: int) -> tuple[int, int]:
    """(reasoning, answer) tokens of a segment's `completion`: the server's count of the reasoning for a
    chat reply with text in both, where the server gives one within REPORTED_REASONING_FACTOR of the
    characters' share, else that share, which gives a reply with text in one of them all its tokens there."""
    reasoning_chars, answer_chars = seg.new_chars()
    by_share = round(completion * reasoning_chars / max(1, reasoning_chars + answer_chars))
    reported = _reported_reasoning(seg.usage)
    # LM Studio's llama.cpp engine has counted part of a reply that ended inside its reasoning outside it:
    # taken as tokens of an answer the reply didn't have, they went missing from the reasoning sent back.
    trusted = (
        seg.chat
        and reasoning_chars > 0
        and answer_chars > 0
        and by_share <= reported * REPORTED_REASONING_FACTOR
        and reported <= by_share * REPORTED_REASONING_FACTOR
    )
    reasoning_tokens = min(reported, completion) if trusted else by_share
    return reasoning_tokens, completion - reasoning_tokens


def _overrun(chars: int, tokens: int, overflow: int, per_token: float) -> tuple[int, int]:
    """The characters and tokens to drop from the end of one section of a reply, `chars` long in `tokens`
    tokens, that the last `overflow` tokens of the reply reach into: all of it once they reach its start."""
    if overflow <= 0:
        return 0, 0
    if overflow >= tokens:
        return chars, tokens
    return min(chars, math.ceil(overflow * per_token)), overflow


def _plural(number: int, noun: str) -> str:
    """`number` and `noun`, plural but for one."""
    return f"{number} {noun}" if number == 1 else f"{number} {noun}s"


def _reported_reasoning(usage: dict[str, Any]) -> int:
    details = usage.get("completion_tokens_details")
    return _int(details.get("reasoning_tokens")) if isinstance(details, dict) else 0


def _to_resume(saved: RunState | None, digest: str, limits: Limits) -> RunState | None:
    """The checkpoint to take up: an unfinished run of this task, one that its server, its model or a
    pattern failed, or one that reached a limit now raised."""
    if saved is None or saved.prompt_hash != digest:
        return None
    if (
        saved.phase == "failed"
        and saved.limit_reached is not None
        and saved.resume_phase
        and getattr(limits, saved.limit_reached, 0) > saved.limit_at
    ):
        # Its work is whole, and what ended it allows more now: it goes on as it was.
        return dataclasses.replace(
            saved,
            phase=saved.resume_phase,
            resume_phase=None,
            failure=None,
            diagnostic="",
            limit_reached=None,
            limit_at=0,
        )
    if saved.phase == "failed" and saved.failure == "unchecked":
        # Only the check failed: the answer is whole, and this run's patterns check it again.
        return dataclasses.replace(saved, phase="answer", failure=None, diagnostic="")
    if saved.phase == "failed" and saved.failure in RESUMABLE_FAILURES and saved.resume_phase:
        # The outage or the faults are over, or this run will find out: what counted them starts again, and
        # the engine is trusted with a whole budget again.
        return dataclasses.replace(
            saved,
            phase=saved.resume_phase,
            resume_phase=None,
            failure=None,
            diagnostic="",
            recoveries=0,
            compute_errors=0,
            memory_waits=0,
            model_waited=0.0,
            budget_scale=1.0,
            budget_halvings=0,
            budget_successes=0,
        )
    return saved if saved.phase not in ("done", "failed") else None
