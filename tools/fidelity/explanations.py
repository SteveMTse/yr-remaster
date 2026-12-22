"""The reasons, written by hand in `explained.toml`, that a finding is as it should be."""

from __future__ import annotations

import fnmatch
import tomllib
from dataclasses import dataclass, replace

from findings import Finding, Verdict


class ExplanationError(ValueError):
    """`explained.toml` is malformed."""


@dataclass(frozen=True)
class Explanation:
    """One `[[explained]]` entry: the verdict it explains, the names it is limited to, and why.

    An empty `subject`, `path` or `key` matches any, but an entry names at least one of them, since a reason
    for a whole verdict would also cover findings nobody has looked at. A `path` ending in `.*` matches that
    path and every path below it. `subjects` and `keys`, when not empty, list the names one reason covers. A
    key may be a pattern, `*` standing for any text (`Voice*`), so that a family of the format's keys shares
    one reason; keys compare ignoring case, as the diff counts them.
    """

    verdict: Verdict
    reason: str
    subject: str = ""
    path: str = ""
    key: str = ""
    subjects: tuple[str, ...] = ()
    keys: tuple[str, ...] = ()

    def matches(self, finding: Finding) -> bool:
        """Whether this entry explains `finding`."""
        return (
            finding.verdict == self.verdict
            and self.subject in ("", finding.subject)
            and (not self.subjects or finding.subject in self.subjects)
            and (not self.key or _key_matches(finding.key, self.key))
            and (not self.keys or any(_key_matches(finding.key, key) for key in self.keys))
            and self._matches_path(finding.path)
        )

    def _matches_path(self, path: str) -> bool:
        if not self.path or self.path == path:
            return True
        if not self.path.endswith(".*"):
            return False
        prefix = self.path[:-2]
        return path == prefix or path.startswith(f"{prefix}.")


def _key_matches(key: str, pattern: str) -> bool:
    """Whether `key` is `pattern`, ignoring case, where `*` in it stands for any text and nothing else is
    special."""
    literal = pattern.casefold().replace("[", "[[]").replace("?", "[?]")
    return fnmatch.fnmatchcase(key.casefold(), literal)


def load_explained(text: str) -> list[Explanation]:
    """The entries of an `explained.toml` text: a list of `[[explained]]` tables.

    Each table has `verdict` (a Verdict's value other than match, explained and stale) and `reason`
    (non-empty), and at least one of `subject`, `path` and `key` (non-empty strings) or, in place of `subject`
    and `key`, `subjects` and `keys` (non-empty lists of such strings). Any other key, both forms of one name,
    no name at all, a key or a path that names every one, a missing or empty required key, a value of the
    wrong type or an unknown verdict raises ExplanationError naming the entry's position (1-based) and the
    problem. TOML syntax errors raise ExplanationError too.
    """
    try:
        parsed = tomllib.loads(text)
    except tomllib.TOMLDecodeError as error:
        raise ExplanationError(f"explained.toml: {error}") from error

    for name in parsed:
        if name != "explained":
            raise ExplanationError(f"explained.toml: unknown key {name}")

    if "explained" not in parsed:
        return []

    entries: list[Explanation] = []
    for number, table in enumerate(_tables(parsed["explained"]), 1):
        entries.append(_entry(number, table))
    return entries


def _tables(value: object) -> list[dict[str, object]]:
    """The `[[explained]]` tables of a parsed `explained.toml`, in order."""
    if not isinstance(value, list) or not all(isinstance(table, dict) for table in value):
        raise ExplanationError("explained.toml: explained must be a list of tables")
    return [table for table in value if isinstance(table, dict)]


def _entry(number: int, table: dict[str, object]) -> Explanation:
    """One `[[explained]]` table, checked and turned into an `Explanation`."""
    for name in table:
        if name not in ("verdict", "reason", "subject", "path", "key", *_LISTS):
            raise ExplanationError(f"explained.toml entry {number}: unknown key {name}")

    for name in ("verdict", "reason", "subject", "path", "key"):
        if name in table and not isinstance(table[name], str):
            raise ExplanationError(f"explained.toml entry {number}: {name} must be a string")

    values: dict[str, str] = {name: value for name, value in table.items() if isinstance(value, str)}

    for name in ("verdict", "reason"):
        if not values.get(name, "").strip():
            raise ExplanationError(f"explained.toml entry {number}: {name} is required")
    if not any(name in table for name in _NAMES):
        raise ExplanationError(f"explained.toml entry {number}: it names no {', '.join(_NAMES)}")
    for name in ("subject", "path", "key"):
        if name in values and not values[name].strip():
            raise ExplanationError(f"explained.toml entry {number}: {name} is empty")

    verdict = _verdict(number, values["verdict"])
    if verdict in (Verdict.MATCH, Verdict.EXPLAINED, Verdict.STALE):
        raise ExplanationError(
            f"explained.toml entry {number}: verdict {values['verdict']} cannot be explained"
        )

    entry = Explanation(
        verdict=verdict,
        reason=values["reason"],
        subject=values.get("subject", ""),
        path=values.get("path", ""),
        key=values.get("key", ""),
        subjects=_names(number, table, "subjects"),
        keys=_names(number, table, "keys"),
    )
    _refuse_catch_all(number, entry)
    return entry


def _refuse_catch_all(number: int, entry: Explanation) -> None:
    """Raises ExplanationError for an entry whose path or one of whose keys names every one there is, and for
    one that gives only what all findings of its verdict share: the kind of section of the unmapped keys, or
    the key that makes a section a weapon, of the weapons without one of ours."""
    if entry.path == ".*":
        raise ExplanationError(f"explained.toml entry {number}: path .* names every path")
    for name in (entry.key, *entry.keys):
        if name and not name.strip("* "):
            raise ExplanationError(f"explained.toml entry {number}: key {name} names every key")
    if entry.verdict is Verdict.UNMAPPED and not (entry.key or entry.keys):
        raise ExplanationError(f"explained.toml entry {number}: an unmapped entry must name a key")
    if entry.verdict is Verdict.UNMATCHED and not (entry.subject or entry.subjects):
        raise ExplanationError(f"explained.toml entry {number}: an unmatched entry must name a subject")


_LISTS = {"subjects": "subject", "keys": "key"}
"""The list forms of an entry's names, each with the single form it stands in for."""
_NAMES = ("subject", "path", "key", *_LISTS)
"""What an entry can name its findings by; each narrows it."""


def _names(number: int, table: dict[str, object], name: str) -> tuple[str, ...]:
    """An entry's list of names, empty when the entry has none; checked for its type and its single form."""
    if name not in table:
        return ()
    if _LISTS[name] in table:
        raise ExplanationError(f"explained.toml entry {number}: {name} and {_LISTS[name]} together")
    value = table[name]
    names = [item for item in value if isinstance(item, str)] if isinstance(value, list) else []
    if not names or names != value or not all(item.strip() for item in names):
        raise ExplanationError(f"explained.toml entry {number}: {name} must be a list of non-empty strings")
    return tuple(names)


def _verdict(number: int, value: str) -> Verdict:
    """The verdict an entry names, or a problem naming the entry's position and the value."""
    try:
        return Verdict(value)
    except ValueError:
        raise ExplanationError(f"explained.toml entry {number}: unknown verdict {value}") from None


def apply(findings: list[Finding], explanations: list[Explanation]) -> list[Finding]:
    """`findings`, each one the first matching explanation explains turned into an explained one,
    in order, followed by a `stale` finding for each explanation, or each name of its lists, that matched
    nothing (`_stale`).

    `match` findings are never explained, since no entry can name that verdict. A stale finding's subject,
    path and key are the entry's, with the unused name of its `subjects` or `keys` in its place, and its
    reason is `explains no <verdict> finding`.
    """
    used_subjects: list[set[str]] = [set() for _ in explanations]
    used_keys: list[set[str]] = [set() for _ in explanations]
    explained: list[Finding] = []
    for finding in findings:
        for index, entry in enumerate(explanations):
            if not entry.matches(finding):
                continue
            used_subjects[index].add(finding.subject)
            used_keys[index].add(finding.key)
            explained.append(finding.explained(entry.reason))
            break
        else:
            explained.append(finding)

    for index, entry in enumerate(explanations):
        explained += _stale(entry, used_subjects[index], used_keys[index])
    return explained


def _stale(entry: Explanation, used_subjects: set[str], used_keys: set[str]) -> list[Finding]:
    """The stale findings of one entry: one for the whole entry when it matched nothing, else one for each
    name of its `subjects` and `keys` that matched nothing.

    The `keys` of an `unmapped` entry are a family of the format's keys, written from its documentation, which
    need not each be found in the game's files (D-130), so such an entry goes stale only as a whole.
    """
    reason = f"explains no {entry.verdict.value} finding"
    whole = Finding(Verdict.STALE, subject=entry.subject, path=entry.path, key=entry.key, reason=reason)
    if not used_subjects:
        return [whole]
    stale = [replace(whole, subject=name) for name in entry.subjects if name not in used_subjects]
    if entry.verdict is not Verdict.UNMAPPED:
        stale += [
            replace(whole, key=name)
            for name in entry.keys
            if not any(_key_matches(key, name) for key in used_keys)
        ]
    return stale
