"""How the runner recovers from a failed request: which failure an error is, and how long to wait.

The strategy for each kind is in docs/design/llm-continuation.md, in the recovery table.
"""

from __future__ import annotations

import re

from lmstudio import DelegationError, HttpStatusError, ReplyCut, ServerUnreachable, StreamFailed

RETRY_BASE_SECONDS = 10
RETRY_MAX_SECONDS = 300
HTTP_SERVER_ERROR = 500
_OVERFLOW = re.compile(r"context length|tokens to keep|context window|context size|too long|exceed", re.I)
_NOT_LOADED = re.compile(r"not loaded|no model|model not found|unknown model|no models loaded", re.I)
_TRANSIENT_STATUS = frozenset({408, 429})
# A linked Mac that is asleep, off or restarting: LM Link answers for it with these.
_GATEWAY_STATUS = frozenset({502, 503, 504})
# Failures that mean the model is unavailable for now, though the model list may still show it.
MODEL_OUTAGES = frozenset({"not-loaded", "gateway"})
# Run failures the same command takes up where they stopped: the server or the model failed, not the task.
RESUMABLE_FAILURES = frozenset({"unreachable", "unstable"})


def retry_delay(attempt: int) -> int:
    """Seconds to wait before retry number `attempt` (from zero): 10, doubling up to 5 minutes."""
    return min(RETRY_BASE_SECONDS << attempt, RETRY_MAX_SECONDS)


def failure_kind(error: DelegationError) -> str:
    """How to recover from `error`.

    One of overflow, not-loaded, gateway, compute, refused, stalled, cut and unreachable.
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
    server_side = status is None or status >= HTTP_SERVER_ERROR or status in _TRANSIENT_STATUS
    if _OVERFLOW.search(text) and (status is None or status < HTTP_SERVER_ERROR):
        return "overflow"
    if _NOT_LOADED.search(text):
        return "not-loaded"
    return "compute" if server_side else "refused"
