#!/usr/bin/env python3
"""Play a mission of the campaign from its start to its win or its loss, without a person, and report it.

It reads out of the mission's triggers which of them lead to the end that is asked for, and writes them
down as a plan. A win comes by way of each goal of the mission, as the player gets it and as they reach it.
``mods/yr/scripts/mission-driver.lua`` then plays a copy of the built mission: it brings about what the
next of these triggers need. So a run shows that the mission's chain of triggers leads to its goals and to
its end, that nothing crashes on the way and that no script fails. It doesn't show that the mission is as
hard as it should be.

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
import itertools
import pathlib
import re
import shutil
import sys
from collections.abc import Collection, Iterable, Iterator, Mapping, Sequence
from typing import Any, TypeAlias

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "tools" / "import"))
sys.path.insert(0, str(HERE))

import build_missions  # noqa: E402
import content_spec  # noqa: E402
import mission_data  # noqa: E402
import run_test_map  # noqa: E402
import triggers_dump  # noqa: E402

Thing: TypeAlias = Mapping[str, Any]
Cause: TypeAlias = tuple[str, Any]  # a kind of thing that can come about, and which one
Causes: TypeAlias = Mapping[Cause, Sequence[str]]  # the triggers that bring each about

ENDS = ("wins", "loses")  # the driver's word for each
DIFFICULTIES = ("easy", "medium", "hard")
COPY = "-play"
MAKES_TEAM = ("create-team", "reinforce", "reinforce-at", "reinforce-by-chronosphere")
DESTROYED = ("destroyed", "destroyed-by-anyone", "destroyed-not-infiltrated")
SCRIPTS = "yr|scripts/test-map.lua, plan.lua, yr|scripts/mission-driver.lua"
WITNESS = "play.witness"  # the driver's name for what keeps the player from losing everything
DEFAULT_TIMEOUT = 1800.0


def goals_of(mission_yaml: str) -> list[list[str]]:
    """The triggers of each goal in a mission.yaml, in its order: those that give it to the player, then those
    that show it to be reached. None for what the start or the win does."""
    nodes = content_spec.parse_miniyaml(mission_yaml, "mission.yaml")
    for key in ("World", "MissionGoals", "Goals"):
        nodes = [child for node in nodes if node.key == key for child in node.children]
    marks = [{field.key: field.value for field in goal.children} for goal in nodes]
    return [
        re.split(r",\s*", triggers)
        for goal in marks
        for key in ("GivenBy", "ReachedBy")
        if (triggers := goal.get(key))
    ]


def stages(dump: Thing, end: str, goals: Sequence[Collection[str]]) -> list[list[str]]:
    """The way to an end: the triggers of which one ends each stage of it. A win comes by way of each of the
    `goals`, which are the triggers that mark it. One that the difficulty hasn't, or never comes to, is no
    stage, and neither is what is the win itself."""
    last = ending(dump, end)
    marks = able_to_spring(dump).difference(last)
    ways = [[name for name in goal if name in marks] for goal in goals]
    return [*(names for names in ways if names and end == "wins"), last]


def able_to_spring(dump: Thing) -> set[str]:
    """The triggers that may ever spring, as far as that hangs on others: one that sleeps needs one to wake
    it, and one that waits for a variable or the timer needs one to change it."""
    causes = causes_in(dump)
    needs: dict[str, list[Sequence[str]]] = {}
    for name, trigger in dump["triggers"].items():
        awaited = [event for event in trigger["events"] if _is_for_others(dump, event)]
        needs[name] = [causes.get(_awaited(event), ()) for event in awaited]
        if trigger["disabled"]:
            needs[name].append(causes.get(("trigger", name), ()))

    able: set[str] = set()
    before = -1
    while before < len(able):
        before = len(able)
        for name, needed in needs.items():
            forced_by = causes.get(("force", name), ())
            if able.intersection(forced_by) or all(able.intersection(others) for others in needed):
                able.add(name)
    return able


def _is_for_others(dump: Thing, event: Thing) -> bool:
    """Whether only another trigger can bring an event about. A variable that is as the event wants it from
    the start needs none, and one of the whole campaign may come from another mission."""
    if event["event"] in ("local-set", "local-clear"):
        variable = dump["variables"].get(str(event["local"]), {"set": False})
        return bool(variable["set"] != (event["event"] == "local-set"))
    return bool(event["event"] == "mission-timer-expired")


def ending(dump: Thing, end: str) -> list[str]:
    """The triggers that bring an end by themselves."""
    triggers = dump["triggers"].items()
    return [name for name, trigger in triggers if any(_ends(dump, a) == end for a in trigger["actions"])]


def leading_to(dump: Thing, targets: Collection[str]) -> list[str]:
    """The triggers `targets`, and all that lead to them: by enabling or forcing one, by the countdown, or by
    a variable that one waits for. In the mission's own order."""
    triggers = dump["triggers"]
    causes = causes_in(dump)
    found = set()
    following = list(targets)
    while following:
        name = following.pop()
        if name in found:
            continue
        found.add(name)
        following += causes.get(("trigger", name), [])
        for event in triggers[name]["events"]:
            following += causes.get(_awaited(event), [])
    return [name for name in triggers if name in found]


def causes_in(dump: Thing) -> Causes:
    """The triggers that bring about each thing that another may wait for, in the mission's own order."""
    causes: dict[Cause, list[str]] = {}
    for name, trigger in dump["triggers"].items():
        for cause in dict.fromkeys(_causes(dump, trigger)):
            causes.setdefault(cause, []).append(name)
    return causes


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
    """What a trigger brings about that another may wait for, by itself or by a team that it makes. One that
    it links to only shares its tag."""
    for action in trigger["actions"]:
        kind = action["action"]
        if kind in ("enable-trigger", "force-trigger"):
            yield "trigger", action["trigger"]
            if kind == "force-trigger":
                yield "force", action["trigger"]
        elif kind in ("set-timer", "start-timer"):
            yield "timer", None
        elif kind in MAKES_TEAM:
            team = {name: team for name, team in dump["teams"].items() if name == action["team"]}
            for script in mission_data.followed_scripts(team, dump["scripts"]):
                for step in dump["scripts"][script]["steps"]:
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


def plan(dump: Thing, end: str, difficulty: str, goals: Sequence[Collection[str]], name: str) -> str:
    """The Lua table that the driver plays the mission `name` by, of the triggers that play."""
    playing, chains = mission_data.select_triggers(dump, [])
    playing = {key: trigger for key, trigger in playing.items() if difficulty in trigger["difficulties"]}
    dump = {**dump, "triggers": playing}
    way = stages(dump, end, goals)
    able = able_to_spring(dump)
    never = [name for name in dict.fromkeys(itertools.chain(*goals)) if name not in able]
    needed = leading_to(dump, [name for stage in way for name in stage])
    player = dump["basic"]["Player"]
    commanded = [house for house, about in dump["houses"].items() if about["player"] and house != player]
    repeating = {
        name for tag, names in chains.items() if dump["tags"][tag]["repeat"] == "always" for name in names
    }
    return (
        f"Plan = {{\n\tMap = {_text(name)}, End = {_text(end)}, Player = {_text(player)},\n"
        f"\tCommanded = {_texts(commanded)},\n"
        f"\tGuarded = {_texts(guarded_by(dump) if end == 'wins' else [])},\n"
        f"\tNever = {_texts(never if end == 'wins' else [])},\n"
        f"\tStages = {{\n{_lines(map(_texts, way))}\t}},\n"
        f"\tTriggers = {{\n{_lines(_triggers(dump, needed, repeating))}\t}}\n}}\n"
    )


def _triggers(dump: Thing, names: Collection[str], repeating: Collection[str]) -> Iterator[str]:
    """What the driver knows of each of these triggers."""
    causes = causes_in(dump)
    houses = mission_data.houses_by_country(dump)
    for name in names:
        trigger = dump["triggers"][name]
        events = ", ".join(_event(event, trigger["house"], houses, causes) for event in trigger["events"])
        repeats = " Repeats = true," if name in repeating else ""
        wakers = _texts(causes.get(("trigger", name), []))
        yield f"{{ Id = {_text(name)},{repeats} WokenBy = {wakers}, Events = {{ {events} }} }}"


def guarded_by(dump: Thing) -> list[str]:
    """The triggers that have the player lose as what carries their tag is destroyed."""
    return [
        name
        for name in leading_to(dump, ending(dump, "loses"))
        if any(event["event"] in DESTROYED for event in dump["triggers"][name]["events"])
    ]


def _event(event: Thing, country: str | None, houses: Mapping[str, str], causes: Causes) -> str:
    """What the driver knows of an event. One that names no house means the trigger's, and one that any house
    can bring about has none."""
    house = houses.get(mission_data.folded(event.get("house", country)))
    kind = event.get("type", event.get("building"))
    fields = {
        "Kind": _text(event["event"]),
        "House": house and _text(house),
        "Type": kind and _text(str(kind).lower()),
        "Local": event.get("local"),
        "By": _texts(causes.get(_awaited(event), [])),
    }
    return "{ " + ", ".join(f"{key} = {value}" for key, value in fields.items() if value is not None) + " }"


def _lines(items: Iterable[str]) -> str:
    return "".join(f"\t\t{item},\n" for item in items)


def _texts(texts: Collection[object]) -> str:
    return "{ " + ", ".join(map(_text, texts)) + " }"


def _text(text: object) -> str:
    escaped = str(text).replace("\\", "\\\\").replace('"', '\\"')
    return f'"{escaped}"'


def rules(difficulty: str) -> str:
    """What a run changes of the mission: it has the driver and its difficulty, and a thing that counts among
    the player's units and buildings, but that nobody sees and nothing can harm."""
    return (
        f"World:\n\tLuaScript:\n\t\tScripts: {SCRIPTS}\n"
        f"\tScriptLobbyDropdown@DIFFICULTY:\n\t\tDefault: {difficulty}\n\n"
        f"{WITNESS}:\n\tAlwaysVisible:\n\tImmobile:\n\t\tOccupiesSpace: false\n"
        "\tMissionActor:\n\t\tForce: Infantry, Buildings\n"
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
        goals = goals_of((folder / "mission.yaml").read_text(encoding="utf-8"))
    except (*build_missions.FAILURES, ValueError) as error:
        print(f"play_mission: {error}; run make missions", file=sys.stderr)
        return run_test_map.EXIT_ERROR
    copy = folder.with_name(args.id + COPY)
    text = plan(dump, args.end, args.difficulty, goals, copy.name)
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
