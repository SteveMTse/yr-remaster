"""Tests for tools/import/mission_numbers.py: the numbers that every mission goes by, on numbers of ours."""

from __future__ import annotations

import pathlib
import sys

import pytest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / "tools" / "import"))

import mission_numbers as m
from ini import parse_ini
from miniyaml import render
from test_build_missions import NUMBERS

WRITTEN = """\
MissionHouses:
	SuccessWeight: 6
	FailureWeight: -7
	RecordPercent: 50
	UnfilledTeamTime: 600
	NearlyReadyPercent: 75
	TeamDelays:
		hard: 30
		medium: 40
		easy: 50
	MostTeams:
		hard: 4
		medium: 3
		easy: 2
	MostDefensiveTeams:
		hard: 2
		medium: 1
		easy: 0
MissionTeams:
	StrayDistance: 3c0
MissionTriggers:
	RevealRadius: 5c0
"""


def test_every_number_comes_into_the_trait_that_goes_by_it() -> None:
    """A key that lists a number for each difficulty begins with the hardest."""
    written = render(m.numbers(parse_ini(NUMBERS, "rules")), "")
    assert [line for line in written.splitlines() if line] == WRITTEN.splitlines()


def test_a_missing_number_is_refused() -> None:
    with pytest.raises(m.MissionNumbersError, match="the rules have no Stray"):
        m.numbers(parse_ini(NUMBERS.replace("Stray=3", ""), "rules"))


def test_a_list_without_a_number_for_each_difficulty_is_refused() -> None:
    with pytest.raises(m.MissionNumbersError, match="TeamDelays: 30,40 has no number for each difficulty"):
        m.numbers(parse_ini(NUMBERS.replace("30,40,50", "30,40"), "rules"))
