"""What the faithfulness harness finds, split into what may be committed and what may not.

A finding's public part is its verdict alone, which the committed report tallies over the whole
comparison. Everything else is private, since it comes from the game's files or says what they hold:
the names, which pair one of the game's types with a key or field, the reason, and the values
(docs/design/fidelity-harness.md, D-130).
"""

from __future__ import annotations

import enum
from dataclasses import dataclass, replace


class Verdict(enum.Enum):
    """How one compared value, or one key or type of the game's rules, came out."""

    MATCH = "match"
    OVERRIDDEN = "overridden"
    LOST = "lost"
    LEFT_OUT = "left-out"
    UNAPPLIED = "unapplied"
    UNMATCHED = "unmatched"
    UNCONVERTED = "unconverted"
    UNMAPPED = "unmapped"
    EXPLAINED = "explained"
    STALE = "stale"


@dataclass(frozen=True)
class PublicFinding:
    """The part of a finding that may be committed: its verdict, and the verdict an explanation replaced."""

    verdict: Verdict
    explained_as: Verdict | None


@dataclass(frozen=True)
class Finding:
    """One check's outcome.

    `subject` is our actor or weapon name, or the game's type ID for an unmatched type; `path` is the
    dotted trait and field (`Health.HP`, `Warhead@1Dam.Versus.heavy`); `key` is an INI key name. Any of
    them may be empty where the verdict has none. `count` is how many sections an `unmapped` key appears
    in, and 1 otherwise. `explained_as` keeps the verdict an explanation replaced.

    Only the verdicts are public (`public()`); the names, the reason and the count say what the game's
    files hold, and `ours` and `original` (the effective and the imported values) and `source` (the
    INI section and key they came from) are its values.
    """

    verdict: Verdict
    subject: str = ""
    path: str = ""
    key: str = ""
    reason: str = ""
    count: int = 1
    explained_as: Verdict | None = None
    ours: str = ""
    original: str = ""
    source: str = ""

    def public(self) -> PublicFinding:
        """The finding's verdicts alone, for the committed report's tallies."""
        return PublicFinding(self.verdict, self.explained_as)

    def explained(self, reason: str) -> Finding:
        """This finding, explained by `reason`."""
        return replace(self, verdict=Verdict.EXPLAINED, reason=reason, explained_as=self.verdict)


NEEDS_NOTHING = frozenset({Verdict.MATCH, Verdict.EXPLAINED})


def unexplained(findings: list[Finding]) -> list[Finding]:
    """The findings that still need a fix or an explanation."""
    return [finding for finding in findings if finding.verdict not in NEEDS_NOTHING]
