# Mission triggers: what the original's missions do, as data

M7 to M10 rebuild the original's 38 missions (PLAN.md). What happens in one is written in its map: triggers made
of events and actions, the teams they send, the scripts those follow, variables and waypoints, nearly all of it
numbers. This note covers the step that reads them, `tools/import/triggers_dump.py`; `mission-player.md` covers how a
mission plays them.

The file format is the game's own INI form. Its meaning comes from ModEnc and from the mission editor that EA
published under the GPL (`docs/CREDITS.md`), and was checked against the player's own mission maps, of which only
yes-or-no answers left the Mac. Nothing in this note or the tests comes from a map: every example is made up.

## What it reads and writes

`triggers_dump.py MAP…` reads mission maps that were taken out of the player's archives and writes
`generated/missions/<map>/triggers.json` for each, which git ignores. It writes nothing unless every map reads. It
ends with 0 once all are written, with 1 if a map can't be read or a file not written, and with 2 for a wrong command
line: a map that isn't there, two maps of one name, or an output folder that git doesn't ignore.

Numbers in a map count in the lists of the rules it was made for: `rulesmd.ini` and `artmd.ini` for a map whose name
ends in `md`, `rules.ini` and `art.ini` for any other. A map may add to a list: the names in its own section of the same
name follow the rules' entries, but for those the rules list already.

| Key | Holds |
| --- | --- |
| `map` | the map's name in lower case, without `.map` |
| `size` | `[width, height]`, which say where the engine's map has a cell |
| `basic` | every key of `[Basic]` with its text as written: the player's house, the next mission, the movies |
| `houses` | by name: `country` (the house's own name where its section names none), `player` (whether a person may play it), `allies`, `credits`, `tech-level`, `iq`, `automatic` (what it does without being told, by the keys of the rules' `[IQ]`), `edge`, `color`, `percent-built`, and `base`, the buildings it means to have as `[type, x, y]` in order |
| `variables` | by number: `name`, and `set`, whether it starts set |
| `waypoints` | by number: `[x, y]` |
| `triggers` | by ID: `name`, `house` (a country, or null), `linked` (the ID of the trigger that starts with it, or null), `disabled`, `difficulties` (those of `easy`, `medium` and `hard` it exists in), `events` and `actions` |
| `tags` | by ID: `name`, `trigger`, `repeat`, and what carries it: `cells` as `[x, y]`, `objects`, and `teams` by ID |
| `teams` | by ID: `name`, `house` (a country), `script`, `members` as `[type, count]`, `waypoint`, `transport-waypoint`, `tag`, `max`, `priority`, `group` (its task force's where it has none of its own), `tech-level`, `veterancy`, `mind-control-decision`, and `flags`, the keys the map sets to yes |
| `scripts` | by ID: `name` and `steps` |
| `ai-triggers` | by ID: `name`, `enabled`, `teams` (one or two IDs), `house`, `tech-level` (see below), `condition`, `object`, `comparison`, `amount`, `weights` (at the start, least, most), `skirmish`, `side`, `base-defense`, `difficulties` |
| `missing` | by kind, sorted: the IDs of `teams`, `scripts`, `triggers`, `tags` and `task-forces` which the map refers to and doesn't hold, and the `buildings` which it means by a number or a house plans, and neither its rules nor the game's describe |
| `own-rules` | the names of the map's other sections, in order: rules the map changes for itself, which the assembly reads from the map |

A field that names nothing is null: the map writes `<none>` or `None`, or leaves the key out. One that stands for every
house is `"anyone"`. An object is
`{"name", "type", "house", "cell"}`, and its name is the one the map importer gives its actor: `Structure`, `Unit`,
`Infantry` or `Aircraft` and its key in the map.

Each key of the rules' `[IQ]` but `MaxIQLevels` names something a computer's house may do without being told, and its
number is the least `iq` a house needs for it: building units, guarding the area around a unit, selling what is about
to be lost. An `[IQ]` of a map's own would be a change of rules, so it is named under `own-rules` and not read here.

## Events, actions and steps

`trigger_types.toml` gives each number a name and the kinds of its values. An event becomes
`{"event": <name>, <kind>: <value>}`, an action `{"action": <name>, …}` and a script's step `{"step": <name>, …}`,
with one key for each value that something reads. The kind says how the number is read:

| Kind | Written as |
| --- | --- |
| one of the rules' lists (`building`, `house`, `superweapon`, …) | the name at that position; a house may be -1, `"anyone"`; a value that is a name already stays as it is |
| `team`, `trigger`, `tag` | the ID; one that the map doesn't hold is listed in `missing` too |
| `script` | the ID. The number counts the game's own scripts and then the map's, but as they were when the maps were made: the game's list has gained seven since (D-212) |
| `sound`, `speech`, `text`, `theme`, `type` | the name as written; a `type` may be a number, which stays one |
| `waypoint` | its number; an action writes it in letters, A to Z, then AA |
| `cell` | `[x, y]`; the map writes one number, a thousand times y plus x |
| `wanted-building` | two keys, `building` and `which`: the number is the building's plus 65536 times which of them |
| `rectangle` | the action's four middle fields |
| `enabled` | true or false |
| a table of `[values]` | that table's word |
| any other | the number |

Where a map holds something this tool doesn't know, it stops and says so, as `<map> over <AI file>: [<section>] <key>:
<what is wrong>`, since the map lies over the game's AI file by then. A fault of the rules has their file's name too. It never guesses: a number in no table, a field too many, a count below 0 or a name where a number belongs is
an error. IDs are the exception: one that leads nowhere is listed under `missing`, since the game passes over a team or
a trigger that isn't there. An ID finds its thing whatever the case of its letters, and is written as the thing's own.

## What reads the file

Two take what they need from it, and neither goes back to the map for it:

- `mission_data.py` writes the mission's `triggers.yaml`, the rules that the mission player loads (`mission-player.md`,
  D-190). A name of `trigger_types.toml` is that of the class that plays it, where there is one yet: `LocalSetEvent`
  plays `local-set`.
- Whoever writes a mission's own part, `mods/yr/missions/<id>/`, finds in it which trigger completes which objective. A
  local model may read it for that, as it stays on the player's Macs.

## The form of the lines

- `[Events]`, by trigger: a count, then for each event its number, a code and a value; with code 2, the name of a type
  follows.
- `[Actions]`, by trigger: a count, then eight fields for each action: its number, a code, a value, four numbers and a
  last field, the waypoint in letters or the second value. The code repeats what the table of types says of the first
  value, so it isn't read.
- `[Triggers]`, by ID: house, linked trigger, name, then 0 or 1 each for disabled, easy, medium and hard, and a last
  field that nothing reads.
- `[Tags]`, by ID: how it repeats, name, trigger. `[CellTags]`: the cell and its tag.
- `[TeamTypes]`, `[ScriptTypes]` and `[TaskForces]` list IDs, each the name of a section, which counts once however
  often it is listed. A script's numbered keys hold its steps in order as `number,value`; a task force's hold its
  members as `count,type`.
- `[AITriggerTypes]`, by ID: name, team, house (`<all>` for every one), a technology level, condition, its object, 64
  hexadecimal digits, the three weights, skirmish, a field nothing reads, side, base defense, the second team, easy,
  medium, hard. The digits hold eight numbers of four bytes, the lowest byte first: the first is the amount and the
  second the comparison. `[AITriggerTypesEnable]` says yes or no for each. The game doesn't go by the line's technology
  level (ModEnc, `AITriggerTypes`): it takes the lowest at which a house can build every member of the teams. The dump
  has that one, from each type's `TechLevel` in the map's own rules or else in the game's; a type that nobody can build,
  at -1, asks for nothing. The game has AI triggers of its own beside the map's, with their teams, in `aimd.ini`
  (`ai.ini` before the expansion). They play unless a list switches them off, whether the map names them or not, but
  none does in a map whose `[Basic]` says `IgnoreGlobalAITriggers`; one of the map's own plays only if its list switches
  it on (ModEnc, `AITriggerTypesEnable` and `IgnoreGlobalAITriggers`). The dump holds both, the map's in place of the
  game's where both have a name, and `enabled` says which of them play.
- `[Structures]`, `[Units]`, `[Infantry]`, `[Aircraft]`: an object's house, type and health, then its cell's x and y;
  the tag is field 7, 8, 9 or 8 of its line.
- `[Houses]` lists sections; in one, the numbered keys hold the base's buildings as `type,x,y`.
- `[VariableNames]`: a number, then the name and 0 or 1.

## Rejected

- *One tool that writes the mission's rules at once.* Two readers want different parts of it, and a wrong number is
  far easier to see in the dump than in what plays it.
- *Keeping the numbers and a table beside them.* Every reader would have to look them up, and a number counted in the
  wrong list gives a wrong name without an error; here that happens in one place, with tests.
- *Reading the editor's own data file at run time.* It isn't part of the game's installation, and its names are
  sentences.

## Tests

`tests/tools/test_triggers_dump.py` holds one small made-up mission with every section, and the whole graph it must
give; each kind of value; each way a line can be wrong, with the message; and the command line.
`tests/tools/test_mission_map_to_rules.py` takes another made-up map through both tools, to the rules that the mission
player loads. The private check runs the tool over the player's mission maps and looks only at whether each reads and
which IDs are missing.
