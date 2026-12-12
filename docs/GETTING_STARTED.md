# Getting started (for Wenbo)

These are the steps you do yourself, once, before handing the project to Claude Code.
After that, Claude Code works one milestone at a time and stops at each one with a PR
and a report for you to review.

## 1. Get the game (one-time)

1. Buy **Command & Conquer: The Ultimate Collection** (Steam or the EA app). It
   includes Red Alert 2 and Yuri's Revenge. The launcher is Windows-only, so install
   it on your Windows PC.
2. Copy the whole installed Red Alert 2 folder from the PC to the Mac, for example to
   `~/Games/RA2`. Check that it contains files such as `ra2.mix`, `language.mix`,
   `ra2md.mix` and `langmd.mix` (the `md` files are Yuri's Revenge).
3. Never put this folder inside the git repo.

## 2. Prepare the Mac

```bash
xcode-select --install                 # command line tools (install Xcode itself from the App Store)
brew install git gh python python@3.12 lua shellcheck luacheck   # Homebrew: https://brew.sh
gh auth login                          # sign in to GitHub
```

The engine pinned in `mod.config` needs the .NET 6 SDK. Claude Code installs it for
your user only, without sudo, in `~/.dotnet` (D-009). To use `make` in your own
terminal, add this to `~/.zprofile`:

```bash
export DOTNET_ROOT="$HOME/.dotnet"
export PATH="$DOTNET_ROOT:$PATH"
```

In Xcode → Settings → Accounts, add your **Apple ID** (the free account is fine).
Claude Code asks you to do this in M12.

## 3. Set up LM Studio

1. Install LM Studio and load your ~35B Qwen model (MLX format, 4- to 6-bit
   quantization leaves enough memory for builds and the game).
2. Load it with a context length of 64k to 128k tokens and **one** parallel slot:
   `lms load <model-id> -c 131072 --parallel 1`. Much larger contexts (the 1M
   default of some models) run the GPU out of memory on the first request
   (D-010).
3. Start the server: Developer tab → Start server, or `lms server start`. Check it:
   `curl http://localhost:1234/v1/models`.
4. Note the model id that command shows; you'll put it in step 5.

## 4. Get the private repo

Claude (in chat) already created the private repo `yr-remaster`. It holds the
upstream OpenRA/ra2 mod plus this kit, with `upstream` pointing at
`https://github.com/OpenRA/ra2`. On the Mac:

```bash
gh repo clone <your-github-user>/yr-remaster ~/Projects/yr-remaster
cd ~/Projects/yr-remaster
git remote add upstream https://github.com/OpenRA/ra2.git
# Python dev tooling (ruff, mypy, pytest, mcp) in a local venv: Homebrew's Python
# refuses `pip install --user` (docs/DECISIONS.md D-008).
python3.12 -m venv .venv && .venv/bin/pip install -r requirements-dev.txt
make hooks                             # the hooks that keep game data out of git
```

Before .NET is installed, `make hooks` also prints `dotnet: command not found`.
That comes from the Mod SDK Makefile and is harmless.

## 5. Local settings (not committed)

Copy `.claude/settings.local.example.json` to `.claude/settings.local.json` and fill in:

- `LMSTUDIO_MODEL`: the model id from step 3
- `YR_ORIGINAL_DIR`: where you copied the game, for example `/Users/<you>/Games/RA2`

## 6. Start Claude Code

```bash
cd yr-remaster
claude
```

Approve the `lmstudio` MCP server when Claude Code asks (or check it with `/mcp`).
Then give it this first prompt:

> Read CLAUDE.md, docs/PLAN.md and docs/LOCAL_LLM.md. Then start milestone M0 and
> work through it under the milestone-autonomy rules. Stop when M0's report and PR
> are ready.

## 7. The milestone loop

For each milestone:

1. Claude Code works through it, commits on an `m<N>-…` branch, opens a PR, and stops.
2. You read `docs/reports/M<N>.md`, try the build, and leave comments.
3. If it's good: merge the PR, then tell Claude Code *"M<N> merged. Continue with
   M<N+1>."* If not: tell it what to fix on the same branch.

Claude Code also stops mid-milestone for the decisions only you can make: the .NET
version, Apple account setup, the touch-control scheme, the HD art style, and
anything that turns out much bigger than planned.

## 8. iOS with a free Apple ID

Apps signed with a free account stop launching after **7 days**. Reconnect the device
and run `platform/ios/resign.sh` (Claude Code writes it in M13), or press Run in
Xcode, to reinstall it. Your saves and game files in the app's Documents folder are
kept across reinstalls as long as you don't delete the app.
