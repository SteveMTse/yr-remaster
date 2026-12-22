# M5d — announcements, voices and sounds

What the player hears: the announcer's warnings of the superweapons, an announcer for the Yuri side, and the voices and
weapon sounds that the game's own files name. Decision D-142.

Sources: ModEnc's pages on `soundmd.ini` and `evamd.ini`; the engine's `SupportPower`, `SoundInfo` and
`CaptureNotification`, read in its source.

## What was there

Upstream announces when a superweapon is ready, and its owner hears the launch. Nobody heard that an enemy had built
one, and nobody but the owner's side that a missile was on its way. A Yuri player heard the Soviet announcer, and our own
units spoke with voices written by hand or borrowed from another unit.

## Approach

- **Announcer.** Its files differ by side in their first letters alone, so a prefix gives the Yuri side its own. The
  events that Yuri's Revenge added are named in `mods/yr/audio/notifications.yaml` after the game's own, without their
  `EVA_`, so that the import can name them. Upstream's two events for a building switched off and on had each other's
  file, which is put right.
- **Superweapons** (`mods/yr/rules/announcements.yaml` for upstream's, beside the power for ours). When one is built,
  every other player hears which. When it is ready, its owner hears it. When it is used, everyone does, but for the
  psychic dominator, whose blast every player hears as a sound alone. The drops and
  the spy plane tell their owner when they are ready; the psychic reveal has a sound of its own.
- **Tech buildings.** Each has its own announcement for who captures it, which the rules import takes from
  `CaptureEvaEvent`.
- **Voices and sounds** (`tools/import/sounds_from_ini.py`). A type's section names its sounds, and the sound list names
  each sound's files. The import writes a voice set for every type whose actor speaks, and gives the actor that set; it
  gives each weapon its `Report`; and it gives the traits that `tools/import/sounds.toml` lists the sounds that the
  rules name once for all. A soldier's set inherits upstream's cries of the burnt and the crushed.

## Alternatives

- **Voice sets written by hand for each unit**, as M3 and M4 did for a few: seventy lists copied from the game's files.
  Rejected.
- **A voice set for each of the game's sounds**, with the engine's names mapped to them: the engine asks one set of an
  actor for all its phrases. Rejected.
- **The sounds in the rules import.** It has its own index and three outputs of its own, and the rules import is long
  enough. Rejected.

## Edge cases

| Edge | What happens | Case |
|------|--------------|------|
| A type names no sound, or one that the list lacks | The next key's sound, or our voice as it was; the import names a sound that is lacking | unit tests |
| A type names no sound for a phrase that its actor speaks | It keeps our voice whole: the engine stops the game over a phrase that a set lacks | unit tests |
| A rule of ours loses the trait or the weapon that a sound was for | The next import drops the sound: it leaves its own last output out of what it reads | unit tests |
| A Yuri player takes the American radar tower | His announcer says a neighbouring line when its paratroopers are ready: a power has one event for all | none |
| A sound loops, with files for its start and its end | One of those between: the engine plays a report once for each shot | unit tests |
| A side's announcer lacks an event | Nothing is said | none |
| A superweapon changes hands | Its next owner hears when it is ready; it isn't announced again | none: upstream's |
| A spectator | Hears no launch, as upstream has it | none |
| A sound that the game's archive holds uncompressed | It plays: upstream's loader gave it a broken header, which stopped the game (D-147) | unit tests |
| A checkout without the game's files | The imported files are empty and our hand-written voices stand | CI's placeholders |

## What it leaves

- The volume, range, pitch and priority that the sound list gives each sound: the engine has no field for them.
- A slave that has been freed still speaks as an enslaved one, as the engine's voice can't change with a condition.
- The announcements for robot tanks that go off line and come back, and for a strike by Boris.
- What the game plays when a unit deploys, enters or leaves a transport, or is made by a building.

## Tests

pytest for the sound import and the conversion; the YAML lint, which refuses a notification or a phrase that no audio
rule has; a private check that each file the engine will look for, by the name it makes, is in the game's own archives and has sound
data the engine finds. How it sounds, Wenbo judges.
