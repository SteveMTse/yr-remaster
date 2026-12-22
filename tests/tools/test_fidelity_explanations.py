"""Tests for tools/fidelity/explanations.py: the hand-written reasons that explain findings."""

from __future__ import annotations

import pathlib
import sys
from dataclasses import replace

import pytest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / "tools" / "import"))
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / "tools" / "fidelity"))

from explanations import Explanation, ExplanationError, apply, load_explained
from findings import Finding, Verdict
from report import render_private
from rules_from_ini import Mapping, load_mapping
from unused import ACTOR_SECTIONS, POWER_SECTIONS, WARHEAD_SECTIONS, WEAPON_SECTIONS

TOOLS = pathlib.Path(__file__).resolve().parents[2] / "tools"


def test_load_reads_entries() -> None:
    assert load_explained(
        '[[explained]]\nverdict = "overridden"\nreason = "why"\nsubject = "tsoldier"\npath = "Health.HP"\n'
    ) == [Explanation(Verdict.OVERRIDDEN, "why", subject="tsoldier", path="Health.HP")]


def test_load_empty_text() -> None:
    assert load_explained("") == []


def test_load_rejects_unknown_key() -> None:
    with pytest.raises(ExplanationError, match="entry 1: unknown key colour"):
        load_explained('[[explained]]\nverdict = "lost"\nreason = "r"\ncolour = "x"\n')


def test_load_rejects_another_table() -> None:
    with pytest.raises(ExplanationError, match="unknown key explaind"):
        load_explained('[[explaind]]\nverdict = "lost"\nreason = "r"\nkey = "K"\n')


@pytest.mark.parametrize("entries", ["1", "[1]", '"K"'])
def test_load_rejects_anything_but_a_list_of_tables(entries: str) -> None:
    with pytest.raises(ExplanationError, match="explained must be a list of tables"):
        load_explained(f"explained = {entries}\n")


@pytest.mark.parametrize("reason", ["", 'reason = " "\n'])
def test_load_rejects_a_missing_or_blank_reason(reason: str) -> None:
    with pytest.raises(ExplanationError, match="entry 1: reason is required"):
        load_explained(f'[[explained]]\nverdict = "lost"\n{reason}')


@pytest.mark.parametrize("verdict", ["", 'verdict = " "\n'])
def test_load_rejects_a_missing_or_blank_verdict(verdict: str) -> None:
    with pytest.raises(ExplanationError, match="entry 1: verdict is required"):
        load_explained(f'[[explained]]\nreason = "r"\nkey = "K"\n{verdict}')


@pytest.mark.parametrize("name", ["verdict", "reason", "subject", "path", "key"])
def test_load_rejects_a_name_that_is_not_text(name: str) -> None:
    """Dropped instead, the name would leave an entry that explains more than it says."""
    entry = {"verdict": '"lost"', "reason": '"r"', "subject": '"t"', "path": '"P"', "key": '"K"', name: "3"}
    lines = "".join(f"{key} = {value}\n" for key, value in entry.items())
    with pytest.raises(ExplanationError, match=f"entry 1: {name} must be a string"):
        load_explained(f"[[explained]]\n{lines}")


VERDICTS_WITH_REASONS = (
    "overridden",
    "lost",
    "left-out",
    "unapplied",
    "unmatched",
    "unconverted",
    "unmapped",
)


@pytest.mark.parametrize("name", VERDICTS_WITH_REASONS)
def test_load_takes_each_verdict_by_the_name_the_listing_prints(name: str) -> None:
    (entry,) = load_explained(f'[[explained]]\nverdict = "{name}"\nreason = "r"\nsubject = "t"\nkey = "K"\n')
    assert f"| {name} |" in render_private([Finding(entry.verdict)])


@pytest.mark.parametrize("name", ["match", "explained", "stale"])
def test_load_rejects_a_verdict_that_needs_no_reason(name: str) -> None:
    with pytest.raises(ExplanationError, match=f"entry 1: verdict {name} cannot be explained"):
        load_explained(f'[[explained]]\nverdict = "{name}"\nreason = "r"\nsubject = "tsoldier"\n')


def test_load_rejects_an_entry_that_names_nothing() -> None:
    """A reason for a whole verdict would also cover findings nobody has looked at."""
    with pytest.raises(ExplanationError, match="entry 1: it names no subject, path, key, subjects, keys"):
        load_explained('[[explained]]\nverdict = "lost"\nreason = "r"\n')


@pytest.mark.parametrize("keys", ['key = "*"', 'key = "**"', 'keys = ["K", "*"]'])
def test_load_rejects_a_key_that_names_every_key(keys: str) -> None:
    """As with no name at all, its reason would cover keys nobody has looked at."""
    with pytest.raises(ExplanationError, match=r"entry 1: key \*+ names every key"):
        load_explained(f'[[explained]]\nverdict = "unmapped"\nreason = "r"\n{keys}\n')


@pytest.mark.parametrize(
    "entry, message",
    [
        (f'verdict = "unmapped"\nsubject = "{WEAPON_SECTIONS}"', "an unmapped entry must name a key"),
        ('verdict = "unmatched"\nkey = "Warhead"', "an unmatched entry must name a subject"),
    ],
)
def test_load_rejects_a_name_that_its_whole_verdict_shares(entry: str, message: str) -> None:
    """Every unused key of a weapon has that kind of section, every weapon that isn't in ours that key."""
    with pytest.raises(ExplanationError, match=f"entry 1: {message}"):
        load_explained(f'[[explained]]\nreason = "r"\n{entry}\n')


def test_load_rejects_a_path_that_names_every_path() -> None:
    """It would cover every finding without a path as well."""
    with pytest.raises(ExplanationError, match=r"entry 1: path \.\* names every path"):
        load_explained('[[explained]]\nverdict = "lost"\nreason = "r"\npath = ".*"\n')


@pytest.mark.parametrize("name", ["subject", "path", "key"])
def test_load_rejects_an_empty_name(name: str) -> None:
    with pytest.raises(ExplanationError, match=f"entry 1: {name} is empty"):
        load_explained(f'[[explained]]\nverdict = "lost"\nreason = "r"\n{name} = " "\n')


def test_load_rejects_bad_toml() -> None:
    with pytest.raises(ExplanationError, match=r"explained\.toml"):
        load_explained("[[explained")


def test_matches_only_its_own_path() -> None:
    e = Explanation(Verdict.OVERRIDDEN, "r", subject="tsoldier", path="Health.HP")
    assert e.matches(Finding(Verdict.OVERRIDDEN, subject="tsoldier", path="Health.HP"))
    assert not e.matches(Finding(Verdict.OVERRIDDEN, subject="tsoldier", path="Health.HP.Extra"))
    assert not e.matches(Finding(Verdict.OVERRIDDEN, subject="tsoldier", path="Mobile.Speed"))
    assert not Explanation(Verdict.LOST, "r", path="Versus12").matches(Finding(Verdict.LOST, path="Versus"))


def test_matches_by_wildcard_path() -> None:
    e = Explanation(Verdict.OVERRIDDEN, "r", path="Versus.*")
    assert e.matches(Finding(Verdict.OVERRIDDEN, path="Versus"))
    assert e.matches(Finding(Verdict.OVERRIDDEN, path="Versus.heavy"))
    assert not e.matches(Finding(Verdict.OVERRIDDEN, path="VersusX"))


def test_matches_needs_same_verdict() -> None:
    assert not Explanation(Verdict.LOST, "r").matches(Finding(Verdict.OVERRIDDEN))


def test_a_stale_entry_keeps_every_name_it_gave() -> None:
    entry = Explanation(Verdict.LOST, "r", subject="tsoldier", path="Health.HP", key="Strength")
    assert apply([], [entry]) == [
        Finding(
            Verdict.STALE,
            subject="tsoldier",
            path="Health.HP",
            key="Strength",
            reason="explains no lost finding",
        )
    ]


def test_apply_explains_first_match() -> None:
    f = Finding(Verdict.LOST, subject="tsoldier", path="Health.HP")
    explanations = [
        Explanation(Verdict.LOST, "first", subject="tsoldier"),
        Explanation(Verdict.LOST, "second"),
    ]
    expected = [f.explained("first"), Finding(Verdict.STALE, reason="explains no lost finding")]
    assert apply([f], explanations) == expected


def test_an_explained_finding_keeps_all_it_said_and_gains_the_reason() -> None:
    finding = Finding(
        Verdict.LOST, subject="tsoldier", path="Health.HP", key="Strength", count=2, ours="1", source="s"
    )
    assert apply([finding], [Explanation(Verdict.LOST, "why", subject="tsoldier")]) == [
        replace(finding, verdict=Verdict.EXPLAINED, explained_as=Verdict.LOST, reason="why")
    ]


def test_apply_never_explains_match() -> None:
    m = Finding(Verdict.MATCH, subject="tsoldier")
    explanations = [Explanation(Verdict.LOST, "r", subject="tsoldier")]
    expected = [m, Finding(Verdict.STALE, subject="tsoldier", reason="explains no lost finding")]
    assert apply([m], explanations) == expected


def test_apply_keeps_input() -> None:
    findings = [Finding(Verdict.LOST)]
    apply(findings, [Explanation(Verdict.LOST, "r")])
    assert findings == [Finding(Verdict.LOST)]


def test_one_explanation_explains_every_finding_it_matches() -> None:
    findings = [Finding(Verdict.LOST, subject="tsoldier"), Finding(Verdict.LOST, subject="tsniper")]
    assert apply(findings, [Explanation(Verdict.LOST, "r")]) == [f.explained("r") for f in findings]


def test_a_list_of_subjects_and_keys_covers_each_name_it_lists() -> None:
    (entry,) = load_explained(
        '[[explained]]\nverdict = "unmapped"\nreason = "r"\nsubjects = ["a", "b"]\nkeys = ["K"]\n'
    )
    assert entry.matches(Finding(Verdict.UNMAPPED, subject="b", key="K"))
    assert not entry.matches(Finding(Verdict.UNMAPPED, subject="c", key="K"))
    assert not entry.matches(Finding(Verdict.UNMAPPED, subject="a", key="L"))


def test_each_name_of_a_list_that_explains_nothing_is_stale_on_its_own() -> None:
    entry = Explanation(Verdict.UNAPPLIED, "r", subjects=("a", "b", "c"), keys=("K", "L"))
    findings = [Finding(Verdict.UNAPPLIED, subject="b", key="K")]
    result = apply(findings, [entry])
    assert result[0] == findings[0].explained("r")
    assert [(f.verdict, f.subject, f.key) for f in result[1:]] == [
        (Verdict.STALE, "a", ""),
        (Verdict.STALE, "c", ""),
        (Verdict.STALE, "", "L"),
    ]


@pytest.mark.parametrize("subject", ["", "a"])
def test_each_unused_key_of_a_reason_about_a_type_is_stale(subject: str) -> None:
    """Whether the entry names one type or any: only an `unmapped` entry's keys are a family."""
    entry = Explanation(Verdict.UNAPPLIED, "r", subject=subject, keys=("K", "L"))
    findings = [Finding(Verdict.UNAPPLIED, subject="a", key="K")]
    assert apply(findings, [entry]) == [
        findings[0].explained("r"),
        Finding(Verdict.STALE, subject=subject, key="L", reason="explains no unapplied finding"),
    ]


def test_an_entry_of_lists_that_explains_nothing_is_stale_once() -> None:
    entry = Explanation(Verdict.UNAPPLIED, "r", subjects=("a", "b"), keys=("K", "L"))
    assert [f.verdict for f in apply([], [entry])] == [Verdict.STALE]


def test_a_used_list_entry_is_not_stale() -> None:
    entry = Explanation(Verdict.UNMATCHED, "r", subjects=("a", "b"))
    findings = [Finding(Verdict.UNMATCHED, subject="a"), Finding(Verdict.UNMATCHED, subject="b")]
    assert apply(findings, [entry]) == [finding.explained("r") for finding in findings]


@pytest.mark.parametrize(
    ("body", "message"),
    [
        ('subjects = ["a"]\nsubject = "a"\n', r"subjects and subject together"),
        ('keys = ["K"]\nkey = "K"\n', r"keys and key together"),
        ("subjects = []\n", r"subjects must be a list of non-empty strings"),
        ('keys = ["K", 1]\n', r"keys must be a list of non-empty strings"),
        ('keys = ["K", " "]\n', r"keys must be a list of non-empty strings"),
        ('keys = "K"\n', r"keys must be a list of non-empty strings"),
        ("keys = 1\n", r"keys must be a list of non-empty strings"),
    ],
)
def test_a_malformed_list_of_names_is_refused(body: str, message: str) -> None:
    with pytest.raises(ExplanationError, match=message):
        load_explained(f'[[explained]]\nverdict = "unmapped"\nreason = "r"\n{body}')


@pytest.mark.parametrize(
    ("pattern", "key", "matched"),
    [
        pytest.param("Voice*", "VoiceSelect", True, id="prefix"),
        pytest.param("*Sound", "DieSound", True, id="suffix"),
        pytest.param("Voice*", "voiceSelect", True, id="any-case"),
        pytest.param("Voice*", "Voice", True, id="empty-rest"),
        pytest.param("Cameo[1]", "Cameo1", False, id="brackets-name-no-set"),
        pytest.param("Cameo[1]", "Cameo[1]", True, id="brackets-are-literal"),
        pytest.param("Cameo?", "Cameo1", False, id="question-mark-is-no-wildcard"),
        pytest.param("Cameo?", "Cameo?", True, id="question-mark-is-literal"),
    ],
)
def test_a_key_may_be_a_pattern(pattern: str, key: str, matched: bool) -> None:
    for entry in (
        Explanation(Verdict.UNMAPPED, "r", key=pattern),
        Explanation(Verdict.UNMAPPED, "r", keys=(pattern,)),
    ):
        assert entry.matches(Finding(Verdict.UNMAPPED, key=key)) is matched


def test_a_key_list_goes_stale_only_as_a_whole() -> None:
    entry = Explanation(Verdict.UNMAPPED, "r", keys=("Voice*", "*Sound"))
    assert apply([Finding(Verdict.UNMAPPED, key="VoiceMove")], [entry]) == [
        Finding(Verdict.UNMAPPED, key="VoiceMove").explained("r")
    ]
    assert [f.verdict for f in apply([], [entry])] == [Verdict.STALE]


def committed_explanations() -> list[Explanation]:
    return load_explained((TOOLS / "fidelity" / "explained.toml").read_text(encoding="utf-8"))


def test_the_committed_explanations_are_families_of_keys_only() -> None:
    # D-130: the committed file may name families of the format's keys, never one of the game's types.
    entries = committed_explanations()
    assert entries
    for entry in entries:
        assert entry.verdict is Verdict.UNMAPPED
        assert entry.key or entry.keys
        assert not entry.path
        assert not entry.subjects
        assert entry.subject in ("", ACTOR_SECTIONS, POWER_SECTIONS, WEAPON_SECTIONS, WARHEAD_SECTIONS)


def mapped_keys(mapping: Mapping) -> dict[str, set[str]]:
    """The keys of each kind of section that a row of the mapping imports. A row for some actors alone leaves
    its key to a family for every other type."""
    actors = {row.ini for row in mapping.actor_rows if not row.actors}
    actors |= {row.ini for row in mapping.bonus_rows}
    actors |= {row.ini for row in mapping.removal_rows} | {row.ini for row in mapping.flag_inherit_rows}
    actors |= {key for row in mapping.spawner_rows for key in (row.type_key, row.count_key)}
    actors |= {key for row in mapping.occupant_power_rows for key in (row.count, row.amount)}
    for row in mapping.gattlings:
        actors |= {row.flag, row.stages, row.rate_up, row.rate_down}
        actors |= {f"{prefix}1" for prefix in (row.stage_end, row.elite_stage_end)}
    weapons = {row.ini for row in (*mapping.weapon_rows, *mapping.damage_warhead_rows)}
    return {
        ACTOR_SECTIONS: actors | {"SuperWeapon", "SuperWeapon2", "FactoryPlant"},
        POWER_SECTIONS: {row.ini for row in mapping.power_rows},
        WEAPON_SECTIONS: weapons | {"Warhead", "InfiniteMindControl"},
        WARHEAD_SECTIONS: {"Verses", *mapping.harmless_warhead_flags},
    }


def committed_reasons(kind: str, key: str) -> list[str]:
    """The reason of each committed family that covers `key` in a section of `kind`."""
    finding = Finding(Verdict.UNMAPPED, subject=kind, key=key)
    return [entry.reason for entry in committed_explanations() if entry.matches(finding)]


def test_no_committed_family_covers_a_key_the_import_reads() -> None:
    """Else the family would explain the key away on the day its mapping row went."""
    mapping = load_mapping((TOOLS / "import" / "ini_mapping.toml").read_text(encoding="utf-8"))
    for kind, keys in mapped_keys(mapping).items():
        for key in keys:
            assert committed_reasons(kind, key) == [], f"{kind} {key}"


@pytest.mark.parametrize(
    "kind, key",
    [
        (ACTOR_SECTIONS, "Image"),
        (ACTOR_SECTIONS, "Primary"),
        (ACTOR_SECTIONS, "Weapon1"),
        (ACTOR_SECTIONS, "Weapon6"),
        (ACTOR_SECTIONS, "EliteWeapon1"),
        (WEAPON_SECTIONS, "Speed"),
    ],
)
def test_a_family_with_a_key_the_import_reads_for_some_types_says_for_which(kind: str, key: str) -> None:
    """These keys have a family though the import reads them, each for one purpose that few types have."""
    (reason,) = committed_reasons(kind, key)
    assert "The import reads" in reason


def test_no_two_committed_families_cover_the_same_key() -> None:
    """Else the second reason would never be given, and could go wrong unseen."""
    entries = committed_explanations()
    for entry in entries:
        for key in (entry.key, *entry.keys):
            if not key or "*" in key:
                continue
            for kind in (ACTOR_SECTIONS, POWER_SECTIONS, WEAPON_SECTIONS, WARHEAD_SECTIONS):
                if entry.subject in ("", kind):
                    finding = Finding(Verdict.UNMAPPED, subject=kind, key=key)
                    assert sum(other.matches(finding) for other in entries) == 1, f"{kind} {key}"
