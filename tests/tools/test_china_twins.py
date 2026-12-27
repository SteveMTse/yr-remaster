"""Checks the China side's twins of the Soviet side's types (docs/design/china-side.md): every type the
Soviet side builds has a China twin that inherits it, shows its art and asks for China's buildings where it
asks for Soviet ones, and every list of the AI that names a Soviet type names its twin too."""

from __future__ import annotations

import pathlib
import re
import sys

import pytest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / "tools" / "import"))

from content_spec import YamlNode, parse_miniyaml

REPO_ROOT = pathlib.Path(__file__).resolve().parents[2]
MANIFEST = REPO_ROOT / "mods" / "yr" / "mod.yaml"
CHINA_FILES = ("china-structures.yaml", "china-infantry.yaml", "china-vehicles.yaml", "china-naval.yaml")

# What the Soviet side's own types ask for; a type that asks for one of these, and for no other side's or
# single country's, is one the whole Soviet side builds.
SOVIET_SIDE = {"structures.soviets", "player.soviets"}
OTHER_SIDES = re.compile(r"^(structures|player)\.[a-z]+$")


def _parse(path: pathlib.Path) -> list[YamlNode]:
    return parse_miniyaml(path.read_text(encoding="utf-8"), str(path))


def _rule_files() -> list[pathlib.Path]:
    """The hand-written rule files of the manifest, in its order; the imported ones hold values only."""
    (rules,) = [node for node in _parse(MANIFEST) if node.key == "Rules"]
    mods = {"ra2": REPO_ROOT / "mods" / "ra2", "yr": REPO_ROOT / "mods" / "yr"}
    files = []
    for entry in rules.children:
        mod, _, relative = entry.key.partition("|")
        if "imported" not in pathlib.PurePosixPath(relative).parts:
            files.append(mods[mod] / relative)
    return files


def _folded(earlier: YamlNode | None, later: YamlNode) -> YamlNode:
    """A later node folded over an earlier one of the same key, as MiniYaml merges them: the later value wins
    where it has one, and the children merge key by key, a `-` key taking its child away."""
    value = later.value if later.value is not None else (earlier.value if earlier else None)
    children = {child.key: child for child in (earlier.children if earlier else [])}
    for child in later.children:
        if child.key.startswith("-"):
            children.pop(child.key[1:], None)
        else:
            children[child.key] = _folded(children.get(child.key), child)
    return YamlNode(later.key, value, later.line, list(children.values()))


def _merge(target: dict[str, YamlNode], node: YamlNode) -> None:
    """Fold a later definition of an actor's traits over the earlier ones. A removed trait stays as its `-`
    key, which stops the search for it in what the actor inherits."""
    for trait in node.children:
        if trait.key.startswith("-"):
            target.pop(trait.key[1:], None)
            target[trait.key] = trait
            continue
        target.pop("-" + trait.key, None)
        target[trait.key] = _folded(target.get(trait.key), trait)


def _actors() -> dict[str, dict[str, YamlNode]]:
    """Each actor's own traits after every file of the manifest, without what it inherits."""
    actors: dict[str, dict[str, YamlNode]] = {}
    for path in _rule_files():
        for node in _parse(path):
            _merge(actors.setdefault(node.key, {}), node)
    return actors


ACTORS = _actors()


def _field(actor: str, trait: str, field: str) -> str | None:
    """A field of an actor's trait, following Inherits up to the first actor that sets it."""
    name: str | None = actor
    while name is not None:
        traits = ACTORS.get(name, {})
        if "-" + trait in traits:
            return None
        node = traits.get(trait)
        if node is not None:
            for child in node.children:
                if child.key == field:
                    return child.value
        inherits = traits.get("Inherits")
        name = inherits.value if inherits is not None else None
    return None


def _prerequisites(actor: str) -> list[str]:
    value = _field(actor, "Buildable", "Prerequisites") or ""
    return [part.strip() for part in value.split(",") if part.strip()]


def _china_twins() -> dict[str, str]:
    """Each China twin's Soviet type, by the twin's name, from the China files. The side's template is no
    twin."""
    twins = {}
    for name in CHINA_FILES:
        for node in _parse(REPO_ROOT / "mods" / "yr" / "rules" / name):
            if node.key.startswith("^"):
                continue
            (inherits,) = [child for child in node.children if child.key == "Inherits"]
            assert inherits.value, node.key
            twins[node.key] = inherits.value
    return twins


TWINS = _china_twins()
SOVIET_OF = TWINS
TWIN_OF = {soviet: twin for twin, soviet in TWINS.items()}


def _soviet_side_types() -> set[str]:
    """The buildable types that the whole Soviet side, and no single country of it, builds."""
    found = set()
    for actor in ACTORS:
        if actor.startswith("^") or actor in TWINS:
            continue
        wanted = {part.lstrip("~!") for part in _prerequisites(actor)}
        sides = {part for part in wanted if OTHER_SIDES.match(part)}
        asks_soviet_building = bool(wanted & set(TWIN_OF)) and not sides - SOVIET_SIDE
        if (sides and sides <= SOVIET_SIDE) or (asks_soviet_building and not sides):
            found.add(actor)
    return found


def test_the_twins_are_read() -> None:
    """The checks below are not vacuous: the yard, the tank and the conscript have twins."""
    assert {"nacnst", "htnk", "e2"} <= set(TWIN_OF)


def test_every_type_the_soviet_side_builds_has_a_china_twin() -> None:
    """China builds all that the Soviet side builds, each kind by its own twin."""
    assert sorted(_soviet_side_types() - set(TWIN_OF)) == []


@pytest.mark.parametrize("twin", sorted(TWINS))
def test_a_twin_asks_for_chinas_buildings_where_its_soviet_type_asks_for_soviet_ones(twin: str) -> None:
    """Its prerequisites are its Soviet type's, each Soviet building and side marker replaced by China's."""
    china = {"structures.soviets": "structures.china", "player.soviets": "player.china", **TWIN_OF}

    def to_china(part: str) -> str:
        prefix = part[: len(part) - len(part.lstrip("~!"))]
        return prefix + china.get(part.lstrip("~!"), part.lstrip("~!"))

    soviet = SOVIET_OF[twin]
    if twin == "cncnst":
        assert _prerequisites(twin) == _prerequisites(soviet)
        return
    assert sorted(_prerequisites(twin)) == sorted(to_china(part) for part in _prerequisites(soviet))


@pytest.mark.parametrize("twin", sorted(TWINS))
def test_a_twin_shows_its_soviet_types_art(twin: str) -> None:
    """Whatever its name, a twin's sprites and voxels are its Soviet type's."""
    soviet = SOVIET_OF[twin]
    assert _field(twin, "RenderSprites", "Image") == (_field(soviet, "RenderSprites", "Image") or soviet)
    if "RenderVoxels" in ACTORS[twin]:
        assert _field(twin, "RenderVoxels", "Image") == (_field(soviet, "RenderVoxels", "Image") or soviet)


# The traits through which an actor creates another or acts on what it produces, and the field that names the
# others.
NAMING_TRAITS = {"FreeActor": "Actor", "Transforms": "IntoActor", "GrantConditionOnProduction": "Actors"}


def _trait_keys(actor: str) -> set[str]:
    """The keys of every trait an actor has, its own and those it inherits, less those it or a nearer parent
    takes away."""
    keys: set[str] = set()
    removed: set[str] = set()
    name: str | None = actor
    while name is not None:
        traits = ACTORS.get(name, {})
        keys.update(key for key in traits if not key.startswith("-") and key not in removed)
        removed.update(key[1:] for key in traits if key.startswith("-"))
        inherits = traits.get("Inherits")
        name = inherits.value if inherits is not None else None
    return keys


@pytest.mark.parametrize("twin", sorted(TWINS))
def test_a_twin_creates_and_names_chinas_types_never_soviet_ones(twin: str) -> None:
    """A twin's free harvester, its other form and what opens its roof are China's, not the Soviet types. A
    list may name a Soviet type beside its twin: the factory roof opens for either side's airship."""
    named = []
    for key in sorted(_trait_keys(twin)):
        field = NAMING_TRAITS.get(key.split("@")[0])
        value = _field(twin, key, field) if field else None
        parts = {part.strip() for part in (value or "").split(",")}
        named += sorted(part for part in parts if part in TWIN_OF and TWIN_OF[part] not in parts)
    assert named == []


SOVIET_COUNTRIES = {"cuba", "libya", "iraq", "russia"}
FACTION_FIELDS = {"Factions", "ValidFactions", "RandomFactionMembers"}

# Fields whose names are no list of actors to act on: what an actor needs, inherits or looks like.
NOT_ACTOR_LISTS = {"Prerequisites", "Inherits", "Image"}

# The one list of the Soviet countries that rightly leaves China out: the lobby's random Soviet country.
SOVIET_ONLY = {("^BaseWorld", "Faction@soviets")}


def _switched_off(actor: str, trait: str) -> bool:
    """Whether the trait is switched off for good, as yr switches off upstream's fixed crews (D-155)."""
    return _field(actor, trait, "RequiresCondition") == "false"


def _has_china_sibling(actor: str, trait: str) -> bool:
    """Whether the actor has another trait of the same kind for China alone: China's own starting units,
    crate, prerequisite or paradrop beside the Soviet side's."""
    kind = trait.split("@", maxsplit=1)[0]
    for key in _trait_keys(actor):
        if key != trait and key.split("@")[0] == kind:
            countries = {
                part.strip()
                for field in FACTION_FIELDS
                for part in (_field(actor, key, field) or "").split(",")
            }
            if "china" in countries:
                return True
    return False


def _lists(node: YamlNode, path: str) -> list[tuple[str, str, list[str]]]:
    """Every list of names under a trait: each field's comma list and each node's keys, by where it is."""
    found = []
    if node.value and node.key not in NOT_ACTOR_LISTS:
        found.append((path, node.key, [part.strip() for part in node.value.split(",")]))
    if node.children:
        found.append((path + "/*", node.key, [child.key for child in node.children]))
    for child in node.children:
        found += _lists(child, path + "/" + child.key)
    return found


def _rule_lists() -> list[tuple[str, str, str, list[str]]]:
    """Every list of names in every actor's own traits outside the China files, after every file, with the
    actor and the trait it is in. Switched-off traits are left out."""
    found = []
    for actor, traits in sorted(ACTORS.items()):
        if actor in TWINS:
            continue
        for key, trait in sorted(traits.items()):
            if key.startswith(("-", "Inherits")) or _switched_off(actor, key):
                continue
            found += [(actor, key, path, names) for path, _, names in _lists(trait, key)]
    return found


RULE_LISTS = _rule_lists()

# Traits that react to a type any player may make, whatever side the actor is.
REACTION_TRAITS = {"GrantConditionOnProduction"}


def test_the_scans_reach_the_lists_that_twins_must_join() -> None:
    """The scans below see the repair lists and the IFV's passengers, so they are not vacuous."""
    paths = {path for _, _, path, _ in RULE_LISTS}
    assert "Repairable/RepairActors" in paths
    assert "Cargo/PassengerConditions/*" in paths


def test_a_list_that_names_a_soviet_type_names_its_twin() -> None:
    """Whatever repairs, carries, arms or spawns a Soviet type does the same for its China twin, unless the
    list belongs to a Soviet-side trait beside which China has its own (its starting units). A field that
    names one type alone is that type's own business (a Soviet refinery's free harvester; a twin's, the test
    above), except a reaction to what any player's factory makes: another side's roof opens for China's
    airship."""
    missing = []
    for actor, trait, path, names in RULE_LISTS:
        reaction = trait.split("@")[0] in REACTION_TRAITS
        if (len(set(names)) < 2 and not reaction) or _has_china_sibling(actor, trait):
            continue
        if absent := {TWIN_OF[name] for name in names if name in TWIN_OF} - set(names):
            missing.append(f"{actor} {path}: {', '.join(sorted(absent))}")
    assert missing == []


def test_a_list_of_the_soviet_countries_names_china_or_has_a_china_sibling() -> None:
    """China plays where the Soviet countries play: a list of all four names China too, or China has its own
    trait of the kind beside it."""
    missing = [
        f"{actor} {path}"
        for actor, trait, path, names in RULE_LISTS
        if path.rsplit("/", 1)[-1] in FACTION_FIELDS
        and set(names) >= SOVIET_COUNTRIES
        and "china" not in names
        and (actor, trait) not in SOVIET_ONLY
        and not _has_china_sibling(actor, trait)
    ]
    assert missing == []


def test_the_china_yard_grants_chinas_buildings_and_not_the_soviet_sides() -> None:
    """The yard grants structures.china in place of structures.soviets, and the two MCVs and yards pair up."""
    yard = ACTORS["cncnst"]
    assert "ProvidesPrerequisite@soviets" not in yard
    assert _field("cncnst", "ProvidesPrerequisite@china", "Prerequisite") == "structures.china"
    assert _field("cncnst", "Transforms", "IntoActor") == "cnsmcv"
    assert _field("cnsmcv", "Transforms", "IntoActor") == "cncnst"


AI_LISTS = (
    ("BaseBuilderBotModule@test", "ConstructionYardTypes"),
    ("BaseBuilderBotModule@test", "RefineryTypes"),
    ("BaseBuilderBotModule@test", "PowerTypes"),
    ("BaseBuilderBotModule@test", "BarracksTypes"),
    ("BaseBuilderBotModule@test", "VehiclesFactoryTypes"),
    ("BaseBuilderBotModule@test", "ProductionTypes"),
    ("BaseBuilderBotModule@test", "NavalProductionTypes"),
    ("BaseBuilderBotModule@test", "DefenseTypes"),
    ("SquadManagerBotModule@test", "ConstructionYardTypes"),
    ("SquadManagerBotModule@test", "NavalProductionTypes"),
    ("SquadManagerBotModule@test", "AirUnitsTypes"),
    ("SquadManagerBotModule@test", "NavalUnitsTypes"),
    ("SquadManagerBotModule@test", "ExcludeFromSquadsTypes"),
    ("SquadManagerBotModule@test", "ProtectionTypes"),
    ("CaptureManagerBotModule@test", "CapturingActorTypes"),
    ("McvManagerBotModule@test", "McvTypes"),
    ("McvManagerBotModule@test", "ConstructionYardTypes"),
    ("McvManagerBotModule@test", "McvFactoryTypes"),
)


@pytest.mark.parametrize(("module", "field"), AI_LISTS)
def test_an_ai_list_that_names_a_soviet_type_names_its_twin(module: str, field: str) -> None:
    """An AI playing China builds, defends and sends its twins as it does the Soviet types."""
    value = _field("Player", module, field) or ""
    names = {part.strip() for part in value.split(",")}
    assert sorted(TWIN_OF[name] for name in names if name in TWIN_OF and TWIN_OF[name] not in names) == []


@pytest.mark.parametrize(
    ("module", "field"),
    [
        ("UnitBuilderBotModule@test", "UnitsToBuild"),
        ("UnitBuilderBotModule@test", "UnitLimits"),
        ("BaseBuilderBotModule@test", "BuildingLimits"),
        ("BaseBuilderBotModule@test", "BuildingFractions"),
    ],
)
def test_an_ai_share_of_a_soviet_type_is_its_twins_too(module: str, field: str) -> None:
    """A twin comes as often as its Soviet type, and within the same limit. The shares are a dictionary
    that each file's list adds to, so they are read from upstream's and ours in turn."""
    merged: dict[str, str | None] = {}
    for path in (
        REPO_ROOT / "mods" / "ra2" / "rules" / "ai.yaml",
        REPO_ROOT / "mods" / "yr" / "rules" / "ai.yaml",
    ):
        for node in _parse(path):
            for trait in node.children:
                for child in trait.children if trait.key == module else []:
                    if child.key == field:
                        merged.update((entry.key, entry.value) for entry in child.children)
    wrong = {
        soviet: (share, merged.get(TWIN_OF[soviet]))
        for soviet, share in merged.items()
        if soviet in TWIN_OF and merged.get(TWIN_OF[soviet]) != share
    }
    assert wrong == {}


TEST_MAPS = REPO_ROOT / "mods" / "yr" / "maps" / "test"


def _lua_table(script: str, name: str) -> str:
    """The text between the braces of a top-level table of a test map's script."""
    match = re.search(rf"^{name} = \{{(.*?)^\}}", script, re.MULTILINE | re.DOTALL)
    assert match is not None, f"no table {name}"
    return match.group(1)


def test_the_base_maps_twins_are_the_rules_own() -> None:
    """china-base checks each pair it lists, so its list must be every pair of the rules."""
    table = _lua_table((TEST_MAPS / "china-base" / "china-base.lua").read_text(encoding="utf-8"), "Twins")
    pairs = dict(re.findall(r'(\w+) = "(\w+)"', table))
    assert pairs == TWIN_OF


def test_the_bot_maps_soviet_types_are_the_rules_own() -> None:
    """china-bot fails a China army that holds one of the types it lists, so it must list every Soviet type
    with a twin."""
    table = _lua_table((TEST_MAPS / "china-bot" / "china-bot.lua").read_text(encoding="utf-8"), "SovietTypes")
    assert sorted(re.findall(r'"(\w+)"', table)) == sorted(TWIN_OF)


def test_only_the_soviet_and_china_barracks_are_of_the_soviet_kind() -> None:
    """The Soviet kind of dog asks for this grant; a Yuri barracks, which inherits the Soviet one, would
    otherwise train it with no captured barracks (docs/design/yuri-infantry.md)."""
    granting = {actor for actor in ACTORS if "ProvidesPrerequisite@soviet-kind" in _trait_keys(actor)}
    assert granting == {"nahand", "cnhand"}


def test_every_china_type_shares_the_sides_bonus() -> None:
    """Every twin inherits the side's template, so the side's bonus reaches each China type
    (docs/design/china-side.md)."""
    lacking = sorted(
        twin
        for twin in TWINS
        if (inherits := ACTORS[twin].get("Inherits@china")) is None or inherits.value != "^ChinaSide"
    )
    assert lacking == []
    assert _field("^ChinaSide", "DamageMultiplier@china", "Modifier") is not None


def _ancestors(actor: str) -> list[str]:
    """The actor and every template it inherits, through each of its `Inherits` keys, nearest first."""
    found: list[str] = []
    waiting = [actor]
    while waiting:
        name = waiting.pop(0)
        if name in found:
            continue
        found.append(name)
        waiting.extend(
            node.value
            for key, node in ACTORS.get(name, {}).items()
            if key.startswith("Inherits") and node.value
        )
    return found


def test_the_fortress_tanks_mending_is_the_elite_one_and_only_once() -> None:
    """The Fortress tank mends as an elite unit does, so every field but the pace, which the importer writes,
    is the elite mending's; and it drops that mending, so that promotion adds no second one."""
    assert "^GainsExperience" in _ancestors("cnapoc")
    assert "-ChangesHealth@ELITE" in ACTORS["cnapoc"]
    elite = {child.key: child.value for child in ACTORS["^GainsExperience"]["ChangesHealth@ELITE"].children}
    fortress = {child.key: child.value for child in ACTORS["cnapoc"]["ChangesHealth@fortress"].children}
    own = {"Delay", "RequiresCondition"}
    assert {key: value for key, value in fortress.items() if key not in own} == {
        key: value for key, value in elite.items() if key not in own
    }
