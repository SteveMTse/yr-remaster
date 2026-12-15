"""Tests for how the delegation runner recovers: the kind of each failure, and the waits between tries."""

from __future__ import annotations

import pathlib
import sys

import pytest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / "tools" / "llm"))

import lmstudio
import recovery

OVER = "The number of tokens to keep from the initial prompt is greater than the context length."

# oMLX answers a prefill its memory guard turned down with 400, and advises reducing the context length.
GUARD = (
    "oMLX prefill memory guard rejected this prompt: Prefill would require ~31.54 GB peak "
    "(current 31.03 GB + KV+SDPA 523.60 MB) but the prefill limit is 26.11 GB. Close other apps to free "
    "RAM, or reduce context length."
)

KINDS = frozenset(
    ["overflow", "not-loaded", "gateway", "compute", "memory", "refused", "stalled", "cut", "unreachable"]
)


def _http(status: int, body: str) -> lmstudio.HttpStatusError:
    """Build an HttpStatusError the way the LM Studio client raises it."""
    return lmstudio.HttpStatusError("x", status=status, body=body)


def _stream(message: str) -> lmstudio.StreamFailed:
    """Build a StreamFailed the way the LM Studio client raises it."""
    return lmstudio.StreamFailed("LM Studio failed while generating: " + message)


_ROWS: list[tuple[lmstudio.DelegationError, str, str]] = [
    (_http(400, '{"error": "' + OVER + '"}'), "overflow", "400-context-length"),
    (
        _http(400, '{"error": "the request exceeds the available context size"}'),
        "overflow",
        "400-context-size",
    ),
    (
        _http(400, '{"error": "This model is limited to a context window of 8192 tokens"}'),
        "overflow",
        "400-context-window",
    ),
    (_http(400, '{"error": "' + GUARD + '"}'), "memory", "400-memory-guard"),
    (_http(500, '{"error": "' + OVER + '"}'), "compute", "500-context-length"),
    (_http(404, '{"error": "No models loaded. Please load a model."}'), "not-loaded", "404-no-models-loaded"),
    (_http(400, '{"error": "Model not found: coder"}'), "not-loaded", "400-model-not-found"),
    (_http(502, "Bad Gateway"), "gateway", "502-bad-gateway"),
    (_http(503, ""), "gateway", "503-empty"),
    (_http(504, ""), "gateway", "504-empty"),
    (_http(500, '{"error": "fake engine failure"}'), "compute", "500-fake-engine-failure"),
    (_http(429, ""), "compute", "429-empty"),
    (_http(408, ""), "compute", "408-empty"),
    (_http(429, '{"error": "Rate limit exceeded"}'), "compute", "429-rate-limit-exceeded"),
    (_http(408, '{"error": "Request took too long"}'), "compute", "408-took-too-long"),
    (_http(429, '{"error": "' + OVER + '"}'), "compute", "429-context-length"),
    (_http(400, '{"error": "Invalid request"}'), "refused", "400-invalid-request"),
    (_stream(OVER), "overflow", "stream-overflow"),
    (_stream(GUARD), "memory", "stream-memory-guard"),
    (_stream("model not found"), "not-loaded", "stream-model-not-found"),
    (_stream("out of memory"), "compute", "stream-out-of-memory"),
    (_stream("allocation exceeds the GPU working set"), "compute", "stream-allocation-exceeds"),
    (lmstudio.ReplyCut("x", stalled=True), "stalled", "reply-cut-stalled"),
    (lmstudio.ReplyCut("x", stalled=False), "cut", "reply-cut"),
    (lmstudio.ServerUnreachable("x"), "unreachable", "server-unreachable"),
    (lmstudio.DelegationError("x"), "compute", "delegation-error"),
]


@pytest.mark.parametrize(
    ("error", "kind"),
    [(error, kind) for error, kind, _ in _ROWS],
    ids=[case_id for _, _, case_id in _ROWS],
)
def test_each_failure_gets_the_recovery_for_its_cause(error: lmstudio.DelegationError, kind: str) -> None:
    """A wrong kind wastes the run: a full window retried as an engine error overflows again."""
    assert recovery.failure_kind(error) == kind


def test_the_table_reaches_every_recovery() -> None:
    """A recovery that no row reaches would go untested."""
    returned = {recovery.failure_kind(error) for error, _, _ in _ROWS}
    expected = {kind for _, kind, _ in _ROWS}
    assert returned <= KINDS
    assert expected == KINDS


def test_retry_delay_doubles_up_to_five_minutes() -> None:
    """Waits for a server that went away grow, but never past five minutes."""
    assert [recovery.retry_delay(i) for i in range(7)] == [10, 20, 40, 80, 160, 300, 300]
