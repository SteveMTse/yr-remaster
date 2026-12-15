"""The task's model and its server, watched between a run's requests (docs/design/llm-continuation.md).

Before each request the runner checks that its model is still loaded, and while it is away waits for it, or
reloads it on this Mac. It waits for a server it can't reach, and holds a request to this Mac's model while
memory is critically short.
"""

from __future__ import annotations

from collections.abc import Callable

import host
from lmstudio import DelegationError, LoadedModel, Server, instance_for
from recovery import RunFailed, retry_delay
from runstate import RunState

# The window of a server that doesn't report one: the smallest any of our models is loaded with.
UNKNOWN_WINDOW = 8192
MODEL_POLL_SECONDS = 60
MEMORY_WAIT_SECONDS = 600
MEMORY_POLL_SECONDS = 30


class ModelWatch:
    """Finds the task's model on its server, and waits for it, or for the server, while it is away."""

    def __init__(
        self,
        server: Server,
        model_id: str,
        state: RunState,
        *,
        retries: int,
        max_wait: float,
        allow_reload: bool,
        log: Callable[..., None],
        sleep: Callable[[float], None],
    ) -> None:
        self._server = server
        self._model_id = model_id
        self._state = state
        self._retries = retries
        self._max_wait = max_wait
        self._allow_reload = allow_reload
        self._log = log
        self._sleep = sleep
        # The model was unavailable since it was last taken: what depends on how it is served is found again.
        self.away = False

    def find(self) -> LoadedModel | None:
        """The model as its server serves it now, or None while it isn't loaded."""
        models = self._server.loaded_models()
        if models is not None:
            return instance_for(models, self._model_id)
        # LM Studio before 0.4 has only /api/v0/models, without engines or reasoning options.
        states = self._server.model_states()
        if states is None:
            return LoadedModel(self._model_id, self._model_id, "", UNKNOWN_WINDOW, 1, "", (), None)
        state = next((s for s in states if s.id == self._model_id), None)
        if state is None or state.state != "loaded":
            return None
        window = state.loaded_context or UNKNOWN_WINDOW
        return LoadedModel(self._model_id, self._model_id, "", window, 1, "", (), None)

    def not_loaded_message(self) -> str:
        """Why a run can't start with its model: unknown to the server, or not loaded."""
        url = self._server.url
        if self._model_id not in self._server.list_models():
            return f"LM Studio at {url} has no model {self._model_id!r}; see --list-models."
        return (
            f"{self._model_id} is not loaded on {url}, as after a restart. Load it in LM Studio, then run "
            "this again: a request would load it with default settings."
        )

    def wait_for_model(self) -> LoadedModel:
        """The model once it is back: reloaded on this Mac as the run found it, where the run may, else waited
        for within --max-wait."""
        st = self._state
        self._log("model-gone", model=self._model_id, local=st.model_local)
        if st.model_local and self._allow_reload and st.model_key and st.model_window:
            outcome = host.reload_model(st.model_key, self._model_id, st.model_window, st.model_parallel or 1)
            self._log("reload", ok=outcome.ok, detail=outcome.detail)
            model = self.find() if outcome.ok else None
            if model is not None:
                self.away = True
                return model
        while True:
            self.poll(f"{self._model_id} is no longer loaded.")
            model = self.find()
            if model is not None:
                self._log("model-back", waited=st.model_waited)
                return model

    def poll(self, reason: str) -> None:
        """Wait one poll for a model that is unavailable; --max-wait bounds the polls of one outage."""
        st = self._state
        if st.model_waited + MODEL_POLL_SECONDS > self._max_wait:
            raise RunFailed(
                f"{reason} It didn't come back within {st.model_waited:g} s (--max-wait).", kind="unreachable"
            )
        self._log("wait-model", seconds=MODEL_POLL_SECONDS, waited=st.model_waited)
        self.away = True
        self._sleep(MODEL_POLL_SECONDS)
        st.model_waited += MODEL_POLL_SECONDS

    def wait_for_server(self, error: DelegationError) -> None:
        """Wait for a server that can't be reached, within --retries and --max-wait."""
        waited = 0.0
        for attempt in range(self._retries):
            delay = retry_delay(attempt)
            if waited + delay > self._max_wait:
                break
            self._log("wait-server", seconds=delay, attempt=attempt + 1, retries=self._retries)
            self._sleep(delay)
            waited += delay
            if self._server.reachable():
                self._log("server-back", waited=waited)
                return
        raise RunFailed(
            f"{error} The server didn't come back within {waited:g} s (--retries, --max-wait).",
            kind="unreachable",
        )

    def guard_memory(self) -> None:
        """Before a request to this Mac's model, wait out critical memory pressure rather than add to it."""
        if not self._state.model_local:
            return
        waited = 0
        while (host.memory_pressure() or 0) >= host.PRESSURE_CRITICAL and waited < MEMORY_WAIT_SECONDS:
            self._log("pressure-wait", seconds=MEMORY_POLL_SECONDS, waited=waited)
            self._sleep(MEMORY_POLL_SECONDS)
            waited += MEMORY_POLL_SECONDS
