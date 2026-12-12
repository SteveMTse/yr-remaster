# Decisions

Short ADR-style records. Newest at the bottom. Format:

```
## D-NNN — Title (YYYY-MM-DD, M<N>)
Context: … Decision: … Consequences: …
```

## D-001 — Personal use only; no game data in git (2026-12-11, M0)
Context: The remaster is for Wenbo's own Mac, iPhone and iPad. The original game's
data belongs to EA. Decision: The repo holds only our code, scripts and docs. All
game data and anything derived from it (extracted, converted, upscaled) lives in the
OpenRA content folder or in git-ignored paths, enforced by a pre-commit hook.
Consequences: A fresh clone needs `make import` with Wenbo's game folder before the
`yr` mod is fully playable.

## D-002 — Base on OpenRA + OpenRA/ra2 (2026-12-11, M0)
Context: EA has not released Red Alert 2 or Yuri's Revenge source code. OpenRA is a
maintained, cross-platform engine with an RA2 mod. Decision: Build on the OpenRA/ra2
mod and add a `yr` mod; use the older community YR mods only as references.
Consequences: Engine upgrades follow OpenRA releases; we keep engine patches small.

## D-003 — Mac is the dev host; local models draft code (2026-12-11, M0)
Context: The Mac (M5 Max, 64 GB) builds both macOS and iOS and runs LM Studio.
Decision: All development on the Mac; Claude Code delegates bounded tasks to LM
Studio models per docs/LOCAL_LLM.md. Consequences: Memory is shared between models,
builds and the game; one model at a time.

## D-004 — Free Apple ID signing (2026-12-11, M0)
Context: The iOS build is only for Wenbo's devices. Decision: Development signing
with a free Apple ID; a re-sign script handles the 7-day profile expiry.
Consequences: No entitlements that need a paid account (iCloud, Game Center, push).

## D-005 — Both campaigns, YR first (2026-12-11, M0)
Decision: Rebuild the Yuri's Revenge campaigns (7 Allied + 7 Soviet) first, then the
original Red Alert 2 campaigns (12 + 12).

## D-006 — Mac first, then iOS (2026-12-11, M0)
Context: Wenbo wants the game running well on the Mac before anything else.
Decision: Milestones M0–M11 deliver the complete Mac version; the iOS spike (M12)
and port (M13) come after. Game code stays portable from the start.
Consequences: iOS risk is retired later; portability is enforced by review.

## D-007 — The local model writes most code; Claude Code guarantees quality (2026-12-11, M0)
Context: Wenbo runs a ~35B Qwen model in LM Studio and wants it to do the heavy
lifting. Decision: Claude Code designs, specifies, tests, reviews and integrates; the
local model drafts most implementation (target ≥ 70 % of new lines) under the review
loop in docs/LOCAL_LLM.md. An independent `code-reviewer` subagent and CI gate every PR.
Consequences: More review effort per line; quality bar unchanged.
