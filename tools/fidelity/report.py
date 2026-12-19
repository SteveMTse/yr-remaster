"""The faithfulness report: the committed one, which tallies verdicts, and the private one.

`render_public` takes only `Finding.public()` views, the verdicts alone, so no name or value from the
game's files can reach `docs/reports/fidelity.md` (D-130).
"""

from __future__ import annotations

from findings import NEEDS_NOTHING, Finding, PublicFinding, Verdict

_DASH = "—"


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
