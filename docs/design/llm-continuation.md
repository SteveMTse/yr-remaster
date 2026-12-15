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
| Chat: reasoning apart from the answer | `reasoning_content`, and `reasoning_tokens` in usage, which for two replies that ended inside their reasoning fell a few hundred tokens short of it | `reasoning_content`, and `reasoning_tokens` in usage | same as MBP2 |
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

A task is a sequence of **segments**, each a single streamed request. After each segment the
runner classifies how it ended and picks the next step, until the answer validates or a limit
is reached. All state is checkpointed to disk, so a killed run resumes.

### Segments

1. **First segment: streaming chat.** The server separates reasoning from the answer; most
   tasks end here. `max_tokens` is the room the window leaves after the *exact* prompt count:
   the prompt is counted first by a non-streamed `max_tokens: 1` request.
2. **Reasoning continuation: raw completion.** The prompt is the verified rendering of the
   same chat, the reasoning-open marker, and the reasoning so far, so the model continues
   from the token where it stopped. The rendering is verified before its first use in a run,
   and again when a run resumes or the model comes back from an outage (it may have been
   reloaded with another template, or LM Link may serve it from another Mac): the server must
   count the same prompt tokens for it as for the chat.
3. **Answer continuation: raw completion.** Its prompt ends in the reasoning, the close marker
   and the answer so far.
4. **Answer pass: raw completion.** Its prompt ends in the close marker, which makes the model
   answer from the reasoning it has. Used when reasoning must stop (limits, no progress, a
   loop), when it ended without an answer (an end-of-sequence inside the reasoning, or an empty
   answer), and when an answer fails validation.

**Engines that hide the markers.** llama.cpp drops special tokens from raw output, so on this
MacBook's model a raw reasoning segment can close the reasoning, give the answer and end the
turn without a visible trace. Continued as reasoning, that text makes the model take its own
answer for a draft and write it again: in a live test the model did so 38 times, until the
request limit. So on such an engine a raw reasoning segment that stops at its token limit, or
is cut past the window, is compacted before the reply goes on, in whatever window the run goes
on in (the notes keep whatever it held, reasoning or answer), and one that ends with an
end-of-sequence gets an answer pass, behind a close marker we place ourselves. On the MLX
engine the markers are visible and the reply simply continues.

A model whose rendering can't be verified gets chat segments only: its continuation starts
again from compacted notes, not from the exact token where it stopped, and when the notes leave
it no room to reason beside them (in a smaller window, say), it goes to an answer pass, since
every new chat would carry the notes past the window. The check is a one-token raw request.
When the model is away, the runner recovers as after any other request, then makes the check
again, and so it does after one engine error (HTTP 500, 408 or 429, say). A second engine error
in a row, or any other error in answer to the check (HTTP 400, say), is taken to mean that the
engine doesn't accept raw prompts, and the run goes on in chat segments, rather than sending
the check again until its recoveries run out.

A prompt that quotes the model's own control tokens is flagged in the summary's warnings: the
server parses them even inside a chat message, so the model reads a marker where the task meant
text (a live run read `feed("ans<|im_end|>junk")` as `feed("ans<junk")`). A token that starts
or ends a turn is worse, and its prompt is refused before the first request: the model reads
the task only up to the token, and ends its reply each time it writes the token back. Task 0506
quoted the end-of-turn token and lost its reasoning and three answer passes that way, each
reply stopping at the opening quote where the token was to go. Specs describe such tokens, and
code builds them from the formats' constants. Text the model wrote that quotes one of its own
control tokens is sent back (in a raw prompt, a chat message or a compaction request) with a
stand-in in its place, such as `<END-THINK>` for the reasoning's close marker or `<IM-END>` for
the end of a Qwen turn: sent back as written, the server would read the token, and the model
would find its reasoning or its turn ended where it had only quoted it. The checkpoint
keeps the token the prompt quotes, so that a rerun that checks a kept answer without the
model still warns of it.

### Budgets

For a window `W` (the loaded context, or less with `--context-limit`). The arithmetic is one
pure module, `budget.py`: each limit is a fit test, and each size is the largest that passes
it, found by binary search, so no two places can disagree about what fits.

- every request keeps `prompt + max_tokens ≤ W − margin`, with the margin 64 tokens plus 2 %
  (rounded up) of the model's own earlier text in the request's prompt, since re-tokenizing
  generated text can differ slightly from the count the server reported for it; the task's
  prompt, and a compaction's instructions with the task, were counted by the server, and the
  margin leaves them out. When the server counts a prompt above our count by more than that
  request's margin, at least that difference is kept free from then on, on top of the margin
  (the extra is the largest difference seen), up to an eighth of the window: a count further
  off is an anomaly, and a larger margin would leave no room to work in. The
  three counts above ours in live runs were all within their requests' margins, but each
  widened the margin for the rest of its run while the check held them to the margin of a
  request that sent nothing back. No request is ever sent with `max_tokens` below 1;
- a reply's tokens are split between its reasoning and its answer by the server's count of
  the reasoning only when the reply has text in both, and the count is within a factor of
  two of the characters' share; otherwise by that share, so a reply with text in only one
  of the two has all its tokens counted there. LM Studio's llama.cpp engine counted a few
  hundred tokens of two replies that ended inside their reasoning, with no answer, outside
  the reasoning: taken as an answer the reply didn't have, they went missing from the
  reasoning sent back, and in a test the request after such a reply was sized past the
  window. Its oMLX engine counted about a fifth of the reasoning of chat replies that had
  an answer too (tasks 0834 and 0836);
- an **answer reserve** (default a quarter of the window, at least 1,024 tokens) is kept: notes
  are capped at a fifth of the window, kept within 256 to 8,192 tokens, and the cap lowered
  until notes that size leave an answer pass its reserve, and leave the compaction that
  rewrites them room for a whole segment of reasoning besides. Capped for the answer alone, the
  notes of a 3,300-token spec on an 8K window grew until only 323 tokens were left to reason in
  between compactions;
- a reasoning segment is as long as the **compaction** after it can take, with the task, the
  notes and the notes it writes. Sized by the window alone, 23 of 29 live compactions on 8K
  windows had to be made in two pieces, because the compaction request holds the task as well.
  The compaction request's own size, its instructions with the task, is counted by the server
  when the run starts, before the prompt is (so that the first segment finds the prompt still
  cached); a server that counts nothing gets an estimate;
- a task is refused up front, with the window and the sizes it can't hold in the diagnostic,
  when its prompt leaves too little for the answer reserve, notes of 256 tokens and a minimum
  segment to reason in between compactions. A long spec on an 8K window used to start with
  segments of a token or two;
- nothing stops a model from reasoning a long time: there is no wall-clock limit on a segment
  that is still producing tokens, only an idle timeout (default 10 minutes without a token)
  and a first-token timeout (default an hour, for prompt processing).

### Compaction

When the next reasoning segment would get less than the minimum segment (512 tokens or a
sixteenth of the window, whichever is larger), the runner asks the same model, with reasoning
off where the model offers that (the three models in use all do), to rewrite its notes: the
earlier notes plus the reasoning since, condensed under fixed headings (results and
derivations, assumptions and constraints, rejected approaches, open problems and the next
step, then the code drafted so far, verbatim), in at most three quarters of their cap: given
the whole cap as their length, live notes reached it every time and were cut, since models
write past the length they are given. A model with no "off" option compacts at the run's
effort and may reason before its notes, within their cap, so its notes may come back cut. The
notes alone are counted as notes: the reply's reasoning is taken out by the server's count of
it or, where the server reports none, by its share of the reply's characters. The code comes
last because it is the longest part: on MacBook Pro 2 every one of six compactions of a
test-writing task filled its cap with test code, and with the code placed before the open
problems, the cut took them and the next step with it. Notes cut at their cap get any open
code block closed and a line saying where they were cut, so the model doesn't take the cut
code to be complete; the compaction asks for the cap less those, so cut notes still keep to
it. Notes whose reply falls into a repetition loop are kept up to the end of the loop's first
round and marked the same way, their line saying they were cut where they repeated. The
request carries the task text, so that the model can judge what still matters, but not the
context files: it names them instead, with a line saying the model still has them, and its
instructions forbid notes that call anything given with the task missing, or that plan a step
that opens a file or calls a tool. Told nothing of the files, a live run's notes said its
context file was missing and planned to open it, and the model, going on from them, wrote a
call to a tool it doesn't have instead of its answer. The next raw segment then starts its
reasoning with those notes, framed as the model's own, and an instruction not to redo the
finished steps.

Segments are sized for one compaction, so a compaction is made in pieces only when the margin
has widened since its segment was written (after an overflow, say) or the model came back with
a smaller window: the first piece as long as the room the current notes leave, each later one
as long as the room notes at their cap leave, each cut at a paragraph break near its end where
there is one, and merged in turn. Each later piece is a request like any other. Before it, the
runner waits out memory pressure and checks the model; if the budget has changed since the
compaction began (the model came back with another window, or a server's count widened the
margin), the pieces left are planned again from what has landed. A compaction once begun runs
to its end. Until its last piece lands, the next step is always its next piece, so that no
other request (an answer pass, say) finds the reasoning half condensed. Each piece's notes are
kept as soon as they land, and the checkpoint is written with its request counted: after a
piece fails, the model comes back with another window or the run is stopped, the run goes on
from the pieces left. The pieces of one compaction are kept in the run's record of its
reasoning as one stretch. The compaction under way is kept in the checkpoint across those
steps: the notes as they stood when it began, and how many of its pieces have landed. Its
progress (below) is judged against those notes, not against what its last step added. It is
recorded as done in the checkpoint of its last piece, so a run stopped after that save never
resumes with every piece landed and the compaction unrecorded. Notes that leave no room at all
fail the run as `outgrown`, which keeps it for the model to come back with a larger window
(Recovery). Pieces that would leave no request for the answer under `--max-rounds` fail the
run with a diagnostic: as `outgrown` when the model came back with a smaller window than
the run had, which the same command takes up once the window is back and a rerun with a
larger `--max-rounds` takes up in the window it has, and otherwise as `exhausted`, which
only a rerun with a larger `--max-rounds` takes up (Limits).

Notes that gain fewer than 200 characters of new or changed lines mean no progress; after two
such compactions in a row the runner moves to the answer pass. A compaction made during the
answer pass, to give the answer room, isn't counted: it can't move the run to an answer pass it
is already in. Notes that can't be used end the run with a diagnostic after two compactions in
a row: notes that come back empty, a reply that falls into a loop before it has written any
notes, or notes from a request that ran past the window. On the MLX engine such a request goes
on, dropping the start of its input, so its notes condensed reasoning that had lost its
beginning: they are thrown away, the margin is widened, and the compaction is made again, in
pieces if it no longer fits whole. A compaction that succeeds starts the count again: failures
with a success between them are passing faults.

### Validation

An answer is accepted only if:

- its reasoning ended (the close marker or the server's split) and its last segment ended
  with an end-of-sequence, not a length limit or a broken stream;
- it isn't empty, and its code fences are balanced;
- it doesn't end in a repetition loop;
- it meets the task's own checks, when given: `--expect-code-blocks N`, `--expect-regex`.

A task's `--expect-regex` patterns run in an interpreter of their own, and get 10 seconds
together: the interpreter's lock is held for the whole of a match, so only a separate
process can stop a pattern that backtracks without end, as one with an unbounded quantifier
inside a repeated group does on an answer it doesn't match (task 0762 sat in one for 21
minutes). A run whose answer can't be checked against its patterns in time ends `unchecked`
and keeps its answer, which a rerun of the same task with new patterns checks.

A truncated answer is continued. When the answer leaves too little room to go on (less than 512
tokens), the runner first condenses any reasoning still uncompacted (if there are at least 512
tokens of it), then drops the code section from the notes, since the answer now holds the code,
then the notes themselves, since the task still says what is left to write. Only an answer that
fills the window with the prompt alone fails, with a diagnostic that says to split the task. An
empty answer, one cut by a premature end-of-sequence, or one that fails a check gets an answer
pass, up to `--answer-attempts` (default 3), each pass after the first 0.2 hotter than the one
before and told which checks the last answer failed in a note, set as the end of its own
reasoning in a raw prompt or in the task in a chat: asked again without the reason, a model
tends to fail the same check. The note goes with every continuation of that answer too. A pass
counts once its reply has ended: one the server failed is sent again as the same pass, at the
same temperature. When the prompt and the note leave less than 512 tokens to answer in, the run
fails at once, with a diagnostic that says to split the task. Notes trimmed or dropped to make
room for an answer are kept aside, and given back to the next answer pass if they leave that
pass its reserve; a compaction takes them back whole. After the last pass the run fails with a
diagnostic, never with the partial text as its answer.

### Recovery

| Failure | Detected by | Strategy |
|---|---|---|
| Server unreachable, stream or reply cut mid-answer | connection errors, a stream without its last event | keep the partial text; wait for the server with pauses growing from 10 s to 5 min, for up to `--max-wait` in all (default 2 h); continue from the partial text |
| Stalled stream | no token for `--idle-timeout` | close the stream (the slot frees itself), then as above |
| Prompt over the window | HTTP 400 naming the context length | before anything was generated: refuse; later: widen the margin (a thirty-second of the window, at least 128 tokens, within the cap) and, once the wider margin is seen to fit, compact |
| Silent overflow | `prompt + completion > W` in the usage | drop the overflowing tail of the segment, off its answer first and then off its reasoning, and only then widen the margin, so that a run the wider margin no longer fits keeps none of the tail; reasoning cut goes on from what is left of it, which is condensed first once the wider margin is seen to fit (a run that fails as `outgrown` is taken up in a larger window, with room for it), and in any window from a raw segment on an engine that hides the markers (Engines that hide the markers); an answer cut alone is asked for again, as is the answer of an answer pass cut in its reasoning; a compaction that overflowed is made again (Compaction) |
| Prompt undercounted | the usage's prompt count above ours by more than the margin | keep the difference free from then on, on top of the margin (the largest difference seen), within the cap |
| Compute error | HTTP 500 and the other 5xx but 502, 503 and 504; 408 or 429, or an error event in the stream | wait 10 s, doubling with each compute error in a row; on the second error in a row halve every later request's budget, to an eighth at least (not a compaction's or a chat answer pass's: neither can be continued, and notes cut short lose the code at their end). The budget is doubled back after 4 requests in a row succeed, after 8 once the run has halved it twice, after 16 once three times: a server that fails again soon after is still struggling. Any failed request, of whatever kind, starts that count again; any request that succeeds, a compaction's too, counts toward it and ends a row of errors. Errors at the smallest budget halve nothing and don't add to that count. The model's state is checked before the next request |
| Memory refused | an error naming oMLX's prefill memory guard, whatever its status but 502, 503 and 504, checked before an overflow's, whose words its advice uses: the memory in use leaves too little for the prompt, as when a second model is loaded beside ours | wait 10 s, doubling with each refusal in a row up to 5 min, and send the request again. The prompt fits the window, so no budget, margin or compaction changes; each refusal counts toward `--max-recoveries` |
| Linked Mac asleep, off or restarting | HTTP 502, 503 or 504 (LM Link answering for it) | poll every 60 s, up to `--max-wait` for the outage; no budget is halved: the engine didn't fail |
| Model unloaded (crash, power cut) | `/api/v1/models` | this Mac's model, with `--allow-reload`: reload it with the config it had, after `lms load --estimate-only` shows the memory is there; a model on another Mac: wait for Wenbo to reload it, polling every 60 s up to `--max-wait` |
| Model listed but not served | an error saying the model isn't loaded, while the model list still shows it | poll every 60 s, up to `--max-wait`: only a request shows whether it is served again. Retrying at once spent 25 recoveries in 0.02 s |
| An outage longer than `--max-wait`, or recoveries spent | any of the waits above running out; `--max-recoveries` reached | the run fails as `unreachable` (an outage past `--max-wait`) or `unstable` (recoveries spent), but keeps its phase in the checkpoint: the same command run again takes it up where it stopped (`reopen`), with its failure counters cleared and its budget whole again. A run that failed any other way starts again |
| Window changed (reloaded with another context) | the model's config | re-plan the budgets, and the pieces left of a compaction under way (Compaction); a prompt or notes that no longer fit fail the run as `outgrown`, which keeps its phase in the checkpoint as `unreachable` and `unstable` do: the same command takes the run up once the model is loaded with a larger window again |
| A prompt that quotes a turn's start or end | the format's turn tokens in the system prompt or the task | refuse before the first request, naming the token: no recovery helps (Segments) |
| End-of-sequence without an answer | parse | answer pass |
| End-of-sequence inside an open code block | the answer's fences are open when its reply ends, and it doesn't end in a line break | continue the answer from a line break added to it (`stopped-in-block`), twice per answer at most; then validation and the answer pass |
| Repetition loop | a period of 50–400 characters repeated five times at the end of the reasoning, or twenty times at the end of an answer (code and data repeat rows: a table of 16 identical rows was cut after its fifth), or (in reasoning) one line of 24 characters or more filling two thirds of the last 24 lines | close the stream and keep the loop's first round; a first loop in the reasoning is compacted with a note about it, a second one or any loop in the answer goes to the answer pass; in a compaction made in pieces only the last piece's request carries that note, since only it holds the end of the reasoning |
| No progress | three segments in a row without text; compactions that add nothing (above) | stop with a diagnostic; answer pass |

Limits are flags: `--max-rounds` (requests whose replies came back, default 40; the answer is
forced two requests before the limit; a failed request counts toward `--max-recoveries`
instead, and the polls of an outage toward `--max-wait`, so that an outage the waits allow
can't use up the requests too), `--max-compactions` (compactions that free room to reason on,
default 12; once they are spent, the run answers when it next runs out of room, after one more
compaction for the answer's room if it needs one), `--max-recoveries` (default 24; one outage
counts once, however many polls it takes; past it the run stops, and the same command resumes
it), `--retries` and `--max-wait` for waiting on the server or the model (`--max-wait` bounds
each outage; a request that succeeds ends one). A run stopped by `--max-rounds` or
`--answer-attempts` keeps its work: a rerun with that limit raised takes it up where it
stopped, and one without starts over, since it would stop in the same place. No reload ever
happens on another Mac, and no load setting is ever changed: a reload reuses the context length
and parallel slots the model had, and leaves memory and offload settings (such as the MLX
memory allocation of 0.75 on the other Macs) as LM Studio has them.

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

### The next step

Before each request the runner checks the run's state in this order, and the first row that
matches decides what it sends. A row marked ↳ is a case of the helper named in the row
above it. "Answer next" (`_force_answer`) puts the run back in its reasoning phase with
`st.force_answer` set, so that a later row leads it to the answer pass.

| When | Next step | Why |
|---|---|---|
| `st.phase == "answer"` and `st.answer_finished` | check the answer | the answer is whole: only its check is left, made before the server is contacted |
| `st.rounds >= --max-rounds` | stop with an error | no valid answer within the limit; a rerun with it raised goes on |
| `st.phase == "reasoning"`, not `st.force_answer`, and `st.rounds >= --max-rounds - 2` | answer next | the request limit is near |
| `st.notes_before_compaction` is set | `compact` | a compaction once begun runs to its end, so no other step finds the reasoning half condensed |
| `st.phase == "answer"` | `_next_in_answer()` decides (↳ below); when it gives no step, the rows after it do | an unfinished answer is continued where it can be |
| ↳ not `_raw_ok()` | answer next | an answer can only be continued from a raw prompt |
| ↳ `_answer_room() >= MIN_SEGMENT` | `answer` | room for at least a minimum segment of the answer |
| ↳ `st.reasoning_tokens >= MIN_SEGMENT` | `compact` | reasoning worth keeping is condensed; a scrap of it isn't worth a request |
| ↳ `_make_answer_room()` frees room | `answer` | the notes' code goes first, then the notes and any scrap of reasoning |
| ↳ otherwise | stop with an error | the prompt and the answer alone leave no room: split the task, or use a larger window |
| `st.must_compact` and `st.reasoning_tokens > 0` | `compact`, and answer next once `--max-compactions` is spent | the reasoning must be condensed to go on; past the limit, it is condensed for the answer, which comes next |
| `st.force_answer` | `_next_toward_answer()` decides (↳ below) | the run has been told to answer |
| ↳ `st.reasoning_tokens > 0`, and not `_raw_ok()` or `_answer_pass_room() < _answer_reserve()` | `compact` | the pass would have too little room, or can't take the reasoning back (a chat) |
| ↳ otherwise | `answer-pass` | the whole answer is asked for |
| `st.rounds == 0`, no `st.reasoning` and no `st.notes` | `first` | nothing has been sent yet |
| otherwise | `_next_in_reasoning()` decides (↳ below) | the run reasons on |
| ↳ `_raw_ok()` and room for a minimum segment | `reasoning` | the reasoning goes on from its last token |
| ↳ not `_raw_ok()`, `st.reasoning_tokens == 0`, and room for a minimum segment | `restart` | a chat can't go on from a token: a new one starts from the notes |
| ↳ `st.reasoning_tokens > 0` and `--max-compactions` not spent | `compact` | reasoning with no room left after it, or in a chat reply that can't be resumed, is condensed |
| ↳ `st.reasoning_tokens > 0` | answer next, then `_next_toward_answer()` (↳ above) | the compaction limit is reached |
| ↳ otherwise | answer next, then `answer-pass` | no room is left to reason in |

### Checkpoints and logs

- `.delegation/state/<task>.json` holds everything needed to resume: the phase, the reasoning
  and notes, the answer so far, the counters and the budgets. It is written after every segment
  and every 10 seconds while one streams, synced to the disk before it replaces the last one
  (with `F_FULLFSYNC` on macOS, where `fsync` stops at the drive's cache), so a power cut
  leaves the old checkpoint or the new one, never an empty file. The output and the raw
  exchange are written the same way. The checkpoint is found by the task's id: `--task-file`
  gives the file's name, or `--task-id` names it; an inline `--task` without an id gets a new
  one each time, and starts over. Running the same command again resumes an unfinished task;
  `--fresh` starts over. A checkpoint resumes only the chat it came from (a digest of the
  system prompt, the prompt, the model and the effort), and a finished run starts over, as does
  a failed one, unless it failed as `unreachable`, `unstable` or `outgrown` (Recovery), as
  `unchecked`, whose kept answer the rerun's patterns check again, or by a limit the rerun
  raises (Limits).
- Every event (segment, termination, continuation, compaction, recovery, validation) is one
  JSON line in `.delegation/events/<task>.jsonl` and on standard error. It records the
  termination reason, the tokens (prompt, reasoning, answer), the context used as a share of
  the window, and the outcome.
- The final summary adds `rounds`, `continuations`, `compactions`, `recoveries`,
  `reasoning_tokens`, `answer_tokens`, `peak_context`, `validated` and `diagnostic`. Exit
  codes: 0 validated; 1 bad arguments (an empty task, a bad `--expect-regex`, a pattern too
  slow to check the answer against, or a task or context file that is missing, unreadable
  or binary, or is one of the game's files or a secret, which are never sent; a run stopped
  by a slow pattern keeps its answer); 2 not served (a request refused, or a run that ended
  `unreachable`, `unstable` or `outgrown`, which the same command resumes); 3 no valid
  answer within the limits (the diagnostic says why; a run stopped by `--max-rounds` or
  `--answer-attempts` goes on when rerun with it raised).

## Known limits

- **Loops whose copies differ.** The loop check looks for text repeated exactly at the end
  of a reply. An answer that goes round the same points under new item numbers, or in a
  changing order, passes it: task 0584's answer validated with items 15 to 25 alternating
  between two of its earlier findings, and task 0587's cycled through the same lines until
  it filled the window, when the run failed `exhausted`. A looser check was rejected: had
  it caught 0584's answer, the whole answer would have been lost, the findings before the
  loop with it, since an answer pass writes the answer anew. A bound on a list's length in
  the task's `--expect-regex` catches such an answer (`docs/LOCAL_LLM.md`).
- **Reasoning in the answer.** An answer that goes on reasoning after the model closed its
  reasoning passes validation when its other checks pass; one of the 609 validated answers
  scanned on 14 December did. An anchored `--expect-regex` catches it in an answer of a
  fixed form, and the review of every answer catches the rest.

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
  tokens and the stand-ins that replace them in text sent back), `QWEN4`, `GEMMA4`,
  `format_for(arch)`, and `ReplySplitter`, which splits raw text at the markers as it streams.
- `tools/llm/budget.py`: `Budget`, the window's arithmetic (Budgets).
- `tools/llm/effort.py`: `choose_effort`, the request's `reasoning_effort` for the option
  meant.
- `tools/llm/recovery.py`: `failure_kind`, which recovery an error calls for,
  `retry_delay`, and `RunFailed`, the end of a run that can't go on, with its kind.
- `tools/llm/answers.py`: `check_answer` (the validation rules) and `find_loop`.
- `tools/llm/compaction.py`: the compaction prompt, the notes' framing, `made_progress`,
  `cut_for_compaction`.
- `tools/llm/host.py`: memory pressure, the models on this Mac, and the local reload.
- `tools/llm/modelwatch.py`: `ModelWatch`, which finds the task's model before each request
  and, while it is away, waits for it or reloads it on this Mac; it also waits for a server
  it can't reach, and waits out critical memory pressure.
- `tools/llm/runstate.py`: `RunState` (the checkpoint) and `EventLog`.
- `tools/llm/continuation.py`: `Limits`, `Task`, `Runner.run()`, which returns a `RunResult`
  with the answer, the reasoning, the counters, the warnings and the diagnostic.
- `tools/llm/delegate.py` keeps its command line and context handling and hands the request
  to `Runner`.

## Tests

- Unit tests against a fake LM Studio (`tests/tools/fake_lmstudio.py`) whose scripted model
  continues any prompt from what it already holds, and which records a violation for any prompt
  that doesn't continue the reply exactly, any request that could pass the window, and any
  request to a model that isn't loaded, or that sends back a control token the model quoted.
  Like a server, it cuts a reply at its token limit between tokens, never inside a control
  token. Every scenario checks there were none: a length cut in the reasoning and in the
  answer, hidden markers, a small window, a cut stream, a stall, an error event, compute
  errors, an HTTP 400 overflow, a silent overflow, a model that unloads and comes back (or is
  reloaded, or stays away), a changed window, memory pressure, an unreachable server, an
  end-of-sequence without an answer, a loop, no progress, every validation rule, a compaction
  made in pieces (stopped between them, planned again for a new window or margin, its notes cut
  by their limit or by a loop), a window that shrinks below the notes (the run kept, and
  resumed once the window is back), a kill mid-stream and the resume from its checkpoint.
- Live tests on the three Macs, each with a task that needs more than its first budget: a
  first segment capped small on purpose, then continuation to a correct answer; a window
  capped with `--context-limit` so the reasoning must be compacted; and a run killed
  mid-stream and resumed from its checkpoint.
