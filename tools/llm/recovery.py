"""How the runner recovers from a failed request: which failure an error is, and how long to wait.

The strategy for each kind is in docs/design/llm-continuation.md, in the recovery table.
"""

from __future__ import annotations

import re
from typing import Literal

from lmstudio import DelegationError, HttpStatusError, ReplyCut, ServerUnreachable, StreamFailed

RETRY_BASE_SECONDS = 10
RETRY_MAX_SECONDS = 300
HTTP_SERVER_ERROR = 500
_OVERFLOW = re.compile(r"context length|context window|context size|tokens to keep", re.I)
# oMLX's prefill memory guard refuses a prompt when the memory in use leaves too little for its prefill, as a
# second model loaded beside ours can. Its advice names the context length, so the guard is checked before an
# overflow.
_MEMORY_GUARD = re.compile(r"memory guard", re.I)
_NOT_LOADED = re.compile(r"not loaded|no model|model not found|unknown model|no models loaded", re.I)
_TRANSIENT_STATUS = frozenset({408, 429})
# A linked Mac that is asleep, off or restarting: LM Link answers for it with these.
_GATEWAY_STATUS = frozenset({502, 503, 504})
# Failures that mean the model is unavailable for now, though the model list may still show it.
MODEL_OUTAGES = frozenset({"not-loaded", "gateway"})
# Run failures the same command takes up where they stopped: the server or the model failed, or the model came
# back with a window too small for the run. The task itself didn't fail.
RESUMABLE_FAILURES = frozenset({"unreachable", "unstable", "outgrown"})
# The limits a run can reach and go on from once they are raised, as `Limits` names them: a checkpoint names
# the one its run reached, and a rerun looks it up by that name.
LimitName = Literal["max_rounds", "answer_attempts"]


def retry_delay(attempt: int) -> int:
    """Seconds to wait before retry number `attempt` (from zero): 10, doubling up to 5 minutes."""
    return min(RETRY_BASE_SECONDS << attempt, RETRY_MAX_SECONDS)


def failure_kind(error: DelegationError) -> str:
    """How to recover from `error`.

    One of overflow, not-loaded, gateway, compute, memory, refused, stalled, cut and unreachable.
    """
    if isinstance(error, HttpStatusError):
        return _reported_failure(error.body, error.status)
    if isinstance(error, StreamFailed):
        return _reported_failure(str(error), None)
    if isinstance(error, ReplyCut):
        return "stalled" if error.stalled else "cut"
    return "unreachable" if isinstance(error, ServerUnreachable) else "compute"


def _reported_failure(text: str, status: int | None) -> str:
    """How to recover from an error the server reported, with an HTTP status or (None) inside a stream."""
    if status in _GATEWAY_STATUS:
        return "gateway"
    if _MEMORY_GUARD.search(text):
        return "memory"
    if status in _TRANSIENT_STATUS:
        return "compute"
    server_side = status is None or status >= HTTP_SERVER_ERROR
    if _OVERFLOW.search(text) and (status is None or status < HTTP_SERVER_ERROR):
        return "overflow"
    if _NOT_LOADED.search(text):
        return "not-loaded"
    return "compute" if server_side else "refused"


class RunFailed(DelegationError):
    """The run can't go on.

    `kind` is "refused" when the request can't be served as it stands, "unreachable" when the server or the
    model didn't come back in time, "unstable" when they failed more often than --max-recoveries allows,
    "outgrown" when what the run holds no longer fits the model's window, "unchecked" when an --expect-regex
    pattern couldn't be checked against the answer in time, and "exhausted" when a limit was reached without a
    valid answer. `limit` names the limit that ended an exhausted run, as `Limits` has it, and its value: a
    rerun with it raised goes on from where the run stopped.
    """

    def __init__(
        self, message: str, *, kind: str = "exhausted", limit: tuple[LimitName, int] | None = None
    ) -> None:
        super().__init__(message)
        self.kind = kind
        self.limit = limit
