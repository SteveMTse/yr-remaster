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
OTHER_SIDES = re.compile(r"^(structures|player)\.(allies|yuri|china|[a-z]+)$")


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


def _merge(target: dict[str, YamlNode], node: YamlNode) -> None:
    """Fold a later definition of an actor's traits over the earlier ones, field by field, as MiniYaml does. A
    removed trait stays as its `-` key, which stops the search for it in what the actor inherits."""
    for trait in node.children:
        if trait.key.startswith("-"):
            target.pop(trait.key[1:], None)
            target[trait.key] = trait
            continue
        target.pop("-" + trait.key, None)
        merged = target.setdefault(trait.key, YamlNode(trait.key, trait.value, trait.line, []))
        if trait.value is not None:
            target[trait.key] = merged = YamlNode(trait.key, trait.value, trait.line, list(merged.children))
        fields = {child.key: child for child in merged.children}
        for child in trait.children:
            fields[child.key] = child
        merged.children[:] = list(fields.values())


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
    """Each China twin's Soviet type, by the twin's name, from the China files."""
    twins = {}
    for name in CHINA_FILES:
        for node in _parse(REPO_ROOT / "mods" / "yr" / "rules" / name):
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
    """The keys of every trait an actor has, its own and those it inherits."""
    keys: set[str] = set()
    name: str | None = actor
    while name is not None:
        traits = ACTORS.get(name, {})
        keys.update(key for key in traits if not key.startswith("-"))
        inherits = traits.get("Inherits")
        name = inherits.value if inherits is not None else None
    return keys


@pytest.mark.parametrize("twin", sorted(TWINS))
def test_a_twin_creates_and_names_chinas_types_never_soviet_ones(twin: str) -> None:
    """A twin's free harvester, its other form and what opens its roof are China's, not the Soviet types."""
    named = []
    for key in sorted(_trait_keys(twin)):
        field = NAMING_TRAITS.get(key.split("@")[0])
        value = _field(twin, key, field) if field else None
        named += [part.strip() for part in (value or "").split(",") if part.strip() in TWIN_OF]
    assert named == []


def _repair_lists() -> list[tuple[str, str, list[str]]]:
    """Every actor's own lists of the buildings that repair it, by the actor and the trait, after every file."""
    lists = []
    for actor, traits in sorted(ACTORS.items()):
        for key, trait in sorted(traits.items()):
            for child in trait.children:
                if child.key == "RepairActors" and child.value:
                    lists.append((actor, key, [part.strip() for part in child.value.split(",")]))
    return lists


def test_a_repair_list_that_names_a_soviet_building_names_its_twin() -> None:
    """China's service depot and naval yard repair whatever the Soviet ones repair."""
    lists = _repair_lists()
    assert any("cndept" in names for _, _, names in lists)
    missing = [
        f"{actor} {key}: {TWIN_OF[name]}"
        for actor, key, names in lists
        for name in names
        if name in TWIN_OF and TWIN_OF[name] not in names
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
