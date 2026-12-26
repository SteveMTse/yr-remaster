"""tools/import/conversions.py: a crate's powerups, whose fields are a share, an animation, whether it comes
on water and, for some, an amount. The values are made up."""

from __future__ import annotations

import pathlib
import sys

import pytest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / "tools" / "import"))

from conversions import CONVERSIONS, ConversionError, powerup_amount, powerup_share


@pytest.mark.parametrize(
    ("text", "share"),
    [("12,anim,yes,300", "12"), (" 0 , anim , no ", "0"), ("7,anim,yes", "7")],
)
def test_the_share_is_the_first_field(text: str, share: str) -> None:
    assert powerup_share(text) == share


def test_the_amount_is_the_fourth_field() -> None:
    assert powerup_amount("10,anim,yes,1500") == "1500"


@pytest.mark.parametrize("text", ["10", "10,anim", "10,anim,yes,1,2", "-1,anim,yes", "x,anim,yes"])
def test_a_share_that_is_no_powerup_is_refused(text: str) -> None:
    with pytest.raises(ConversionError):
        powerup_share(text)


@pytest.mark.parametrize("text", ["10,anim,yes", "10,anim,yes,-5", "10,anim,yes,1.5"])
def test_an_amount_that_is_missing_or_not_whole_is_refused(text: str) -> None:
    with pytest.raises(ConversionError):
        powerup_amount(text)


def test_both_are_named_for_the_table() -> None:
    assert CONVERSIONS["powerup_share"] is powerup_share
    assert CONVERSIONS["powerup_amount"] is powerup_amount
