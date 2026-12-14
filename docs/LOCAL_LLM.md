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

Three Macs serve models, and each loaded model answers one request at a time. The two
MacBooks' LM Studios are linked: each server also lists the models loaded on the other
MacBook and passes a request for one of them there. So a model runs on the Mac that has
it loaded, whichever MacBook's URL the request went to; `lms ps` on this MacBook shows
where each one is (`DEVICE`: `Local` or `MacBook-Pro-2.local`). The slots on 12 December,
after the second power cut:

| Model | Context | Loaded on | Reach it at | Use it for |
|---|---|---|---|---|
| `qwen4-35b-a3b-uncensored` | 131072 | this MacBook | either MacBook's server | whole files, revisions with the draft in context |
| `qwen/qwen4-35b-a3b` | 8192 | MacBook Pro (2) | either MacBook's server | small, fully specified tasks |
| `granite-4.2-30b` | 8192 | MacBook Pro (2) | either MacBook's server | small, fully specified tasks |
| `google/gemma-4-26b-a4b-qat` | 8192 | Mac mini | `http://wenbo-mac-mini-2024.local:1234` | small code tasks |

The MacBooks' servers are `http://localhost:1234` (this one) and
`http://MacBook-Pro-2.local:12345`. Point `delegate.py` at one with `LMSTUDIO_BASE_URL`
and `--model`. What is loaded where changes with every power cut and with Wenbo's
choices, so check it before planning parallel work.

Use the `.local` names, which survive the router handing out new addresses. Every task
runs at the highest effort with no limit short of the window, as Wenbo asked:
`--reasoning-effort high --timeout 3600`, and `--max-tokens` set to the room the prompt
leaves in the loaded window (the window less delegate.py's prompt estimate: about 6,500
on an 8K slot, 127,000 on a 131K one). Don't pass `-1`: LM Studio's MLX backend doesn't
stop a reply at the window, and one that ran on for 19 minutes past Gemma's 8K crashed
the Mac mini's GPU. An 8K model's reasoning shares its 8192 tokens with the prompt and
the answer, so give the 8K slots only a short spec and one small file or function; if an
answer is cut off, split the task or move it to a 131K slot, never turn the reasoning
down. In M2b, at that effort, the 8K slots finished Python tasks of a few functions but
spent the whole window reasoning on C# and Markdown tasks of the same size (0091, 0095,
0096, 0098), and the Mac mini's Gemma finished only tasks of one function (0093, 0097a,
0101): give those to the 131K slot. Keep this MacBook's models idle while the game is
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
- `delegate.py` retries a server it can't reach (10 s, then doubling to 5 minutes,
  `--retries`), refuses a model that isn't loaded instead of letting LM Studio load
  it with default settings, and writes its answers whole or not at all. A job whose
  log ends without the JSON summary was interrupted: run the same command again.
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
  --out .delegation/out/0042-gattling-spinup.cs \
  --reasoning-effort high --max-tokens 120000 --timeout 3600
```

The answer goes to `.delegation/out/`, the full prompt and response to
`.delegation/raw/`, and a log line to `.delegation/log.jsonl` (all git-ignored).
The tool refuses to send game-data files or secrets as context. The model must
never see original game text or data: give it type IDs, field names and the numbers
from your spec.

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
- Record new patterns here when you see them, so future specs get better.

## Reporting

Each milestone report includes a delegation table built from
`.delegation/log.jsonl`: tasks, rounds per task, how each ended (accepted as-is,
edited, rewritten), share of new lines that started as model drafts, and the top 3
failure patterns with how you'll adjust the specs.
