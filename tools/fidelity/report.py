"""The faithfulness reports: the committed ones, which tally verdicts and outcomes, and the private ones.

`render_public` takes only `Finding.public()` views, the verdicts alone, and `render_combat_public` only
the duels' outcomes and how many time a reload, of which it says no more than whether they are enough:
so no name or value from the game's files can reach `docs/reports/` (D-130).
"""

from __future__ import annotations

from combat import Duel, Outcome
from findings import NEEDS_NOTHING, Finding, PublicFinding, Verdict

_DASH = "—"

TIMED_DUELS = 40
"""The duels that have to pass, by PLAN.md's bar for M5. One that says nothing of its weapon's reload isn't
timed by the game's formula, so it doesn't count."""


def _cell(text: str) -> str:
    """One Markdown table cell: an em dash when empty, `|` escaped and newlines flattened otherwise."""
    if not text:
        return _DASH
    return text.replace("|", "\\|").replace("\n", " ")


def _order(verdict: Verdict) -> int:
    """The verdict's position in the declaration order, for sorting rows."""
    return list(Verdict).index(verdict)


def _render_public(findings: list[PublicFinding]) -> str:
    """The committed report's rules section, in Markdown: tallies over the whole comparison."""
    lines = ["## Rules diff", "", "| Verdict | Findings |", "| --- | --- |"]
    for verdict in Verdict:
        count = sum(1 for finding in findings if finding.verdict is verdict)
        if count > 0:
            lines.append(f"| {verdict.value} | {count} |")
    lines += ["", "### Explained, by the verdict each replaced", ""]
    explained = [finding.explained_as for finding in findings if finding.explained_as is not None]
    if not explained:
        lines.append("None.")
    else:
        lines += ["| Was | Findings |", "| --- | --- |"]
        for verdict in Verdict:
            count = sum(1 for was in explained if was is verdict)
            if count > 0:
                lines.append(f"| {verdict.value} | {count} |")
    unexplained = sum(1 for finding in findings if finding.verdict not in NEEDS_NOTHING)
    lines += ["", f"Findings needing a fix or an explanation: {unexplained}."]
    return "\n".join(lines) + "\n"


def render_public(findings: list[Finding]) -> str:
    """The committed report's rules section, in Markdown, from the findings' public views only."""
    return _render_public([finding.public() for finding in findings])


def _sections(finding: Finding) -> str:
    """How many sections hold an unmapped key; a dash for any other finding, which concerns one."""
    unmapped = finding.verdict is Verdict.UNMAPPED or finding.explained_as is Verdict.UNMAPPED
    return str(finding.count) if unmapped else _DASH


def render_private(findings: list[Finding]) -> str:
    """The private listing, in Markdown, with each finding's values and source."""
    lines = ["# Rules diff, with values (private: never commit)", ""]
    matching = sum(1 for finding in findings if finding.verdict is Verdict.MATCH)
    lines += [f"Matching values: {matching}", ""]
    differing = [finding for finding in findings if finding.verdict is not Verdict.MATCH]
    if not differing:
        lines.append("None.")
    else:
        lines.append(
            "| Verdict | Actor or weapon | Field | INI key | Sections | Ours | Original | Source | Reason |"
        )
        lines.append("| --- | --- | --- | --- | --- | --- | --- | --- | --- |")
        for finding in sorted(differing, key=lambda f: (_order(f.verdict), f.subject, f.path, f.key)):
            lines.append(
                f"| {finding.verdict.value} | {_cell(finding.subject)} | {_cell(finding.path)} "
                f"| {_cell(finding.key)} | {_sections(finding)} | {_cell(finding.ours)} "
                f"| {_cell(finding.original)} | {_cell(finding.source)} | {_cell(finding.reason)} |"
            )
    return "\n".join(lines) + "\n"


def render_combat_public(outcomes: list[Outcome], *, timed: int, log: str) -> str:
    """The committed combat report's section, in Markdown: which game it judges, how its duels came out, and
    whether the `timed` ones, which pass and time a reload, are enough. How many they are follows from the
    game's numbers alone, so it isn't said (D-130)."""
    passing = outcomes.count(Outcome.PASS)
    bar = "At least" if timed >= TIMED_DUELS else "Fewer than"
    lines = ["## Outcomes", "", f"Played: `{log}`.", f"Passing: {passing} of {len(outcomes)} duels."]
    lines += [f"{bar} {TIMED_DUELS} of those that pass time their weapon's reload.", ""]
    lines += ["| Outcome | Duels |", "| --- | --- |"]
    lines += [
        f"| {outcome.value} | {outcomes.count(outcome)} |" for outcome in Outcome if outcome in outcomes
    ]
    return "\n".join(lines) + "\n"


def render_combat_private(duels: list[Duel]) -> str:
    """The private combat listing, in Markdown: each duel's pair and its expected and measured numbers."""
    lines = [
        "# Combat checks, with numbers (private: never commit)",
        "",
        "| Case | Attacker | Target | Outcome | Shots | Hits | Reloads | Expected ticks | Measured ticks |",
        "| --- | --- | --- | --- | --- | --- | --- | --- | --- |",
    ]
    for duel in sorted(duels, key=lambda duel: duel.case.name):
        case, measured = duel.case, duel.measured
        hits = _DASH if measured is None else str(measured.hits)
        ticks = _DASH
        if measured is not None and measured.dead is not None and measured.first is not None:
            ticks = str(measured.dead - measured.first)
        lines.append(
            f"| {_cell(case.name)} | {_cell(case.attacker)} | {_cell(case.target)} "
            f"| {duel.outcome.value} | {duel.expected.shots} | {hits} | {duel.expected.reloads} "
            f"| {duel.expected.ticks} | {ticks} |"
        )
    return "\n".join(lines) + "\n"
