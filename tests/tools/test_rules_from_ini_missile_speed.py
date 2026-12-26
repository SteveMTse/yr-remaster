"""Tests for how tools/import/rules_from_ini.py reads a homing missile's speed (D-420), on small rules
and indexes of ours with made-up values."""

from __future__ import annotations

import json
import pathlib
import sys
from typing import Any

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / "tools" / "import"))
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))

import rules_from_ini as r
from test_rules_from_ini import _import_with, _node

MAPPING = """actor_lists = []
damage_warheads = ["SpreadDamage"]

[[weapon]]
ini = "ROF"
field = "ReloadDelay"
conversion = "frames"
"""

RULES = """[TSeeker]
ROF=20
Speed=30
Warhead=TNone
Projectile=TSeekerShot

[TShell]
ROF=40
Speed=30
Warhead=TNone
Projectile=TShellShot
"""


def _weapon(projectile: str, speed: str = "100") -> dict[str, Any]:
    return _node(ReloadDelay=_node("1"), Projectile=_node(projectile, Speed=_node(speed)))


def _imported(rules: str = RULES, seeker: str = "Missile") -> tuple[dict[str, Any], r.ImportSummary]:
    index = json.dumps({"actors": {}, "weapons": {"TSeeker": _weapon(seeker), "TShell": _weapon("Bullet")}})
    _, weapons, summary = _import_with(MAPPING, rules, index)
    return weapons, summary


def test_a_missile_flies_as_many_leptons_a_tick_as_the_original_a_frame() -> None:
    weapons, _ = _imported()
    assert weapons["TSeeker"]["Projectile"] == ("Missile", {"Speed": "120"})


def test_another_shot_keeps_its_hand_written_speed() -> None:
    weapons, _ = _imported()
    assert "Projectile" not in weapons["TShell"]


def test_a_weapon_whose_projectile_is_no_missile_of_ours_keeps_its_speed() -> None:
    weapons, _ = _imported(seeker="LaserZap")
    assert "Projectile" not in weapons["TSeeker"]


def test_a_missile_whose_section_gives_no_speed_keeps_ours() -> None:
    weapons, _ = _imported(RULES.replace("ROF=20\nSpeed=30\n", "ROF=20\n"))
    assert "Projectile" not in weapons["TSeeker"]


def test_a_speed_that_doesnt_convert_is_kept_and_reported() -> None:
    weapons, summary = _imported(RULES.replace("ROF=20\nSpeed=30", "ROF=20\nSpeed=fast"))
    assert "Projectile" not in weapons["TSeeker"]
    assert any(entry.startswith("[TSeeker] Speed=fast:") for entry in summary.kept)
