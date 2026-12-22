#!/usr/bin/env python3
"""Play a mission of the campaign from its start to its win or its loss, without a person, and report it.

It reads out of the mission's triggers which of them lead to the end that is asked for, and writes them
down as a plan. ``mods/yr/scripts/mission-driver.lua`` then plays a copy of the built mission: it brings
about what each of these triggers waits for, once it does. So a run shows that the mission's chain of
triggers leads to its end, that nothing crashes on the way and that no script fails. It doesn't show that
the mission is as hard as it should be.

``make missions`` has to have built the mission. The copy lies beside it, in ``mods/yr/maps/campaign/``,
which git ignores, and goes when the run is over.

Examples::

    python tools/testmaps/play_mission.py yr-allied-3
    python tools/testmaps/play_mission.py yr-allied-3 --end loses --difficulty hard
    python tools/testmaps/play_mission.py yr-allied-3 --dry-run

Exit codes: those of run_test_map.py, and 2 if the mission isn't built.
"""

from __future__ import annotations

import argparse
import pathlib
import re
import shutil
import sys
from collections.abc import Iterator, Mapping
from typing import Any, TypeAlias

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "tools" / "import"))
sys.path.insert(0, str(HERE))

import build_missions  # noqa: E402
import mission_data  # noqa: E402
import run_test_map  # noqa: E402
import triggers_dump  # noqa: E402

Thing: TypeAlias = Mapping[str, Any]
Cause: TypeAlias = tuple[str, Any]  # a kind of thing that can come about, and which one

ENDS = ("wins", "loses")  # the driver's word for each
DIFFICULTIES = ("easy", "medium", "hard")
COPY = "-play"
MAKES_TEAM = ("create-team", "reinforce", "reinforce-at", "reinforce-by-chronosphere")
DESTROYED = ("destroyed", "destroyed-by-anyone", "destroyed-not-infiltrated")
SCRIPTS = "yr|scripts/test-map.lua, plan.lua, yr|scripts/mission-driver.lua"
DEFAULT_TIMEOUT = 1800.0


def leading_to(dump: Thing, end: str) -> list[str]:
    """The triggers that bring the end, and all that lead to them: by enabling or forcing one, by the
    countdown, or by a variable that one waits for. In the mission's own order."""
    triggers = dump["triggers"]
    causes: dict[Cause, list[str]] = {}
    for name, trigger in triggers.items():
        for cause in _causes(dump, trigger):
            causes.setdefault(cause, []).append(name)

    found = set()
    following = [
        name for name, trigger in triggers.items() if any(_ends(dump, a) == end for a in trigger["actions"])
    ]
    while following:
        name = following.pop()
        if name in found:
            continue
        found.add(name)
        following += causes.get(("trigger", name), [])
        for event in triggers[name]["events"]:
            following += causes.get(_awaited(event), [])
    return [name for name in triggers if name in found]


def _ends(dump: Thing, action: Thing) -> str | None:
    """The end that an action brings, if any. What another house wins the player loses, and vice versa."""
    kind = action["action"]
    if kind == "announce-lose":
        return "loses"
    if kind not in ("win", "lose"):
        return None
    house = mission_data.houses_by_country(dump).get(mission_data.folded(action["house"]))
    return "wins" if (kind == "win") == (house == dump["basic"]["Player"]) else "loses"


def _causes(dump: Thing, trigger: Thing) -> Iterator[Cause]:
    """What a trigger brings about that another may wait for, by itself or by a team that it makes."""
    if trigger["linked"]:
        yield "trigger", trigger["linked"]
    for action in trigger["actions"]:
        kind = action["action"]
        if kind in ("enable-trigger", "force-trigger"):
            yield "trigger", action["trigger"]
        elif kind in ("set-timer", "start-timer"):
            yield "timer", None
        elif kind in MAKES_TEAM:
            team = dump["teams"].get(action["team"], {"script": None})
            script = dump["scripts"].get(team["script"], {"steps": []})
            for step in script["steps"]:
                yield from _variable(step["step"], step)
        yield from _variable(kind, action)


def _variable(kind: str, holder: Thing) -> Iterator[Cause]:
    if kind in ("set-local", "clear-local", "set-global", "clear-global"):
        change, scope = kind.split("-")
        yield f"{scope}-{change}", holder[scope]


def _awaited(event: Thing) -> Cause:
    """The cause for which an event waits, if it is one that a trigger can bring about."""
    kind = event["event"]
    if kind == "mission-timer-expired":
        return "timer", None
    return kind, event.get("local", event.get("global"))


def plan(dump: Thing, end: str, name: str) -> str:
    """The Lua table that the driver plays the mission `name` by, of the triggers that play."""
    dump = {**dump, "triggers": mission_data.select_triggers(dump, [])[0]}
    houses = mission_data.houses_by_country(dump)
    tasks = []
    for trigger in leading_to(dump, end):
        house = dump["triggers"][trigger]["house"]
        events = ", ".join(_event(event, house, houses) for event in dump["triggers"][trigger]["events"])
        tasks.append(f"\t\t{{ Trigger = {_text(trigger)}, Events = {{ {events} }} }}")
    listed = ",\n".join(tasks)
    player = _text(dump["basic"]["Player"])
    guarded = ", ".join(_text(trigger) for trigger in guarded_by(dump)) if end == "wins" else ""
    return (
        f"Plan = {{\n\tMap = {_text(name)}, End = {_text(end)}, Player = {player},\n"
        f"\tGuarded = {{ {guarded} }},\n"
        f"\tTasks = {{\n{listed}\n\t}}\n}}\n"
    )


def guarded_by(dump: Thing) -> list[str]:
    """The triggers that have the player lose as what carries their tag is destroyed."""
    return [
        name
        for name in leading_to(dump, "loses")
        if any(event["event"] in DESTROYED for event in dump["triggers"][name]["events"])
    ]


def _event(event: Thing, country: str | None, houses: Mapping[str, str]) -> str:
    """What the driver knows of an event. One that names no house means the trigger's, and one that any house
    can bring about has none."""
    country = event.get("house", country)
    fields = {"Kind": event["event"], "House": houses.get(mission_data.folded(country))}
    kind = event.get("type", event.get("building"))
    if kind is not None:
        fields["Type"] = str(kind).lower()
    return "{ " + ", ".join(f"{key} = {_text(value)}" for key, value in fields.items() if value) + " }"


def _text(text: object) -> str:
    escaped = str(text).replace("\\", "\\\\").replace('"', '\\"')
    return f'"{escaped}"'


def rules(difficulty: str) -> str:
    """What a run changes of the mission: it has the driver and its difficulty."""
    return (
        f"World:\n\tLuaScript:\n\t\tScripts: {SCRIPTS}\n"
        f"\tScriptLobbyDropdown@DIFFICULTY:\n\t\tDefault: {difficulty}\n"
    )


def with_rules(map_yaml: str) -> str:
    """The map.yaml of the copy, whose last rules are the run's."""
    changed, count = re.subn(r"^Rules: (.*)$", r"Rules: \1, play.yaml", map_yaml, flags=re.M)
    if count != 1:
        raise ValueError("the mission's map.yaml has no line of Rules")
    return changed


def main(argv: list[str] | None = None) -> int:
    """The command, which the module's docstring describes."""
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("id", help="the mission, as tools/import/missions.toml calls it")
    parser.add_argument("--end", choices=ENDS, default="wins", help="what the mission should come to")
    parser.add_argument("--difficulty", choices=DIFFICULTIES, default="medium")
    parser.add_argument("--timeout", type=float, default=DEFAULT_TIMEOUT, metavar="SECONDS")
    parser.add_argument("--dry-run", action="store_true", help="print the plan and play nothing")
    args = parser.parse_args(argv)

    try:
        _, missions = build_missions.load_list(build_missions.LIST.read_text(encoding="utf-8"))
    except build_missions.FAILURES as error:
        print(f"play_mission: {error}", file=sys.stderr)
        return run_test_map.EXIT_ERROR
    maps = [mission.map for mission in missions if mission.id == args.id]
    if not maps:
        parser.error(f"the list has no mission {args.id}")
    folder = build_missions.CAMPAIGN / args.id
    if not (folder / "map.yaml").is_file():
        print(f"play_mission: {folder} isn't built; run make missions", file=sys.stderr)
        return run_test_map.EXIT_ERROR

    generated = build_missions.GENERATED
    types = triggers_dump.load_types(triggers_dump.TYPES.read_text(encoding="utf-8"))
    try:
        dump = triggers_dump.dump(generated / "mission-maps" / maps[0], generated / "extract", types)
        map_yaml = with_rules((folder / "map.yaml").read_text(encoding="utf-8"))
    except (*build_missions.FAILURES, ValueError) as error:
        print(f"play_mission: {error}; run make missions", file=sys.stderr)
        return run_test_map.EXIT_ERROR
    copy = folder.with_name(args.id + COPY)
    text = plan(dump, args.end, copy.name)
    if args.dry_run:
        print(text, end="")
        return run_test_map.EXIT_PASSED

    shutil.rmtree(copy, ignore_errors=True)
    shutil.copytree(folder, copy)
    try:
        (copy / "plan.lua").write_text(text, encoding="utf-8")
        (copy / "play.yaml").write_text(rules(args.difficulty), encoding="utf-8")
        (copy / "map.yaml").write_text(map_yaml, encoding="utf-8")
        return run_test_map.main([copy.name, "--timeout", str(args.timeout)])
    finally:
        shutil.rmtree(copy, ignore_errors=True)


if __name__ == "__main__":
    sys.exit(main())
