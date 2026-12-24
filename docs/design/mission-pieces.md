# M9, M10 — what the first game's missions name and the mod lacks

The first game's missions name a ship, a plane, animations and the parts of a building that the mod doesn't have, and
crates, which the cluster's draft a0015 makes. This note fixes how the rest comes in, what changes in the importers,
and the tests, before any of it is built.

Sources: ModEnc's public pages on `Translucent`, `Translucency`, `StartSound`, `Report` and `NoSpawnAlt` (read on 22
December 2026); the engine's code, for the `Alpha` of a sprite sequence; upstream's `mods/ra2/sequences`, which name
the ship's two models and one for the plane; Wenbo's files, through the importers, for every number, the plane's look
and every animation. No number from his files is typed here.

## What the original does

- **The ship** is one that only missions place: its rules have the dreadnought's keys, nobody builds it, and like the
  dreadnought it shows another model while its missiles are out. A unit with `NoSpawnAlt` shows the model of its image's
  name and `WO` then (ModEnc).
- **The plane** is one that teams fly across a map, with the paratrooper plane's keys but no room for passengers. Nobody
  builds it either. Its `Image` draws it as another type.
- **The animations** are ones that triggers play at a waypoint. `Translucent=yes` fades an animation out over its
  length, from opaque in steps of 25 percent; `Translucency` draws it 0, 25, 50 or 75 percent see-through for as long
  as it lasts (ModEnc). An animation plays its `StartSound` as it is made, and its `Report` where it has no
  `StartSound`. An empty `StartSound` is none: our INI reader skips a key without a value, as the reader of EA's
  published Red Alert code does (`tools/import/ini.py`).
- **The building's parts** are placed on some of the maps. The game's archives hold no picture of them in any theater,
  and no trigger, tag or team names them.
- **A house's plan** can name a building type that the game lists and of which its rules say nothing. Such a type is
  one with no rules at all.

## Ours

- **The ship** (`vlad`, `mods/yr/rules/soviet-naval.yaml`) inherits our dreadnought, without `Buildable`. So it launches
  its missiles at what it is told to attack, holds still while they rest on its deck, and is drawn without them while
  none is aboard. Its numbers come from the rules import, as every unit's do. `mods/yr/sequences/voxels.yaml` gives it
  its models, `vlad` and `vladwo`, by the `NoSpawnAlt` rule. The places of the missiles on its deck are the
  dreadnought's until a picture shows that they need others.
- **The plane** (`cargoplane`, `mods/yr/rules/aircraft.yaml`) inherits upstream's paratrooper plane without its cargo
  and its drop. Whenever nothing keeps it busy, it leaves the map at the nearest edge, as a plane that only crosses a
  map should; upstream's would hover where it stopped. So a step that gives its team nothing to do, such as `Guard`,
  sends it off as well. `campaign.yaml` counts it among its house's aircraft, as it does the other planes. The rules
  import draws it as the type that its section's `Image` names: a row of `tools/import/ini_mapping.toml` that is for
  this actor alone (`actors`) writes that type into its `RenderVoxels`; the import and the fidelity tools ask the
  row which actors it is for in one place (`Row.is_for`). Without the import it has the model that upstream's
  sequences name for it.
- **The animations** come in as the other animations that triggers name do: a row without a key in
  `tools/import/art_sequences.toml`, whose image has the animation's name.
- **See-through animations.** The conversion of every animation (`effect_sequences.py`) reads `Translucency` into a
  constant `Alpha` for the sequence, and `Translucent` into `SteppedAlphaFade`, a field of our own sequences
  (`TheaterSpriteSequence`): the first quarter of the frames is drawn opaque, and each quarter after it a quarter more
  see-through. The sequence works the steps out from its length as the game loads it, which the importer doesn't
  know where the sequence plays the whole file (`Length: *`). The conversion refuses an animation that sets both keys,
  as no source says which counts, a `Translucency` other than those four values, and `Translucent` on an animation
  that loops, even over every frame: the original's steps go with the frames of the file, and no source says how it
  fades a loop. Like the conversion's other refusals, it stops the sequences import. The effects that the mod had
  before and that set `Translucent` fade now as the original's do.
- **An animation's sound.** `build_missions.py` reads the art rules of each mission's own game, as it reads its lists
  of sounds, for the sound that each animation plays as it starts: its `StartSound`, else its `Report`. A list of more
  than one sound, of which the original picks one at random, and a sound that the mission's list hasn't got, are left
  out, saying so, and the animation plays without one. `mission_data.py` writes the sound into the `PlayAnimation`
  action as `Sound`, and among the mission's sounds. `PlayAnimationAction` plays it at the waypoint as the animation
  starts, once (`MissionSounds.PlayOnceAt`), so that `StopSoundsAt` doesn't stop it: that stops only what
  `PlaySoundAt` plays. The lint checks the sound as it checks every other.
- **The building's parts** stay out. The map's import leaves out every actor of a type the mod lacks, and says so.
- **Plans.** `triggers_dump.py` lists a building that a house plans among the `missing` buildings where neither the
  rules of the map's game nor the map's own describe it, as it does one that a trigger means by its number.
  `mission_data.py` leaves each of those out of the house's plan, and says so: nothing of ours makes an actor of no
  rules. A type that they describe and the mod lacks stays in the plan, so that the lint names it.

## Edge cases

- **A map's changes to the dreadnought or the paratrooper plane** reach the ship or the plane too, for each key that
  their own rules don't set, since both inherit actors of ours rather than templates. That is a known divergence: the
  original's sections don't share their changes. Undoing it would take a template split out of each parent.
- **The plane shot down** falls as upstream's paratrooper plane's husk, which keeps that plane's model whatever look
  the import gives ours.
- **A plane whose team is gone, or done with it,** has nothing to do, so it leaves the map (the test map's
  `cargo-plane` case).
- **The ship sunk or mind-controlled** does what the dreadnought does, through the traits that it inherits; this task
  adds nothing to them.
- **An effect that shows a particle**, not an animation, goes through the particles' conversion, which doesn't read
  the particle's `Translucency`: a known gap of that conversion.

## Rejected

- **Following `Image` for every unit in the rules import.** Many of the original's types are drawn as another; ours draw
  most of those by sequences that upstream wrote under the unit's own name. Following `Image` everywhere would change
  the pictures and icons of units that are drawn right today; each one is a change of its own, checked by eye.
- **The plane as upstream's paratrooper plane itself.** The teams name the type, and the original's carries nobody.
- **The plane's model in our sequences.** It is a fact of Wenbo's files, which committed files don't type (D-126).
- **Working out again which planned building no rules describe**, in `mission_data.py` from rules that
  `build_missions.py` hands it. The dump already decides that for the triggers, from the rules of the map's own game; a
  second reading would be a second definition, from other rules for a map of the first game.
- **The sound in the sequence.** A sequence holds no sound. The effects that a unit or a weapon shows are heard through
  the traits that show them, as the disc's drain is.
- **`AlphaFade` for `Translucent`.** It fades smoothly to nothing; the original's steps are of 25 percent.
- **An `Alpha` for each frame, from the importer.** It would need the frame count of every effect's file, which the
  effects' import doesn't read: a sequence of the whole file has `Length: *`.
- **Pictures of our own for the building's parts.** Nobody sees them in the original.
- **A type of our own for a planned building that no rules describe.** It would have no numbers to import, and no
  source says what the original makes of it.

## Tests

- `tests/tools/test_effect_sequences.py`: `Translucency` gives a constant `Alpha`, also on a loop; `Translucent` gives
  the stepped fade; both together, a `Translucency` of another value, and `Translucent` on a loop are refused; neither
  gives no `Alpha`.
- `OpenRA.Mods.YR.Tests/SteppedAlphaFadeTest.cs`: the steps for every length from one frame to eight; a sequence that
  fades in steps beside an opaque one; the stepped fade with another `Alpha`, `AlphaFade` or `Reverses` refused, also
  where it comes from the image's defaults, which a sequence fades by as well.
- `tests/tools/test_rules_from_ini.py`: a row names the actors it is for in any case, and writes nothing for the
  others; `Row.is_for` takes a row's lists and actors together; one for an actor that our rules lack is reported;
  the committed mapping draws the cargo plane as its section says. `tests/tools/test_fidelity_left_out.py`: such a
  row is compared for its own actors alone. `tests/tools/test_fidelity_unused.py`: its key, where the import leaves
  it unused, is `unapplied` in its own actors' sections and `unmapped` in every other, and a numbered key that such
  a row reads for other actors is still a gattling's; `tests/tools/test_fidelity_explanations.py` lets a family of
  explanations cover the key for the other types.
- `tests/tools/test_mission_data.py`: a played animation with a `StartSound` gets it as its `Sound`, which is among the
  mission's sounds; one with a `Report` alone gets that; one with both, the `StartSound`; one with neither, none; a
  `Report` of two sounds, or a sound that the list hasn't got, gives none, saying so; particles of the same name get
  none; a house plans no building that the dump lists as described by no rules, and says so.
  `tests/tools/test_triggers_dump.py`: a building that a house plans and no rules describe is listed as missing, and
  not once the map's own rules describe it. `tests/tools/test_build_missions.py`: each mission reads the art rules of
  its own game; a house plans a building of a type that the game lists only where the map's own rules describe it.
- The test map `mission-pieces`: no player can build the ship, and its missiles hit a tank; a trigger brings a team of
  the plane, which flies to its waypoint carrying nobody, and the plane leaves the map at its nearest edge once its
  team has ended; a trigger plays both animations, the first with a sound, and one that the mod had before, which
  the map sees fail only by a crash. The pictures of the ship's two models, of the plane and of the animations are
  looked at by eye.
- The campaign maps' lint: the errors for the ship, the plane, the animations and the plans are gone.

## Open questions

1. Which of `Translucent` and `Translucency` counts where an animation sets both? Ours refuse it.
2. Where the game's archives hold no picture of a placed building, does the original keep the building, unseen, where it
   stands? Ours leave it out.
3. How does the original split the frames of a see-through animation into quarters where four doesn't divide their
   number? Ours draw frame f of n with the quarter that 4 × f / n falls in, rounded down; ModEnc says only that each
   step is a quarter.
