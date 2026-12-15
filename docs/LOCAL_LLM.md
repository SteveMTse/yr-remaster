# Working with the local model (LM Studio)

## Roles

Wenbo wants the **local model to do the heavy lifting** and **Claude Code to guarantee
quality**. So, by default:

| Claude Code (you) | Local model (LM Studio) |
|-------------------|-------------------------|
| Architecture, design notes, interfaces (class and trait signatures, YAML schemas, Lua framework API) | Implementation of those interfaces |
| Test plans, and the tests for core logic (see "Independent tests") | Bulk YAML (actors, weapons, sequences), mission Lua drafts, parsers, scripts, boilerplate, and the remaining tests |
| Review of every line, builds, linters, play-testing, screenshots | Revisions in response to your review comments |
| Engine patches, determinism-critical simulation core, iOS runtime and signing, git, security | — |
| Final integration, milestone reports, the `code-reviewer` subagent pass | — |

You are the tech lead and the local model is a fast but junior engineer. Write
specs good enough that a junior engineer could do the work, review as strictly as
you would any junior engineer's code, and never merge something you wouldn't have
written yourself. **Target:** at least 70 % of new hand-written lines in a
milestone start as local-model drafts, with zero drop in quality. Report the actual
share in each milestone report.

Do the work yourself instead of delegating only when: it's in the right-hand
column's "—" rows; the spec would be longer than the code; or two review rounds
failed (see below). Record each such case in the report's delegation table with a
one-line reason.

## Setup facts

- LM Studio runs on the Mac (M5 Max, 64 GB unified memory) at
  `http://localhost:1234`. `tools/llm/delegate.py` uses its OpenAI-compatible
  `/v1/chat/completions` endpoint.
- **Model:** the ~35B Qwen model Wenbo has loaded. Its exact id goes in
  `LMSTUDIO_MODEL` in `.claude/settings.local.json`; confirm it with
  `python3 tools/llm/delegate.py --list-models`. Load it with
  `lms load <id> -c 131072 --parallel 1` (D-010: the 1M-token default ran the GPU
  out of memory), and use temperature 0.2 for code.
- It is a **reasoning model**: it thinks before answering, and the thinking counts
  against the token limit. A 175-line script cost about 13k completion tokens in
  round 1 (170 s) but only 2k in a focused revision round (29 s). A task's limit is
  the room its prompt leaves in the window (see "The three machines").
- Memory: the model, builds and the game share 64 GB. If memory pressure shows up
  during long play-tests, unload the model (`lms unload --all`) for the play-test
  and reload it afterwards.
- If LM Studio is down, tell Wenbo in `docs/STATUS.md` and continue with work that
  doesn't need it (design notes, specs, tests, reviews). Don't silently switch to
  writing everything yourself for a whole milestone.

## The three machines

Three Macs serve models. All three LM Studios are linked: each server also lists the
models loaded on the other two and passes a request for one of them there. So a model runs
on the Mac that has it loaded, whichever URL the request went to; `lms ps` on this MacBook
shows where each one is (`DEVICE`: `Local`, `MacBook-Pro-2.local` or
`wenbo-mac-mini-2024.local`). The slots on the evening of 12 December:

| Model | Context | Loaded on | Reach it at | Use it for |
|---|---|---|---|---|
| `qwen4-35b-a3b-uncensored` | 131072, 1 slot | this MacBook | any of the three servers | whole files, revisions with the draft in context |
| `qwen/qwen4-35b-a3b` | 8192, 4 slots | MacBook Pro (2) | any of the three servers | small, fully specified tasks |
| `google/gemma-4-26b-a4b-qat` | 8192, 4 slots | Mac mini | any of the three servers | small code tasks |

The servers are `http://localhost:1234` (this MacBook), `http://MacBook-Pro-2.local:12345`
and `http://wenbo-mac-mini-2024.local:1234`. Point `delegate.py` at one with `LMSTUDIO_BASE_URL`
and `--model`. What is loaded where changes with every power cut and with Wenbo's
choices, so check it before planning parallel work.

Use the `.local` names, which survive the router handing out new addresses. Every task
runs at the model's highest reasoning option with no limit on how long it reasons, as
Wenbo asked; that is `delegate.py`'s default, so pass neither `--reasoning-effort` nor
`--max-tokens` (D-064, `docs/design/llm-continuation.md`). A reply that fills its window
is continued: from the exact token while there is room, from notes the model condenses
its reasoning into when there isn't. So an 8K slot can take a task whose reasoning needs
several times its window, at the cost of more requests; still give it a short spec, since
the prompt and the notes share the 8192 tokens with every request. A spec that leaves too
little for the answer, notes and a segment of reasoning between compactions is refused up
front, with the sizes in the diagnostic. The tool sizes every
request from the exact prompt count and the loaded window, because LM Studio's MLX
backend doesn't stop a reply at the window: one that ran on for 19 minutes past Gemma's
8K crashed the Mac mini's GPU. Keep this MacBook's models idle while the game is
measured: their work shares its GPU. Because of the link that means every model `lms ps`
shows as `Local`, whichever server a task is sent to: on 12 December a task sent to
MacBook Pro (2), whose own 131K model hadn't come back from a power cut, ran here for
five minutes of an OpenGL benchmark run, which had to be measured again. Wenbo sets the
loaded context in LM Studio; don't load, unload or reconfigure models on the other Macs
yourself.

## Power cuts

The house loses power often in winter. This MacBook rides through on its battery; the
Mac mini restarts without its model, and the network drops for a few minutes.

- **Commit after every finished piece**, so a cut costs at most the piece in hand.
  Delegation drafts and specs live in git-ignored `.delegation/`, which survives
  a cut on disk but not a lost disk.
- `delegate.py` waits for a server that went away (10 s, doubling to 5 minutes) or a
  model that did (a poll a minute, which covers a linked Mac that is asleep or off), up
  to `--max-wait`, two hours by default, and then continues the reply from the text it
  had. It refuses a model that isn't loaded at the start instead of letting LM Studio
  load it with default settings, and writes its answers whole or not at all. Every step
  is checkpointed in `.delegation/state/`: a job killed by a cut, one that gave up on an
  outage longer than `--max-wait`, or one whose server kept failing until
  `--max-recoveries` ran out, resumes where it stopped when the same command runs again
  (`--fresh` starts over). The checkpoint is found by the task's id, so give
  every job one that stays the same: `--task-file` uses the file's name, or pass
  `--task-id`. An inline `--task` without an id gets a new one each run, and starts over.
- **After a cut**, check in this order: `pmset -g log | grep -E "Using (AC|Batt)"`
  (when it happened), `git status` and `git fsck` (the repo), `engine/PATCHES`
  against `engine-patches/` (the engine), `python3 tools/llm/delegate.py
  --list-models` against each server (what is loaded, with which context), and the
  logs of the jobs that were running. Ask Wenbo to reload a model that is gone.
- Measure performance only on mains power (`pmset -g batt` says `AC Power`): on
  battery the Mac may slow down, and the numbers mean nothing.

## Calling it

1. **MCP tools** (preferred inside Claude Code): `mcp__lmstudio__delegate_task` and
   `mcp__lmstudio__list_local_models`, from `.mcp.json`, which runs the server with the repo venv's
   Python (`.venv`, set up from `requirements-dev.txt`; D-008).
2. **CLI** (same behaviour; use it for background runs):

```bash
python3 tools/llm/delegate.py \
  --task-file .delegation/tasks/0042-gattling-spinup.md \
  --context OpenRA.Mods.YR/Traits/SpinUpWeapon.cs docs/design/gattling.md \
  --out .delegation/out/0042-gattling-spinup.cs --expect-code-blocks 1
```

The answer goes to `.delegation/out/` only once it is complete and valid: its reasoning
closed, its last segment ended with the model's end of sequence, it isn't empty, closes
its code blocks, doesn't end in a loop, and matches `--expect-code-blocks` and
`--expect-regex` when given. Give every task whose answer has a set form one of those,
loose enough to take any spelling that carries what you need: a proofreading task that
wants `line N: ...` or `none` gets an `--expect-regex` for that form, so that any other
answer gets another answer pass instead of passing as valid. The full exchange (prompt,
all the reasoning, the notes, the answer, and the diagnostic of a run that failed) goes
to `.delegation/raw/`, every step to `.delegation/events/<task>.jsonl`, and a summary
line to `.delegation/log.jsonl` (all git-ignored). Exit codes: 0 a valid answer; 1 bad
arguments (an empty task, a bad `--expect-regex`, a pattern too slow to check the answer
against, or a task or context file that is missing, unreadable or binary, or is one of
the game's files or a secret, which are never sent; a run stopped by a slow pattern keeps
its answer, which a rerun of the same task with a faster pattern checks); 2 not served (a
request refused, or a run that ended `unreachable`, `unstable` or `outgrown`, which the
same command resumes); 3 no valid answer within the limits (`--max-rounds`,
`--answer-attempts`, ...; a run stopped by either goes on when rerun with it raised).
`--allow-reload` lets the tool reload this MacBook's model, as it was loaded, after a
crash; it never touches the other Macs' models. The tool never sends a secret (`.env`
files, SSH keys, certificates and their keys) or the game's data: its formats (archives,
strings, art, terrain, sound, video, INI rules and maps), what the importers write
(anything in a `generated/` or `imported/` folder), and every file in the game's folder
or OpenRA's content folder, whether named directly or through a link. The model must
never see original game text or data: give it type IDs, field names and the numbers from
your spec.

## The work loop (per feature)

1. **Design** (you): the design note `docs/design/<topic>.md` with interfaces.
   Commit the interfaces as compiling stubs (signatures, `[Desc]` fields,
   `NotImplementedException` bodies) so the model fills in code against real types.
2. **Independent tests** (you): write the unit tests and the test-map scenario for
   the core behaviour *before* delegating, or delegate them as a **separate task with
   no implementation in its context**. Tests written alongside the implementation
   tend to share its bugs.
3. **Spec** (you): `.delegation/tasks/<NNNN>-<slug>.md` (template below). One task =
   one to three files, at most ~400 lines of output. Split bigger work.
4. **Draft** (model): run the delegation. While it runs (it may take minutes),
   review the previous draft or write the next spec. Run one delegation at a time,
   because they share the GPU.
5. **Review** (you), in this order:
   a. Read every line. Look for invented APIs and trait names, YAML indentation
      (tabs), determinism violations (floats, `System.Random` in tick code),
      per-tick allocations, unhandled edge cases from the design note, and leftover
      `TODO(delegate)` markers.
   b. Copy it into the tree, then build and run the linters and tests.
   c. If anything's wrong, write **review comments** (file:line, what's wrong, what
      you expect), save them as a follow-up task, and re-delegate with the previous
      output and the failing test output as context.
6. **Rounds:** up to **3** review rounds per task. After that, fix it yourself if it's
   close, or rewrite it, and note why in the delegation table.
7. **Polish** (you): naming, comments explaining *why*, and the final consistency
   pass. Then commit with the trailer
   `Delegated-To: <model id> (task <NNNN>, rounds N, accepted|edited|rewritten)`.

## Task spec template

```markdown
## Goal
One or two sentences.

## Output
Exactly which file(s), and the format. "One complete file in one fenced block."

## Interfaces and facts
The exact types, method signatures, trait names, YAML keys and Lua API functions it
may use, copied from the context files. Anything not listed must become
TODO(delegate).

## Behaviour
Numbered rules, including every edge case from the design note.

## Constraints
Determinism (no floats or System.Random in tick code), no per-tick allocations,
tabs in YAML, no new dependencies, OpenRA style, max size.

## Acceptance checks
The exact tests or test maps that must pass, and the commands you'll run.
```

Pass only the context the task needs: the stub file, the design note, one or two
similar existing files as style examples. Focused context gets much better results
from a local model than whole directories.

## What the model is good and bad at (update this as you learn)

- **Good:** YAML actor and weapon blocks from a filled-in spec; Lua mission
  drafts from `triggers.json` plus the framework API; parsers with a written format
  spec; CMake and shell scripts; test cases from a written test plan; repetitive
  edits across many similar files.
- **Watch closely:** anything touching the simulation tick (determinism and
  allocations); OpenRA APIs it may half-remember from older engine versions; error
  handling; off-by-one ranges in binary parsers.
- **Seen so far** (M0, task 0001, the pre-commit hook in bash):
  - It followed a detailed spec closely: every rule, bash 3.2 limits, NUL-safe
    reading, and shellcheck-clean on the first try; 45 of 45 independent tests passed.
  - It missed a fail-closed requirement the spec didn't spell out: `done < <(cmd)`
    hides the command's exit status. **Spec rule:** for checks and gates, state
    what must happen when a dependency (git, a file, the network) fails.
  - It defaulted to 4-space indentation in shell. **Spec rule:** name the
    indentation and point at a repo file in the same language as the style example.
  - One comment stated a wrong fact about the project (where `imported/` data comes
    from). Review comments for facts, not only code.
- **The 8K models** (M2b, tasks 0059–0063, the renderer parity tool's tests):
  - Asked to design their own fakes, they failed every time: a PNG helper that
    packed the wrong struct format, tests using fixtures they never requested,
    `exec('raise …')` in lambdas, an `or True` that made an assertion pass, tabs for
    indentation. **Spec rule:** give them the helpers and fakes as code to copy, and
    the exact data and expected value of every test; then they write good tests fast
    (MacBook Pro (2) wrote 13 tests in 36 s, ten of them right as written).
  - Whatever the spec leaves out, they guess, and guess wrong: two drafts called the
    function under test with the wrong argument types because the spec named the
    function without its signature. **Spec rule:** restate every signature, with
    parameter and return types, even when an earlier task had it.
  - Near the token limit they repeat themselves (the same test name five times) and
    invent behaviour. Keep their tasks to a dozen short tests or about 200 lines.
- **Later M2b tasks** (0065–0079: GPU tests, the benchmark runner, docs):
  - Task 0065 (Swift GPU blend tests, 131K model): its test design and arithmetic were
    right, and all ten blend modes passed once it compiled, but it half-remembered Metal's
    Swift API: an Objective-C factory method that Swift replaces with `init()`,
    `setPipelineState` for `setRenderPipelineState`, an optional encoder used unwrapped,
    `getBytes` without its `mipmapLevel:` argument, `guard let` on a call that throws.
    **Spec rule:** build its Swift before reading it closely, and give it a compiling
    example of each Apple API it must call.
  - Task 0075 (gemma, tests of the benchmark runner): asked to test a module's functions,
    it replaced those very functions with lambdas and asserted what the lambdas returned,
    so no test could fail; it also used `pytest.Never()`, which does not exist, and `time`
    without importing it. The tests were rewritten. **Spec rule:** name which functions are
    under test and must never be faked, and give the fake for every dependency.
  - Task 0079 (8K Qwen, tests): it defined again a helper the spec said the file already
    had, with a CSV header that would have failed every test. **Spec rule:** say "do not
    define X; the file has it", and look for duplicate definitions in review (ruff reports
    them as F811).
  - Task 0070: the spec asked for four dashes in one place and five in another, and the
    model filled the test with comments arguing with itself. **Spec rule:** read the spec
    once more for contradictions before sending it, and give each expected value once.
  - Task 0074 (131K model, the design note brought up to date): it followed the spec's
    facts over the old note, a mistake in the facts included, and named the conflict after
    its answer because the spec asked for doubts. **Spec rule:** ask for a list of anything
    it doubted after the code block, and read it.
- **Control tokens** (13 December, task 0495 and its retry, tests of the prompt formats):
  a task that quotes a model's own control tokens (`<|im_end|>`, `<turn|>`, `</think>`)
  can't be done by that model. LM Studio parses them as tokens even inside a chat
  message, so the model reads a marker where the spec meant text, and writing one may end
  its turn: Gemma looped on newlines at the first Gemma marker its tests needed, three
  answer passes in a row, and the 131K Qwen misread `feed("ans<|im_end|>junk")` as
  `feed("ans<junk")`. Task 0506 quoted the end-of-turn token in one case of its spec: the
  server cut the task there, and the 131K Qwen stopped at the quote where it meant to
  write the token, in its reasoning and in all three answer passes. Context files count
  too: the fake server's source quoted the turn's opening, and every task that sent it
  (0504 among them) had its prompt cut at that line. `delegate.py` now refuses a prompt
  that quotes a turn's start or end, and warns about other control tokens; a token the
  model quotes in its own reasoning or answer is sent back with a stand-in
  (`<END-THINK>`, `<IM-END>`): sent back as written, the server would read the token, and
  the model would find its reasoning or its turn ended where it had only quoted it.
  **Spec rule:** describe the tokens ("the format's `end_of_turn`") instead of quoting
  them, keep them out of the code you send as context, or write that code yourself.
- **Over-long answers on the 8K slots** (13 December, tasks 0494, 0496 and 0498, test files
  for the delegation tools on MacBook Pro 2): specs of 10 to 26 cases came back with 44 to 73
  tests, the last of them repeating whole tests written earlier, until the answers alone
  filled the 8K window and the runs ended without an answer. Continuation can't help an
  answer longer than the window. **Spec rule:** "one test per bullet, and no others"; give
  an 8K slot at most a dozen cases, and split anything larger.
- **Stopping inside a code block** (13 December, task 0498 round 2, MacBook Pro 2): after
  copying its test file out of its own reasoning, the 8K Qwen ended its turn right after the
  last line of code, before the closing fence, in all three answer passes and in a greedy
  replay, at the same token. Given one line break, it closes the block. The runner now
  continues such an answer from a line break (`stopped-in-block` in the events) instead of
  asking for it again, and 0498 then validated in two more requests.
- **Invented expected values** (13 December, round 2 of 0496 and 0498 on the 8K slots): where
  a spec gave the behaviour but not the exact text, the model made the text up (a whole
  compaction prompt, the detail of a failed reload), and 7 of 13 reload cases failed. One
  draft also nested its parametrized test inside another test function, where pytest never
  collects it. **Spec rule:** give every exact string a test compares, or ask for checks of
  its parts (`startswith`, `in`). **Review rule:** count the collected tests against the
  spec's bullets.
- **My own spec errors** (13 December, tasks 0504, 0506 and 0507): of four drafts that
  failed a test or a run, three failed on the spec, not the model, which copied each mistake
  faithfully: a call I wrote without one of its arguments, the quoted token above, and an
  expected value I had probed with a shorter prompt than the test's helpers use (19 tokens
  for 53). **Spec rule:** probe every expected value through the very helpers and fixtures
  the test will use, and copy each call from code that runs.
- **An answer only its form could have caught** (13 December, task 0562, MacBook Pro 2,
  proofreading the runner's comments): the answer was `undefined` three times and two
  lines posing as a tool's result, and it passed as valid, since nothing checked its
  form. Its reasoning had been compacted, and the compaction request left out the context
  file to save room, so the notes said the file was missing and planned to open it; the
  reasoning resumed from them wrote out a call to a tool the model doesn't have, and
  stopped without an answer. A compaction request now names the context files, says the
  model still has them, and forbids steps that open files or call tools (task 0565).
  **Spec rule:** give every task with a set answer form an `--expect-regex`.
- **A format check that rejected a good answer** (13 December, task 0564, MacBook Pro 2,
  the retry of 0562): its `--expect-regex` took only the spec's `line N:`, and the model
  wrote `file:N:`, which says the same; three answer passes failed the check, and the run
  ended without the answer it had given. **Spec rule:** a format check is there to catch
  junk: accept every spelling that carries what you need.
- **A pattern that hung the run** (14 December, task 0762, this MacBook Pro): its
  `--expect-regex`, `[\s\S]*(?:\n## [^\n]+[\s\S]*){8,}`, has an unbounded quantifier
  inside a repeated group, and on an answer it didn't match, it backtracked in the answer
  check for 21 minutes after the model had answered, until the run was killed. The check
  now runs in an interpreter of its own and gives up after 10 seconds, which ends the run
  `unchecked` (exit 1) with its answer kept: a rerun of the same task with a better
  pattern checks that answer without asking the model again. **Spec rule:** anchor every
  pattern with `\A`, and keep each repeated group to one way of matching:
  `\A(?:(?:(?!## )[^\n]*\n)*## [^\n]*\n){8}` asks for the same eight headings and takes
  one pass over the answer.
- **Answers that went in circles** (14 December, tasks 0584 and 0587, a design critique
  and a proofread on the 8K slots): from item 15 to item 25, 0584's answer alternated
  between two of its earlier findings under new item numbers, and 0587's cycled through
  the same lines in a changing order until it filled the window and the run failed
  `exhausted`. The loop check looks for text repeated exactly, so neither was stopped
  early (the design note's known limits). **Spec rule:** bound a list's length in its
  `--expect-regex`, as `\A(?:NONE|BUG: [^\n]+(?:\nBUG: [^\n]+){0,7})\n?\Z` allows at
  most eight findings, so that an answer that circles fails its check and gets an answer
  pass; and ask for what was found, never for a number of items.
- Record new patterns here when you see them, so future specs get better.

## Reporting

Each milestone report includes a delegation table built from
`.delegation/log.jsonl`: tasks, rounds per task, how each ended (accepted as-is,
edited, rewritten), share of new lines that started as model drafts, and the top 3
failure patterns with how you'll adjust the specs.
