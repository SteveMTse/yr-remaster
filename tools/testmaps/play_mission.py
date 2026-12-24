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
import dataclasses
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
DAMAGED = ("first-damaged", "half-health", "quarter-health")
HARMED = (*DAMAGED, *(f"{kind}-in-combat" for kind in DAMAGED))
SCRIPTS = "yr|scripts/test-map.lua, plan.lua, yr|scripts/mission-driver.lua"
WITNESS = "play.witness"  # what keeps the player from losing everything
SHIELD = "play-shield"  # what keeps guards from killing the units that the driver sends into a building
ENTRANTS = ("spy", "e1", "engineer")  # those units: SpyType, ScoutType and CaptorType of mission-driver.lua
DEFAULT_TIMEOUT = 1800.0
PATIENCE = 18_000  # ticks, twelve minutes at the default speed: the least that the driver waits for a stage
MARGIN = 1_800  # ticks that it waits beyond the longest clock of the triggers that it plays
TICKS_PER_SECOND = 15  # of a mission's clocks, as MissionTime counts them
CLOCKS = ("time-elapsed", "mission-time-elapsed")
COUNTDOWNS = ("set-timer", "extend-timer")


@dataclasses.dataclass(frozen=True)
class Goal:
    """What marks a goal of a mission.yaml: the triggers that give it to the player, and those that show it to
    be reached."""

    given_by: tuple[str, ...]
    reached_by: tuple[str, ...]
    required: bool = True


@dataclasses.dataclass(frozen=True)
class Stage:
    """A part of the way to an end, which is over as soon as one of its triggers has sprung. One of a goal
    that the player needn't reach isn't missed if it never comes; where it shows that goal to be reached, it
    counts only if the stage `given` (counted from 1, as Lua does) has given the goal."""

    ends: tuple[str, ...]
    optional: bool = False
    given: int | None = None


def goals_of(mission_yaml: str) -> list[Goal]:
    """The goals of a mission.yaml, in its order."""
    nodes = content_spec.parse_miniyaml(mission_yaml, "mission.yaml")
    for key in ("World", "MissionGoals", "Goals"):
        nodes = [child for node in nodes if node.key == key for child in node.children]
    goals = []
    for goal in nodes:
        fields = {field.key: field.value for field in goal.children}
        required = (fields.get("IsRequired") or "true").strip().lower() != "false"
        goals.append(Goal(_ids(fields.get("GivenBy")), _ids(fields.get("ReachedBy")), required))
    return goals


def _ids(listed: str | None) -> tuple[str, ...]:
    """The ids of a list, each trimmed as the engine's loader trims them."""
    return tuple(part.strip() for part in (listed or "").split(",") if part.strip())


def stages(dump: Thing, end: str, goals: Sequence[Goal], able: Collection[str]) -> list[Stage]:
    """The way to an end. A win comes by way of each of the `goals`: the triggers that give one are a stage,
    and those that show it to be reached the next. A trigger that isn't `able` to spring, or that is the win
    itself, marks no stage, and neither does reaching a goal that the player never gets, which the game
    doesn't count as reached."""
    last = ending(dump, end)
    way: list[Stage] = []
    for goal in goals if end == "wins" else ():
        given = tuple(name for name in goal.given_by if name in able and name not in last)
        reached = tuple(name for name in goal.reached_by if name in able and name not in last)
        optional = not goal.required
        if given:
            way.append(Stage(given, optional))
        if reached and not (goal.given_by and not given):
            way.append(Stage(reached, optional, len(way) if given and optional else None))
    return [*way, Stage(tuple(last))]


def able_to_spring(dump: Thing, causes: Causes | None = None) -> set[str]:
    """The triggers that may ever spring, as far as that hangs on others: one that sleeps needs one to wake
    it, one that waits for a variable or the timer needs one to change it, and one that waits for nothing
    springs only when another forces it."""
    causes = causes_in(dump) if causes is None else causes
    needs: dict[str, list[Sequence[str]]] = {}
    for name, trigger in dump["triggers"].items():
        awaited = [event for event in trigger["events"] if _is_for_others(dump, event)]
        needs[name] = [causes.get(_awaited(event), ()) for event in awaited]
        if trigger["disabled"]:
            needs[name].append(causes.get(("trigger", name), ()))
        if not trigger["events"]:
            needs[name].append(())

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


def leading_to(dump: Thing, targets: Collection[str], causes: Causes | None = None) -> list[str]:
    """The triggers `targets`, and all that lead to them: by enabling or forcing one, by the countdown, or by
    a variable that one waits for. In the mission's own order."""
    triggers = dump["triggers"]
    causes = causes_in(dump) if causes is None else causes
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
            made = action["team"]
            teams = {made: dump["teams"][made]} if made in dump["teams"] else {}
            for script in mission_data.followed_scripts(teams, dump["scripts"]):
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


def plan(dump: Thing, end: str, difficulty: str, goals: Sequence[Goal], name: str) -> str:
    """The Lua table that the driver plays the mission `name` by, of the triggers that play.

    A goal's trigger that no difficulty, each by itself, lets spring is `Unreachable`, which fails a run to
    win: a chain that leads to it is broken. One that only another difficulty lets spring is `Never`, which
    the run names."""
    playing, chains = mission_data.select_triggers(dump, [])
    dump = _at(dump, playing, difficulty)
    causes = causes_in(dump)
    able = able_to_spring(dump, causes)
    others = (_at(dump, playing, level) for level in DIFFICULTIES if level != difficulty)
    anywhere = able.union(*map(able_to_spring, others))
    way = stages(dump, end, goals, able)
    marks = dict.fromkeys(name for goal in goals for name in (*goal.given_by, *goal.reached_by))
    unreachable = [mark for mark in marks if mark not in anywhere] if end == "wins" else []
    never = [mark for mark in marks if mark in anywhere and mark not in able] if end == "wins" else []
    needed = leading_to(dump, [name for stage in way for name in stage.ends], causes)
    player = dump["basic"]["Player"]
    commanded = [house for house, about in dump["houses"].items() if about["player"] and house != player]
    repeating = {
        name for tag, names in chains.items() if dump["tags"][tag]["repeat"] == "always" for name in names
    }
    return (
        f"Plan = {{\n\tMap = {_text(name)}, End = {_text(end)}, Player = {_text(player)},\n"
        f"\tWitness = {_text(WITNESS)}, Shield = {_text(SHIELD)}, Patience = {patience(dump, needed)},\n"
        f"\tCommanded = {_texts(commanded)},\n"
        f"\tGuarded = {_texts(guarded_by(dump, causes) if end == 'wins' else [])},\n"
        f"\tGuardedTypes = {{ {', '.join(guarded_types(dump, causes) if end == 'wins' else [])} }},\n"
        f"\tUnharmed = {_texts(unharmed(dump, chains, causes) if end == 'wins' else [])},\n"
        f"\tFinal = {_texts(final(dump))},\n"
        f"\tNever = {_texts(never)}, Unreachable = {_texts(unreachable)},\n"
        f"\tStages = {{\n{_lines(map(_stage, way))}\t}},\n"
        f"\tTriggers = {{\n{_lines(_triggers(dump, needed, repeating, causes))}\t}}\n}}\n"
    )


def _at(dump: Thing, playing: Thing, difficulty: str) -> Thing:
    """The mission as it is at a difficulty, with only those of the `playing` triggers that play there."""
    return {**dump, "triggers": {key: t for key, t in playing.items() if difficulty in t["difficulties"]}}


def patience(dump: Thing, names: Iterable[str]) -> int:
    """How many ticks the driver waits for a stage while nothing new springs: longer than any of these
    triggers waits by a clock, and than any countdown that one of them sets."""
    waits = [0]
    for name in names:
        trigger = dump["triggers"][name]
        for event in trigger["events"]:
            if event["event"] in CLOCKS:
                waits.append(int(event["seconds"]) * TICKS_PER_SECOND)
            elif event["event"] == "random-delay":
                waits.append(int(event["frames"]) * 3 // 2)
        for action in trigger["actions"]:
            if action["action"] in COUNTDOWNS:
                waits.append(int(action["seconds"]) * TICKS_PER_SECOND)
    return max(PATIENCE, max(waits) + MARGIN)


def _stage(stage: Stage) -> str:
    optional = ", Optional = true" if stage.optional else ""
    given = f", Given = {stage.given}" if stage.given is not None else ""
    return f"{{ Ends = {_texts(stage.ends)}{optional}{given} }}"


def _triggers(
    dump: Thing, names: Collection[str], repeating: Collection[str], causes: Causes
) -> Iterator[str]:
    """What the driver knows of each of these triggers."""
    houses = mission_data.houses_by_country(dump)
    for name in names:
        trigger = dump["triggers"][name]
        events = ", ".join(_event(event, trigger["house"], houses, causes) for event in trigger["events"])
        repeats = " Repeats = true," if name in repeating else ""
        wakers = _texts(causes.get(("trigger", name), []))
        yield f"{{ Id = {_text(name)},{repeats} WokenBy = {wakers}, Events = {{ {events} }} }}"


def guarded_by(dump: Thing, causes: Causes | None = None) -> list[str]:
    """The triggers that have the player lose as what carries their tag is destroyed."""
    return [
        name
        for name in leading_to(dump, ending(dump, "loses"), causes)
        if any(event["event"] in DESTROYED for event in dump["triggers"][name]["events"])
    ]


def guarded_types(dump: Thing, causes: Causes) -> list[str]:
    """What the driver knows of each wait of a trigger that has the player lose as a house's last building of
    a type is gone: it guards those buildings as it guards what carries the tag of one of `guarded_by`."""
    houses = mission_data.houses_by_country(dump)
    return [
        _event(event, dump["triggers"][name]["house"], houses, causes)
        for name in leading_to(dump, ending(dump, "loses"), causes)
        for event in dump["triggers"][name]["events"]
        if event["event"] == "building-gone"
    ]


def final(dump: Thing) -> list[str]:
    """The triggers that end the mission by themselves, either way, in the mission's own order."""
    ends = {*ending(dump, "wins"), *ending(dump, "loses")}
    return [name for name in dump["triggers"] if name in ends]


def unharmed(dump: Thing, chains: Mapping[str, Sequence[str]], causes: Causes | None = None) -> list[str]:
    """The triggers that wait for a house's attack on what carries their tag, where another trigger of that
    tag has the player lose as it is damaged: the attack has to do no harm, as a psychic's takeover does
    (D-228)."""
    triggers = dump["triggers"]
    losing = set(leading_to(dump, ending(dump, "loses"), causes))
    found: set[str] = set()
    for chain in chains.values():
        names = [name for name in chain if name in triggers]
        if any(name in losing and _waits_for(triggers[name], HARMED) for name in names):
            found.update(name for name in names if _waits_for(triggers[name], ("attacked-by",)))
    return [name for name in triggers if name in found]


def _waits_for(trigger: Thing, kinds: Collection[str]) -> bool:
    return any(event["event"] in kinds for event in trigger["events"])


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
        "Count": event.get("count") if event["event"] == "type-exists" else None,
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
    """What a run changes of the mission: it has the driver and its difficulty, a thing that counts among the
    player's units and buildings, but that nobody sees and nothing can harm, and a shield that the driver can
    give the units that it sends into a building."""
    return (
        f"World:\n\tLuaScript:\n\t\tScripts: {SCRIPTS}\n"
        f"\tScriptLobbyDropdown@DIFFICULTY:\n\t\tDefault: {difficulty}\n\n"
        f"{WITNESS}:\n\tAlwaysVisible:\n\tImmobile:\n\t\tOccupiesSpace: false\n"
        "\tMissionActor:\n\t\tForce: Infantry, Buildings\n"
        + "".join(
            f"\n{entrant}:\n\tExternalCondition@PLAYSHIELD:\n\t\tCondition: {SHIELD}\n"
            f"\tDamageMultiplier@PLAYSHIELD:\n\t\tModifier: 0\n\t\tRequiresCondition: {SHIELD}\n"
            for entrant in ENTRANTS
        )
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
        missions = build_missions.load_list(build_missions.LIST.read_text(encoding="utf-8"))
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
    try:
        goals = goals_of((folder / "mission.yaml").read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, content_spec.ContentSpecError) as error:
        print(f"play_mission: the mission's goals: {error}", file=sys.stderr)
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
