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
  out of memory), use temperature 0.2 for code, and `--max-tokens 16384` for whole
  files.
- It is a **reasoning model**: it thinks before answering, and the thinking counts
  against `--max-tokens`. A 175-line script cost about 13k completion tokens in
  round 1 (170 s) but only 2k in a focused revision round (29 s). Never go below
  16384 for a whole file, or the answer gets cut off.
- Memory: the model, builds and the game share 64 GB. If memory pressure shows up
  during long play-tests, unload the model (`lms unload --all`) for the play-test
  and reload it afterwards.
- If LM Studio is down, tell Wenbo in `docs/STATUS.md` and continue with work that
  doesn't need it (design notes, specs, tests, reviews). Don't silently switch to
  writing everything yourself for a whole milestone.

## The three machines

Three Macs serve models, one request at a time each, so up to three tasks draft in
parallel. Point `delegate.py` at one with `LMSTUDIO_BASE_URL` and `--model`:

| Machine | Server | Model | Context | Use it for |
|---|---|---|---|---|
| MacBook Pro (this one) | `http://localhost:1234` | `qwen4-35b-a3b-uncensored` | 131072 | whole files, revisions with the draft in context |
| Mac mini | `http://wenbo-mac-mini-2024.local:1234` | `google/gemma-4-26b-a4b-qat` | 8192 | small, fully specified tasks |
| MacBook Pro (2) | `http://MacBook-Pro-2.local:12345` | `qwen/qwen4-35b-a3b` | 8192 | small, fully specified tasks |

Use the `.local` names, which survive the router handing out new addresses. Run the
8K models with `--reasoning-effort none`: prompt and answer share the 8192 tokens, so
keep a task under about 6,000 characters and `--max-tokens` near 5,000. Wenbo sets
the loaded context in LM Studio; don't load, unload or reconfigure models on the
other Macs yourself.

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
  --out .delegation/out/0042-gattling-spinup.cs --max-tokens 16384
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
- Record new patterns here when you see them, so future specs get better.

## Reporting

Each milestone report includes a delegation table built from
`.delegation/log.jsonl`: tasks, rounds per task, how each ended (accepted as-is,
edited, rewritten), share of new lines that started as model drafts, and the top 3
failure patterns with how you'll adjust the specs.
