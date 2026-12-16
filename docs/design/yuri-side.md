# M4c — the Yuri side

M4c gives the game its third side, Yuri's: its country; its construction yard, barracks,
factory, naval yard, tech centre and wall; its engineer, light tank, MCV and hover
transport; and Yuri and Yuri Prime, whose control M4a built. What M4a and M4b built only for
test maps becomes buildable: the Mastermind, the psychic tower, the dominator, the grinder,
and the slave miner and its deployed form. The side gets its sidebar, its flag and its
cameos, and the importer learns which buildings give build area. This note fixes the
approach, the interfaces and the tests before any of it is built.

Sources: upstream's rules and chrome for the other two sides, read in the mod's files; the
engine's traits, read in its source; Wenbo's files, through the importers, for every number,
name and image. Which building each type asks for, and which side may build it, are checked
against his rules before commit (D-080). No number, name or prerequisite from his files is
typed here.

## What upstream does

Upstream gives each side the same few pieces, and M3 added one:

- **Countries.** The world has a `Faction` entry for each country, with its internal name,
  its side, and the strings of its name and description. Three more entries pick at random:
  `Random` picks a side, and `random-allies` and `random-soviets` pick one of a side's
  countries.
- **The side's prerequisites.** Each yard grants its side's building prerequisite,
  `structures.allies` or `structures.soviets`, and every building of the side asks for it
  with a tilde, which hides the type from a sidebar that lacks it. M3 added a player
  prerequisite, `player.allies` or `player.soviets`, which our `Player` grants by country,
  so that a side-only type stays out of reach of a player who captures another side's
  building: a building's prerequisites keep the faction that built it.
- **Generic prerequisites.** Nearly every building grants its own name; upstream's psychic
  sensor is one that doesn't. A building whose kind other types ask for also grants the
  kind's name: `barracks`, `refinery`, `power`, `radar` or `repairpad`.
- **The MCV and the yard** turn into each other by a pair of `Transforms`, each offset so
  that the new actor stands where the old one stood.
- **Naval yards** stand on water, give no build area (`-GivesBuildableArea`) and may be
  placed farther from one (`RequiresBuildableArea`'s `Adjacent`). Walls inherit `^Wall`,
  which places them in lines.
- **Infantry from buildings.** The building template's `SpawnActorsOnSell@allies` and
  `@soviets` give infantry when a building is sold, each list for its side's countries, and
  the yards' lists add an engineer. Each list checks the faction once, when the building is
  made, so a sold building gives the infantry of the side that built it, to the player who
  sells it. `SpawnSurvivors` gives a destroyed building's own list of survivors.
- **Chrome.** `chrome.yaml` keeps 137 collections for each side, named with the side's
  suffix (`sidebar-soviets`, `radar-soviets` and the rest) and cut from one image. A
  country's `FactionSuffix` metric names the suffix, which `AddFactionSuffixLogic` adds to
  the sidebar's widgets. The `flags` collection has a flag for each faction, named by its
  internal name.
- **The AI** builds and uses only the types that its bot modules' lists name.

## Behaviour

### The country and its prerequisites

The side, `Yuri`, has one country, `yuri`. Its `Faction` entry takes its name from Wenbo's
CSF, by the ID that his rules give the country. The country can be chosen in the lobby from
M4c on, so that the side can be tried as it grows, but it joins `Random`'s members only once
the side can play a whole game, in the last part of M4 (D-081). With one country, the side
gets no entry of its own that picks at random.

`Player` grants `player.yuri` to the country, beside the other two. The Yuri yard grants
`structures.yuri`, and every Yuri building asks for `~structures.yuri`. Each Yuri building
that another type asks for grants its own name, and the psychic sensor, which the side's
types ask for too, now grants its own as well; the barracks also grants `barracks`, and the
slave miner `refinery` in both its forms, which M4b left it without. The side has no power
plant or radar in M4c, so none of its buildings grants `power` or `radar` yet.

Which buildings each type asks for, and which side may build it, follow Wenbo's rules: each
`Buildable` is written by hand after upstream's pattern and checked against his rules before
it is committed (D-080). Side-only infantry ask for `~barracks, ~player.yuri`, as M3's do.
The infantry `yuri`, which upstream's Soviet side trains, moves to the Yuri side.

The lobby's starting units give the country the side's MCV in every class, with the side's
tank and engineer where a class gives the other sides theirs; the side's infantry join the
classes with the part of M4 that finishes them. A crate that gives an MCV to a player
without a base gives a Yuri player the side's.

### The buildings

The yard, barracks, factory, naval yard, tech centre and wall are new. The psychic tower,
the dominator, the grinder and the deployed slave miner gain their `Buildable` and their
cameos. Each new one is its Soviet counterpart's kind: it inherits it and overrides only
what is the side's own (D-083). Each takes its numbers, name and art through the importers,
as M3's buildings do.

- The Yuri MCV deploys into the Yuri yard, and the yard packs back up into it, by upstream's
  `Transforms` pair. The pair's offsets are upstream's, checked against the footprints that
  the importer gives the two.
- The naval yard is placed as upstream's are: on water, giving no build area, as far from
  one as his rules allow. While it builds it plays an animation of its own, where the Soviet
  yard shows lights of a kind it lacks. Ships may be ordered to it for repair, as to the
  other two.
- Whether a building gives build area comes from his rules' `BaseNormal`: a new
  `[[removal]]` row of the importer takes `GivesBuildableArea` away from each building whose
  rules turn it off. The row reads every side's buildings, so an Allied or Soviet building
  whose rules turn it off loses the build area that upstream gives it.
- The wall is placed in lines, by `^Wall`.
- A spy who enters the Yuri tech centre gives its player the Yuri side's stolen technology,
  a grant of its own beside upstream's two, rather than the Soviet side's. No type asks for
  it until M5 compares every side's prerequisites with Wenbo's rules.
- The barracks' soldiers leave by the Soviet barracks' exits that lie before its first row
  or column, which no foundation covers, whatever size the importer gives it: the engine
  would let a soldier out onto a cell under the building itself. Exits of its own wait for
  an import of his rules' exit points.

### The units

The engineer, the light tank, the MCV and the hover transport are new. Yuri Prime, the
Mastermind and the slave miner gain their `Buildable` and their cameos. Each new one
inherits its Soviet or Allied counterpart (D-083) and takes its numbers, name and art
through the importers.

- The engineer is the Soviet engineer's kind: it inherits `engineer`, as `sengineer` does.
- The light tank is the Rhino's kind with a gun of its own, which inherits the Rhino's
  cannon, and its veteran's the Rhino veteran's, until the importer gives the two the
  original's numbers.
- The slave miner and its deployed form each grant `refinery`, so that either stands for a
  refinery where a type asks for one.
- The hover transport is upstream's amphibious transport's kind: it carries what that
  transport carries, over land and water, and puts it out on land. On the robot tank's
  locomotor it also crushes infantry in its way. Its locomotor, and the queue that builds
  it, follow Wenbo's rules, checked as its prerequisites are.
- Yuri and Yuri Prime keep what M4a built for them; only what builds them changes. Yuri
  Prime becomes the Yuri side's, so the Soviet side's stolen technology, which upstream gave
  him, gives a Soviet player nothing until M5 compares every side's prerequisites with
  Wenbo's rules.
- Yuri Prime keeps upstream's art and cameo: the original's image for him has another
  layout, with animations for water that the infantry import doesn't read yet.

### Sold and destroyed buildings

In M4c a Yuri building gives up no infantry, sold or destroyed. The side's crews, and with
them the dominator's survivors that M4a left, come with the part of M4 that finishes the
side's infantry; that part writes each crew list once and checks it in its map. A captured
Allied or Soviet building that a Yuri player sells gives the infantry of the side that built
it, as upstream's do.

### The sidebar, the flag and the cameos

Wenbo's files give the Yuri side a radar insignia and a flag of its own, and no sidebar art
of its own: the rest of its sidebar is the Soviet side's. So:

- `mods/yr/chrome.yaml` gives each of the 137 Soviet collections a `-yuri` twin, which
  inherits it unless the side has art of its own. The suffix is the country's internal name,
  `yuri`, which the engine uses when the metrics name no other, so the side needs no
  `FactionSuffix` entry. A unit test checks that the twins and the Soviet collections match
  one for one.
- `radar-yuri` has an image of its own: the art importer turns the side's radar insignia
  into an image of the radar's size, in a git-ignored folder.
- The `flags` collection takes an image that the art importer writes to the same folder: a
  copy of upstream's `buttons.png` with the Yuri flag added below it, which a new `yuri`
  region names. The flag keeps the original's layout (D-082).
- Each new type's cameo is its icon from Wenbo's art, named by its sequence, as M3's are,
  and so is Yuri's.

A missing collection or image stops the game when a widget draws it. The unit test finds a
missing twin; the side's test map, whose player is Yuri, finds a missing image. The flags
image stands in for upstream's for every country, so a checkout that lacks it stops in the
lobby: `make` requires it, as it requires the importers' other outputs, and on a machine
without Wenbo's files a placeholder of the same size and layout takes its place
(`docs/design/importers.md`). After pulling M4c, `make import` writes the two images.

### Sounds

The engine plays the announcer, and the engineers' voices, under a prefix for the player's
country, and upstream's sounds name only its nine countries: for any other it looks for a
file that doesn't exist, and the player hears nothing. So a Yuri player hears the Soviet
announcer, and an engineer of a Yuri player speaks as it does for any other player, the Yuri
engineer as the engineer, until M5 maps the original's sounds. A unit test checks that each
set played by country names every country.

### The AI

The bot modules' lists gain the Yuri yard, barracks, factory and naval yard, the MCV, and
the side's units, as M3's types joined them, so that an AI can play the side once the side
can play a whole game. Until then an AI plays the side only if the lobby gives it the
country. The AI builds the side's buildings as often as their Soviet kinds, and the grinder
as the service depot. The AI's count of slave miners and these units' sounds wait for M5
(D-072). Like the other sides' powers but the paratroopers and the nuke, the dominator's
isn't one the AI fires, so the AI doesn't build it: a superweapon it never fires would only
cost it money and power. The dominator joins the AI's lists with its decision to fire it, in
M5, which tunes the bot for each side.

## Edge cases

- **A captured Yuri building** grants its own name and its kind's name to its new owner, and
  the side-only types stay out of the captor's reach, since the player prerequisite follows
  the player's country, and so do the side's buildings, since only the side's yard grants
  `structures.yuri`; a captured war factory and tech centre build what asks for nothing more
  than them and the captured barracks (`captured-yuri-barracks`, `captured-yuri-factory`,
  `captured-soviet-barracks` and `captured-allied-barracks`).
- **The yard destroyed as it unfolds** from the MCV, or **as it packs up** into one: it
  leaves no MCV, and the first no yard either (`killed-deploying`, `killed-packing`).
- **The hover transport destroyed over water** with infantry aboard: they die with it, as in
  upstream's amphibious transports (`hover-sunk`).
- **The hover transport taken by mind control** with infantry aboard: M4a's transport cases
  hold for it, since every transport's passengers change hands through the engine's `Cargo`;
  it has no case of its own.
- **The naval yard placed on land** is refused, and placed on water is built
  (`naval-yard-land`, `naval-yard-water`).
- **The hover transport told to unload on water** keeps its infantry aboard, though land
  lies beside it, and puts them out once it stands on land (`hover-unloads`).
- **A damaged hover transport** ordered to the Yuri naval yard sets off for it, since our
  rules add the yard to those that repair upstream's ships (`hover-repair-order`). No ship
  is repaired at a naval yard yet: the engine moves a unit to be repaired onto the cell at
  its repair building's centre, which upstream's naval yards cover, so a ship stops beside
  the yard, upstream's ships at upstream's yards too. Ships' repair comes with M4f's ships;
  the case checks the order until then. `RepairableNear`, which the engine's RA mod gives
  its ships, repairs a unit within reach of the yard rather than on its centre; M4f weighs
  it against a dock in the yard.
- **A Yuri building sold or destroyed** gives up no infantry in M4c; its cases come with the
  side's crews.
- **The importer's row** for build area has unit tests with made-up rules; the trait it
  takes away is the engine's, so it has no map case.

## Alternatives

- D-080, chosen: each Yuri type's `Buildable` prerequisites are written by hand in our rules
  after upstream's pattern, as M3's types' are, and a private check against Wenbo's rules
  confirms each relation before commit.
- Rejected for now: an importer row that turns each type's `Prerequisite` and `Owner` keys
  into `Buildable` prerequisites for every side, mapping his building IDs to our actor names
  and his generic prerequisite groups to the generic names. It is the faithful end state
  that D-017 deferred, but it would rewrite every Allied and Soviet type's prerequisites
  too, upstream's hand-tuned ones among them, which belongs with M5's rules diff that
  compares every side at once. That diff also finds any hand-written prerequisite that
  drifts from his rules.
- The 137 collections copied instead of inherited: a copy wouldn't follow a change to its
  Soviet twin.
- A suffix logic of our own that falls back to `-soviets` where a `-yuri` collection is
  missing: the sidebar's layout files would have to be copied to name it.
- Each new type written out on the shared templates, as M4b's buildings are: each would copy
  dozens of its counterpart's lines and stop following upstream's changes to them (D-083).
- A side entry that picks at random: with one country it has nothing to pick from.
- The country kept out of the lobby until the side is whole: the side couldn't be tried as
  it grows, and staying out of `Random` already keeps skirmishes whole.
- Crews now, with the types M4c has: the lists would be written twice, and the yard's sale
  checked twice.

## Interfaces

- `Faction@yuri`: internal name `yuri`, side `Yuri`, its name from Wenbo's CSF.
- `ProvidesPrerequisite@yuri` on `Player`, granting `player.yuri`; `structures.yuri` from
  the Yuri yard; `barracks` from the barracks, `refinery` from the slave miner in both
  forms, and each building's own name where another type asks for it.
- The `-yuri` collections in `mods/yr/chrome.yaml`, the country's internal name as their
  suffix; the images of `radar-yuri` and `flags` in `mods/yr/uibits/imported/`.
- The importer's `[[removal]]` row: `BaseNormal` takes away `GivesBuildableArea`.
- `CheckStartingUnits`, a rules lint: each faction a player may pick in the lobby has
  starting units of every class a game may give, since a game that gives a player none
  crashes as it starts. It found that the country, once in the lobby, had none.
- `IsBuildingReady` and `PlaceBuilding`, scripting calls of a player: whether one of its
  queues holds a building done, and placing that building through the checks a player's
  click makes, a wall as a line. The engine's scripting can only create a building outright,
  past the checks of where it may stand that the naval yard's cases test. Each takes the
  queue that the engine's handling of the order takes, one that may still build the type: a
  queue keeps a building whose last prerequisite has gone until its next tick, and the
  engine drops an order to place it.
- The art importer's new step, `tools/import/ui_art.py`: the radar insignia and the flags
  image, made from Wenbo's files through the engine utility's `--extract` and `--png`, with
  a reader and writer of its own for the two simple image formats it needs, since no image
  library is installed. It pads each image it writes to sides that are powers of two, since
  both renderers, the engine's OpenGL and our Metal, refuse a chrome image of any other
  size.

## Test maps

Three maps, each case checked against a break that must fail it:

- `yuri-base`: the country; the MCV both ways, and the yard destroyed halfway either way;
  each building built and placed as a player places it, the naval yard on water and refused
  on land, and the wall in a line; the `barracks` and `refinery` grants; and a building
  whose prerequisite goes while it waits done, which `PlaceBuilding` refuses, as the engine
  would drop the order.
- `yuri-units`: each unit trained, with one break for each type; the slave miner's
  `refinery` grant; the engineer taking a building; and the hover transport crossing water,
  keeping its infantry aboard on water and putting them out on land, taking an order to be
  repaired at the naval yard, and sunk with them aboard.
- `yuri-only`: Yuri and Yuri Prime off the Soviet side, and neither other side building any
  Yuri type, the Soviet player holding every building that the Soviet kinds of the side's
  types ask for in upstream's rules, so that only the side's own prerequisites refuse them,
  but for the grinder, the tech centre and the dominator, which ask for Yuri buildings too;
  the captured barracks both ways, a captured Yuri barracks still refusing the side's other
  types; and a captured Yuri war factory and tech centre, with which every Yuri building,
  the MCV, the hover transport and the engineer are still refused, and the light tank, the
  Mastermind and Yuri Prime, which ask for nothing more than those and the captured
  barracks, built.

The side has no power plant or radar in M4c, so the maps give the Yuri player another
side's. Screenshots show the sidebar with its radar insignia, the flag, and the new
buildings and units.

## Open questions

- The power that the side lacks until its own power plant comes in a later part of M4.
- The Yuri side's own backgrounds for dialogs: upstream's dialogs are the same for every
  side, so M4c leaves them out.
