# Local-model delegation that finishes: continuation, compaction, recovery, validation

`tools/llm/delegate.py` sent one request per task and took whatever came back. This note
redesigns it so a task ends only with a complete, validated answer, or with an explicit
diagnostic. Decision record: D-064.

## Why tasks were rejected

Counted on 13 December 2026 from every branch's `Delegated-To` trailers and every run's log
in `.delegation/out/`:

- 57 tasks were rejected. About 50 ran out of tokens; 2 lost their server mid-answer (power
  cuts); 4 were reviews whose findings were wrong.
- On the two 8K slots, a third (MacBook Pro 2, 63 of 190 runs) to a half (Mac mini, 93 of
  188) of all runs stopped at the length limit, and 146 of those 156 never left their
  reasoning: no answer at all. The median prompt was about 1,500 tokens, so about 6,500 were
  left for reasoning and the answer.
- The same Qwen model on this MacBook's 131K window needed a median of 10,400 completion
  tokens per task and 33,400 at the 90th percentile; only 4 of its 158 runs ran out.
- 45 runs on the 8K slots went past their window, by up to 347 tokens: the prompt estimate
  (3.5 characters per token) undercounts code. The MLX engine does not stop at the window
  (see below), so those runs lost the start of their context without an error.
- LM Studio applied none of the `reasoning_effort: high` we sent to the local Qwen and to
  Gemma: their server logs warn "Supported settings: 'on', 'off'" and fall back to `on`.
  MacBook Pro 2's Qwen offers `xhigh`, above the `high` we sent.

So the cause is the reasoning budget, not the quality of the code: a reasoning model at full
effort needs more tokens than an 8K window holds, and one request can't give it more.

Two later causes were ours, found once the runner logged them. A spec that quoted the
end-of-turn token lost all its answer passes (below, under Segments), and the fake server's
own source quoted the turn's opening, so every task that sent it as context had its prompt
cut there. And notes asked for at most their cap in words reached the cap every time, and
were cut at their code (under Compaction).

## What the installed LM Studio supports

LM Studio 0.4.30 (`lms` commit f2451dc). Probed with small requests on 13 December; the
probe scripts are not kept, the facts are:

| Feature | Local Qwen (llama.cpp, 131K, 1 slot) | MBP2 Qwen (mlx-llm, 8K, 4 slots) | Mac mini Gemma (mlx-llm, 8K, 4 slots) |
|---|---|---|---|
| Reasoning options (`/api/v1/models` capabilities) | off, on | off, low, high, xhigh, on | off, on |
| Chat: reasoning apart from the answer | `reasoning_content`, and `reasoning_tokens` in usage | same | same |
| Streaming chat | `delta.reasoning_content` / `delta.content`; usage at the end with `stream_options.include_usage` | same | same |
| Raw `/v1/completions` (no template applied) | yes; special tokens in the prompt are parsed | yes | yes |
| Our rendering of the chat template | same prompt tokens as the server's (322 = 322 for a real task) | same (323 = 323; with `xhigh` too) | same once messages are trimmed (309 = 309; untrimmed 311) |
| Resume mid-reasoning from a raw prompt | yes, correct answer | yes, correct answer | yes, correct answer |
| End-of-reasoning marker in raw output | **not shown**: the engine drops special tokens | `</think>` shown | `<channel|>` shown |
| `/api/v0` stats | `stop_reason` (`eosFound`, `maxPredictedTokensReached`), `model_info.context_length` | same | same |
| `reasoning_effort` values the API accepts | `none`, `minimal`, `low`, `medium`, `high`, `xhigh`; `off` is HTTP 400 | same | same |
| Effect of those values | `none` off; any other on | `none` off; `minimal`/`low` low; `medium` and up high or `xhigh` | `none` off; any other on |
| A control token quoted inside a chat message | parsed as the token: the model never sees it as text | same | same |
| Prompt longer than the window | — | HTTP 400 at once | (same engine) |
| Prompt plus `max_tokens` past the window | — | **not stopped**: generates on, dropping its oldest context | (same engine) |
| Client closes the stream | — | slot idle within a second | — |
| Trailing assistant message in chat (prefill) | continued after an empty `<think></think>` | continued **inside** `<think>` | continued, then restarted |

The template facts behind the renderings:

- **Qwen4** (both Qwen models): `<|im_start|>system\nReasoning effort is set to E.<|im_end|>\n`,
  then each message as `<|im_start|>role\n…<|im_end|>\n`, then
  `<|im_start|>assistant\n<think>`. The model reasons, writes `</think>`, then the answer.
  `on` renders as `high`, the template's default; the template also defines `xhigh` and `low`.
- **Gemma 4**: `<bos><|turn>system\n<|think|>\n…<turn|>\n<|turn>user\n…<turn|>\n<|turn>model\n`,
  with each message trimmed. The model reasons inside `<|channel>thought\n…<channel|>`, then
  answers and ends its turn with `<turn|>`.

## Approach

A task is a sequence of **segments**, each one streamed request. After each segment the
runner classifies how it ended and picks the next step, until the answer validates or a limit
is reached. All state is checkpointed to disk, so a killed run resumes.

### Segments

1. **First segment: streaming chat.** The server separates reasoning from the answer; most
   tasks end here. `max_tokens` is the room the window leaves after the *exact* prompt count:
   the prompt is counted first by a non-streamed `max_tokens: 1` request.
2. **Reasoning continuation: raw completion.** The prompt is the verified rendering of the
   same chat, the reasoning-open marker, and the reasoning so far, so the model continues
   from the token where it stopped. The rendering is verified before its first use in a run,
   and again when a run resumes (the model may have been reloaded with another template):
   the server must count the same prompt tokens for it as for the chat.
3. **Answer continuation: raw completion,** ending in the reasoning, the close marker and the
   answer so far.
4. **Answer pass: raw completion** ending in the close marker, which makes the model answer
   from the reasoning it has. Used when reasoning must stop (limits, no progress, a loop),
   when it ended without an answer (an end-of-sequence inside the reasoning, or an empty
   answer), and when an answer fails validation.

**Engines that hide the markers.** llama.cpp drops special tokens from raw output, so on this
MacBook's model a raw reasoning segment can close its reasoning, answer and end its turn
without a visible trace. Continued as reasoning, that text makes the model take its own answer
for a draft and write it again: a live test did so 38 times, until the request limit. So on
such an engine a raw reasoning segment that stops at its token limit is compacted before the
reply goes on (the notes keep whatever it held, reasoning or answer), and one that ends with
an end-of-sequence gets an answer pass, behind a close marker we place ourselves. On the MLX
engine the markers are visible and the reply simply continues.

A model whose rendering can't be verified, or whose prompt contains its template's control
tokens (as a task about these very tools would), gets chat segments only: its continuation
restarts from compacted notes instead of the exact token. A prompt that quotes the model's own
control tokens is also flagged in the summary's warnings: the server parses them even inside
a chat message, so the model reads a marker where the task meant text (a live run read
`feed("ans<|im_end|>junk")` as `feed("ans<junk")`). A token that starts or ends a turn is
worse, and its prompt is refused before the first request: the model reads the task only up to
the token, and ends its reply each time it writes the token back. Task 0506 quoted the
end-of-turn token and lost its reasoning and three answer passes that way, each reply
stopping at the opening quote where the token was to go. Specs describe such tokens, and code
builds them from the formats' constants.

### Budgets

For a window `W` (the loaded context, or less with `--context-limit`). The arithmetic is one
pure module, `budget.py`: each limit is a fit test, and each size is the largest that passes
it, found by binary search, so no two places can disagree about what fits.

- every request keeps `prompt + max_tokens ≤ W − margin`, with the margin 64 tokens plus 2 %
  (rounded up) of the text fed back, since re-tokenizing generated text can differ slightly
  from the count the server reported for it. When the server counts a prompt above our
  count by more than the margin, the margin grows by the difference, up to an eighth of the
  window: a count further off is an anomaly, and a larger margin would leave no room to work
  in. No request is ever sent with `max_tokens` below 1;
- an **answer reserve** (default a quarter of the window, at least 1,024 tokens) is kept:
  notes are capped (a fifth of the window, from 256 to 8,192 tokens) and the cap lowered until
  an answer pass behind the notes keeps its reserve;
- a reasoning segment is exactly as long as one **compaction** can then take, task, notes
  and the notes it writes included. Sizing segments by the window alone split 23 of 29 live
  compactions on 8K windows in two, because the compaction request holds the task as well;
- a task is refused up front, with the window and its sizes in the diagnostic, when its
  prompt leaves too little for the answer reserve and notes, or less than a minimum segment
  to reason in before the first compaction. A long spec on an 8K window used to start with
  segments of a token or two;
- nothing stops a model for reasoning a long time: there is no wall-clock limit on a segment
  that is still producing tokens, only an idle timeout (default 10 minutes without a token)
  and a first-token timeout (default an hour, for prompt processing).

### Compaction

When the next reasoning segment would get less than the minimum segment (512 tokens, or a
sixteenth of the window), the runner asks the same model, with reasoning off, to rewrite its
notes: the earlier notes plus the reasoning since, condensed under fixed headings (results
and derivations, assumptions and constraints, rejected approaches, open problems and the next
step, then the code drafted so far, verbatim), in three quarters of their cap: asked for the
whole cap in words, live notes reached it every time and were cut, since models overshoot a
word count. The code comes last because it is the longest part: on MacBook Pro 2 every one of six compactions of a test-writing task filled its cap
with test code, and with the code second the cut took the open problems and the next step
with it. Notes cut at their cap get any open code block closed and a line saying where they
were cut, so the model doesn't take the cut code for whole. The task text goes with it,
without the context files, so the model can judge what still matters. The next raw segment
then starts its reasoning with those notes, framed as the model's own, and an instruction not
to redo the finished steps. Segments are sized for one compaction, so a compaction is split
only when the margin has widened since its segment was written (after an overflow, say): at a
paragraph break near the middle, up to three times, the halves merged in turn; if even the
smallest pieces don't fit, the run fails with a diagnostic. Notes that gain fewer than 200
characters of new or changed lines mean no progress; after two such compactions in a row the
runner moves to the answer pass. A compaction made during the answer pass, to give the answer
room, isn't counted: it can't move the run to an answer pass it is already in. Notes that
come back empty twice end the run with a diagnostic.

### Validation

An answer is accepted only if:

- its reasoning ended (the close marker or the server's split) and its last segment ended
  with an end-of-sequence, not a length limit or a broken stream;
- it isn't empty, and its code fences are balanced;
- it doesn't end in a repetition loop;
- it meets the task's own checks, when given: `--expect-code-blocks N`, `--expect-regex`.

A truncated answer is continued. When the answer leaves too little room to go on (less than
512 tokens), the runner first condenses any reasoning still uncompacted (if there are at
least 512 tokens of it), then drops the code section from the notes, since the answer now
holds the code, then the notes themselves, since the task still says what is left to write.
Only an answer that fills the window with the prompt alone fails, with a diagnostic that says
to split the task. An empty answer, one cut by a premature end-of-sequence, or
one that fails a check gets an answer pass, up to `--answer-attempts` (default 3), each after
the first 0.2 hotter and told which checks the last answer failed, as the end of its own
reasoning in a raw prompt or in the task in a chat: asked again without the reason, a model
tends to fail the same check. Notes trimmed or dropped to make room for an answer are kept
aside and given back to the answer pass, which starts the answer over and has the room again.
After the last pass the run fails with a diagnostic, never with the partial text as its
answer.

### Recovery

| Failure | Detected by | Strategy |
|---|---|---|
| Server unreachable, stream or reply cut mid-answer | connection errors, a stream without its last event | keep the partial text; wait for the server with growing pauses (10 s to 5 min, up to `--max-wait`, default 2 h); continue from the partial text |
| Stalled stream | no token for `--idle-timeout` | close the stream (the slot frees itself), then as above |
| Prompt over the window | HTTP 400 naming the context length | before anything was generated: refuse; later: widen the margin (a thirty-second of the window, at least 128 tokens, within the cap) and compact |
| Silent overflow | `prompt + completion > W` in the usage | drop the overflowing tail of the segment, widen the margin, and compact before continuing |
| Prompt undercounted | the usage's prompt count above ours | widen the margin by the difference, within the cap |
| Compute error | HTTP 500 and other 5xx but the three below, 408 or 429, or an error event in the stream | wait 10 s, doubling; on the second in a row halve every later request's budget (not a compaction's: notes cut short lose the code at their end), and double it back (to the full budget at most) after each request that succeeds; the model's state is checked before the next request |
| Linked Mac asleep, off or restarting | HTTP 502, 503 or 504 (LM Link answering for it) | poll every 60 s, up to `--max-wait` for the outage; no budget is halved: the engine didn't fail |
| Model unloaded (crash, power cut) | `/api/v1/models` | this Mac's model, with `--allow-reload`: reload it with the config it had, after `lms load --estimate-only` shows the memory is there; a model on another Mac: wait for Wenbo to reload it, polling every 60 s up to `--max-wait` |
| Model listed but not served | an error saying the model isn't loaded, while the model list still shows it | poll every 60 s, up to `--max-wait`: only a request shows when it is served again. Retrying at once spent 25 recoveries in 0.02 s |
| An outage longer than `--max-wait` | any of the waits above running out | the run fails as `unreachable`, but keeps its phase in the checkpoint: the same command run again takes it up where it stopped (`reopen`), with its counters of failures cleared. A run that failed any other way starts again |
| Window changed (reloaded with another context) | the model's config | re-plan the budgets; fail if the prompt no longer fits |
| A prompt that quotes a turn's start or end | the format's turn tokens in the system prompt or the task | refuse before the first request, naming the token: no recovery helps (Segments) |
| End-of-sequence without an answer | parse | answer pass |
| End-of-sequence inside an open code block | the answer's fences are open when its reply ends, and it doesn't end in a line break | continue the answer from a line break added to it (`stopped-in-block`), twice per answer at most; then validation and the answer pass |
| Repetition loop | a period of 50–400 characters repeated five times at the end, or (in reasoning) one line of 24 characters or more filling two thirds of the last 24 lines | close the stream and keep the loop's first round; a first loop in the reasoning is compacted with a note about it, a second one or any loop in the answer goes to the answer pass |
| No progress | three segments in a row without text; compactions that add nothing (above) | stop with a diagnostic; answer pass |

Limits are flags: `--max-rounds` (requests, default 40; the answer is forced two requests
before), `--max-compactions` (default 12), `--max-recoveries` (default 24; one outage counts
once, however many polls it takes), `--retries` and `--max-wait` for waiting on the server or
the model. No reload ever happens on another Mac, and no load setting is ever changed: a
reload reuses the context length and parallel slots the model had, and leaves
memory and offload settings (such as the MLX memory allocation of 0.75 on the other Macs) as
LM Studio has them.

### Memory

This MacBook's model shares 64 GB with builds and the game (and swap was 14 GB deep on
13 December). Before each request to a model loaded here, the runner reads
`kern.memorystatus_vm_pressure_level`; at the critical level it waits (up to 10 minutes) for
the pressure to fall before adding more work. A reload first asks `lms load --estimate-only`
and goes ahead only when LM Studio's guardrails say the model "may be loaded", and never at
critical pressure. The
other Macs can't be observed from here; their windows are small, and the exact budgets above
keep every request inside them.

### Effort

`--reasoning-effort max` (the default) asks for the model's highest option: `xhigh` where
`/api/v1/models` lists it, else `high`, else `on`. A value the model doesn't list is mapped to
the nearest it does and logged, instead of LM Studio's silent fallback. Compaction runs with
reasoning `off`: it summarizes, and its own reasoning would take the room it is meant to free.

### Checkpoints and logs

- `.delegation/state/<task>.json` holds everything needed to resume: the phase, the reasoning
  and notes, the answer so far, the counters and the budgets. It is written after every
  segment and every 10 seconds while one streams, synced to the disk before it replaces the
  last one (with `F_FULLFSYNC` on macOS, where `fsync` stops at the drive's cache), so a power
  cut leaves the old checkpoint or the new one, never an empty file. The output and the raw
  exchange are written the same way. The checkpoint is found by the task's id: `--task-file`
  gives the file's name, or `--task-id` names it; an inline `--task` without an id gets a new
  one each time, and starts over. Running the same command again resumes an
  unfinished task; `--fresh` starts over. A checkpoint resumes only the chat it came from (a
  digest of the system prompt, the prompt, the model and the effort), and a finished or
  failed run starts over.
- Every event (segment, termination, continuation, compaction, recovery, validation) is one
  JSON line in `.delegation/events/<task>.jsonl` and on standard error. It records the
  termination reason, the tokens (prompt, reasoning, answer), the context used as a share of
  the window, and the outcome.
- The final summary adds `rounds`, `continuations`, `compactions`, `recoveries`,
  `reasoning_tokens`, `answer_tokens`, `peak_context`, `validated` and `diagnostic`.
  Exit codes: 0 validated, 1 bad arguments, 2 unreachable or refused, 3 no valid answer
  within the limits (the diagnostic says why).

## Alternatives rejected

- **A bigger `max_tokens` in one request:** the 8K windows can't hold it, and on the MLX
  engine it silently overflows the window.
- **Raising the 8K windows or reloading models on the other Macs:** Wenbo's call (the slots
  stay at 8K), and the runner never touches another Mac's load settings.
- **Chat prefill to continue:** each engine renders a trailing assistant message differently
  (table above), so the same request continues in three different ways.
- **`/api/v1/chat` with `previous_response_id`:** it starts a new turn; the reasoning can't be
  resumed inside it.
- **LM Studio's context-overflow policies:** they drop context without telling the client.
- **The llama.cpp engine's reasoning budget:** it is a load setting, not a per-request one.
- **Restarting a cut task from scratch with a higher temperature:** it throws away the
  reasoning already paid for, and on an 8K window ends at the same limit.

## Interfaces

- `tools/llm/lmstudio.py`: `Server` (JSON and server-sent-event requests, with first-token
  and idle timeouts), `LoadedModel` (engine, window, slots, reasoning options), and the error
  types `ServerUnreachable`, `HttpStatusError`, `ReplyCut`, `StreamFailed`.
- `tools/llm/formats.py`: `PromptFormat` (the rendering, the reasoning markers, the control
  tokens), `QWEN4`, `GEMMA4`, `format_for(arch)`, and `ReplySplitter`, which splits raw text
  at the markers as it streams.
- `tools/llm/answers.py`: `check_answer` (the validation rules) and `find_loop`.
- `tools/llm/compaction.py`: the compaction prompt, the notes' framing, `made_progress`.
- `tools/llm/host.py`: memory pressure, the models on this Mac, and the local reload.
- `tools/llm/runstate.py`: `RunState` (the checkpoint) and `EventLog`.
- `tools/llm/continuation.py`: `Limits`, `Task`, `Runner.run()`, which returns a `RunResult`
  with the answer, the reasoning, the counters, the warnings and the diagnostic.
- `tools/llm/delegate.py` keeps its command line and context handling and hands the request
  to `Runner`.

## Tests

- Unit tests against a fake LM Studio (`tests/tools/fake_lmstudio.py`) whose scripted model
  continues any prompt from what it already holds, and which records a violation for any
  prompt that doesn't continue the reply exactly, any request that could pass the window, and
  any request to a model that isn't loaded. Like a server, it cuts a reply at its token limit
  between tokens, never inside a control token. Every scenario checks there were none: a length
  cut in the reasoning and in the answer, hidden markers, a small window, a cut stream, a
  stall, an error event, compute errors, an HTTP 400 overflow, a silent overflow, a model
  that unloads and comes back (or is reloaded, or stays away), a changed window, memory
  pressure, an unreachable server, an end-of-sequence without an answer, a loop, no
  progress, every validation rule, a kill mid-stream and the resume from its checkpoint.
- Live tests on the three Macs, each with a task that needs more than its first budget: a
  first segment capped small on purpose, then continuation to a correct answer; a window
  capped with `--context-limit` so the reasoning must be compacted; and a run killed
  mid-stream and resumed from its checkpoint.
