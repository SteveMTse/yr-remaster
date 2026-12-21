# M4f — the Boomer and its cruise missiles

Two rows of `docs/FEATURES.md`: `BSUB`, the Yuri side's submarine, and `CMISL`, the missile it
launches. This note fixes the approach, the interfaces and the tests before any of it is built.

Sources: upstream's attack submarine (`sub`, OpenRA/ra2); M4b's dreadnought and its missile
(`dred`, `dmisl`), with the traits that launch and fly them, `MissileSpawnerParent` and
`BallisticMissile`; the engine's `AttackFrontal` and `Attack` activity, read in its source.

## Behaviour

- **A submarine.** The Boomer (`bsub`) inherits upstream's submarine: it hides underwater from
  anyone without the means to find it, surfaces when hit, and fires torpedoes at ships and
  submarines.
- **Cruise missiles.** It also carries missiles that are actors of their own (`cmisl`), which it
  launches at targets on land as the dreadnought launches its own: each shot of its missile armament
  launches one missile aboard, which rests on the hull, tilts and flies to where the shot was aimed,
  where it fires the shot's weapon; the submarine holds still while a missile leaves; each place
  aboard is rebuilt on its own timer after it empties; a missile aboard is lost with the submarine.
- **The weapon by the target.** The torpedoes hit only what is on or under water, upstream's
  submarine's choice, and the missile weapon refuses anything on water, so the Boomer fires
  torpedoes at sea and missiles on land, from one attack order of either kind. A hover
  transport is a ship in upstream's rules wherever it stands, which left nothing that the
  Boomer could fire at one ashore: our rules make it a target on water while it floats and a
  vehicle while it doesn't (`^HoverTransport`), for every weapon alike.
- **Two attacks.** The torpedoes keep the submarine's frontal attack, which turns the hull to its
  target; the missiles have a frontal attack of their own whose arc is the whole circle, as the
  dreadnought's, so that a launch doesn't wait for the hull to turn. The engine's attack activity
  drives both, as upstream's destroyer drives its gun and its anti-submarine launcher.
- **Rank.** An elite Boomer fires its elite torpedoes and launches its elite missiles: the
  missile armament has an elite twin, as the torpedo armament has.
- **The import.** The weapon rows look the torpedoes up by their names and give them the
  original's numbers; a `[[missile]]` row gives the missile weapons their warheads, damage, reach
  and rate from the launcher weapon and `[General]`, as it does for the dreadnought's; the
  spawner rows give the load and its rebuild time, and the flight rows the missile's flight. Until
  the import, the Boomer has upstream's submarine's numbers and its missiles the dreadnought's.
- **Its look.** The submarine and its missile are voxel models of the original's; the missile's
  art is named in the sequences.

## Edge cases

| Edge | What happens | Why | Case |
|------|--------------|-----|------|
| Ordered to attack a ship | Torpedoes hit it, and no missile is launched | The missile weapon refuses targets on water | `torpedoes-at-sea` |
| Ordered to attack a tank on land | A missile is launched and hits it, and no torpedo is fired | The torpedoes reach only water | `missile-on-land` |
| Ordered to attack a hover transport on the water | Torpedoes hit it, and no missile is launched | `^HoverTransport`'s target types | `torpedoes-at-hover-transport` |
| Ordered to attack a hover transport ashore | A missile is launched and hits it, and no torpedo is fired | The same | `missile-at-hover-transport` |
| Ordered to move while a missile stands on the hull | It moves once the missile has left | `Mobile` pauses on the launching condition | `holds-still` |
| An order left holding once the missiles are gone | Each rebuilt missile launches in turn | A paused armament keeps the attack going | `rebuilds` |
| Killed with a missile in flight | The missile flies on and hits | A launched missile leaves the launcher for good | `killed-mid-flight` |
| Taken by another player with a missile in flight | The missile flies on as its first owner's and hits; the submarine serves its new owner | The same | `taken-mid-flight` |
| Promoted to elite | It launches the elite missile, which deals the elite weapon's damage | The missile armaments' rank conditions | `elite-missile` |
| Frozen by a temporal beam | Neither attack fires, it doesn't move, and its cloak drops | The freeze rules name each attack and the cloak, as the freeze check requires | freeze check |
| Killed with missiles aboard | They are lost with it | As the dreadnought's (M4b's `sunk-aboard`) | — |
| Carried by a transport | Can't happen: no transport carries a ship | — | — |

## Alternatives

- **One attack for both weapons:** the submarine's frontal attack would turn the hull towards a
  target on land before each launch, which the dreadnought's design (M4b) avoided for the same kind
  of launcher.
- **Missiles at ships too:** the dreadnought's missile weapon accepts ships; the Boomer's would then
  launch at a ship that its torpedoes already reach. Rejected: the torpedoes serve at sea.
- **A cruise flight of its own:** the missile flies the dreadnought's missile's kind of flight, so
  `BallisticMissile` serves, with the cruise missile's own numbers.

## Interfaces

- **Rules:** `bsub` and `cmisl` in `mods/yr/rules/yuri-vehicles.yaml`; the freeze rules for
  `bsub`'s missile attack in `frozen.yaml`; the torpedoes and the missile weapons in
  `mods/yr/weapons/missiles.yaml`; the voxels and the icon in the sequences; the description in
  `fluent/rules.ftl`; the AI's naval lists.
- **Importer:** a `[[missile]]` row for the cruise missile in `ini_mapping.toml`.
- **Test map** `boomer`, with the cases above and `built-at-yard`, in which the Yuri naval yard
  builds one. Its rules fix every number they count on: the load, the rebuild time, the flight,
  the weapons' damage, the targets' strength.
