# Delegating work to local models (LM Studio)

Claude Code is the lead engineer. Local models in LM Studio are **draft writers**
for bounded tasks. They save your context and time on repetitive, well-specified
work. Their output is never trusted until you have reviewed, built and tested it.

## Setup facts

- LM Studio runs on the same Mac (M5 Max, 64 GB unified memory) at
  `http://localhost:1234`. Its OpenAI-compatible `/v1/chat/completions` is what
  `tools/llm/delegate.py` uses.
- `LMSTUDIO_MODEL` (set in `.claude/settings.local.json` → `env`) names the default
  model. List what's available with `python3 tools/llm/delegate.py --list-models`.
- Memory budget: builds, the simulator and the game share the 64 GB. Keep a single
  coding model of roughly 35 GB or less loaded (for example a 30B-class coder in
  MLX 4- to 8-bit, or a ~20B model) with a context window of 32k–64k tokens. If
  memory pressure shows up during Xcode builds or play-tests, unload the model
  (`lms unload --all`) and reload it later.
- If LM Studio is down, **don't block**: do the task yourself, and note it in
  `docs/STATUS.md`.

## Two ways to call it

1. **MCP tools** (preferred inside Claude Code): `mcp__lmstudio__delegate_task` and
   `mcp__lmstudio__list_local_models`, from `.mcp.json`. Requires `python3 -m pip
   install mcp`.
2. **CLI** (same behaviour, works without MCP and in the background):

```bash
python3 tools/llm/delegate.py \
  --task-file .delegation/tasks/0042-gattling-yaml.md \
  --context mods/yr/rules/yuri-vehicles.yaml mods/yr/rules/defaults.yaml \
  --out .delegation/out/0042-gattling.yaml
```

Output goes to `.delegation/out/`, the full prompt and response to
`.delegation/raw/`, and a log line to `.delegation/log.jsonl`. Everything under
`.delegation/` is git-ignored. The tool refuses to send game-data files (`.mix`,
`.shp`, `.csf`, …) or secrets as context.

## What to delegate

| Good fit | Why |
|----------|-----|
| Actor YAML blocks from a filled-in spec | repetitive, easy to lint with `make test` |
| First-draft Lua for a mission, from `triggers.json` + the framework API | long but mechanical; you play-test it |
| NUnit tests for code you wrote | quick to check, catches your own bugs |
| TraitInfo/Trait boilerplate after you've fixed the interfaces | pattern-following |
| Binary format parsers from a spec you wrote (CSF, SHP, TMP, INI) | checkable with unit tests and synthetic data |
| Build scripts (CMake flags for iOS libs), Info.plist, scaffolding | verifiable by running them |
| GLSL → GLSL ES ports | verifiable by compiling on device |
| Docstrings, README sections, report formatting | low risk |

**Don't delegate:** architecture and design decisions; engine or renderer changes;
the iOS runtime approach and signing; anything touching git history, security,
or file deletion; final reviews; tasks you couldn't verify within a few minutes; or
anything where the model would need original game text or data (it must never see
it; give it IDs and numbers from your spec).

## Writing the task spec

Put it in `.delegation/tasks/<NNNN>-<slug>.md` with these sections:

```markdown
## Goal
One or two sentences.

## Output
Exactly which file(s), and the format. "One complete file in one fenced block."

## Interfaces and facts
The exact types, trait names, YAML keys, Lua API functions it may use, copied
from the context files. Anything not listed here must become TODO(delegate).

## Constraints
Style (tabs in YAML), no new dependencies, max size, things to avoid.

## Acceptance checks
How you'll verify it: `make test` passes, these unit tests pass, this map loads.
```

Pass only the context files the task needs, usually 1–4. Smaller, focused context
gives better results from local models than whole directories.

## Reviewing what comes back

1. Read the result line by line. Check for invented APIs and trait names, wrong
   YAML indentation (tabs), off-by-one ranges, silently dropped requirements, and
   `TODO(delegate)` markers.
2. Copy it into the tree yourself (with edits) and run the acceptance checks.
3. If it's close, fix it yourself. If it's wrong, re-prompt with the specific
   errors, **at most twice**; after that, write it yourself.
4. Commit with a trailer: `Delegated-To: <model id> (task <NNNN>, accepted|edited)`.

## Running in parallel

A long delegation (a mission Lua draft, say) can take minutes. Start it in the
background with the CLI, keep working on something independent, then review when it
finishes. Don't run more than one delegation at a time: they share one GPU and
memory pool.

## Reporting

Each milestone report includes a table built from `.delegation/log.jsonl`: tasks
delegated, accepted as-is, accepted after edits, rejected, and the models used, plus
one line on what kind of task worked best. Use that to adjust what you delegate in
the next milestone.
