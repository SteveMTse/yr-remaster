# M4e — the brute

The brute is the Yuri side's melee soldier: trained at the Yuri barracks, and made by the
genetic mutator out of the soldiers it kills (`docs/design/genetic-mutation.md`). It walks
up to what it attacks and strikes it. This note covers the brute itself and how the
soldiers it kills die.

Sources: ModEnc's pages on `InfDeath`, `VoiceDie`, `GuardRange` and `DefaultToGuardArea`,
on how the original's soldiers die and look for enemies; the source of the original Red
Alert that EA published, read and not copied, on what an idle unit attacks; upstream's
rules, read in the mod's files; Wenbo's files, through the importers, for every number, for
which traits the brute keeps, and for its art. Which barracks trains it and which side does
are checked against his rules before commit (D-080). No number, name or prerequisite from
his files is typed here.

## What the original does (ModEnc)

- A soldier killed by a warhead whose `InfDeath` is 10 plays the animation that
  `[General] InfantryBrute` names, owned by the neutral player, in place of its own death.
- A type's own flags say whether vehicles crush it, whether psionics take it, whether it
  may garrison a building and how much room it takes in a transport.
- An `OmniCrusher`, as the battle fortress, crushes whatever isn't `OmniCrushResistant`, and
  so also a soldier whose own section says that other vehicles can't (`Crushable`).
- `GuardRange` says how many cells off a type looks for an enemy, 16 at most, even where its
  weapon reaches farther (https://modenc.renegadeprojects.com/GuardRange); without it, a type
  looks as far as its weapons reach. An idle unit fires at an enemy it can reach, and one
  whose type guards the area it stands in (`DefaultToGuardArea`) walks up to one it can't.
- In the first Red Alert a player's unit leaves a building without a weapon alone unless it
  is ordered to attack it, and a computer's doesn't (EA's published source). We take the
  later game to do the same.
- A soldier plays its `VoiceDie` whatever kills it, but a temporal weapon.

## What upstream does

- **Soldiers.** Each soldier of upstream's is written out on the shared templates:
  `^Infantry`, `^Parachutable`, an auto-target template and `^MindControllable`, with an
  `AttackFrontal`, a rookie's and an elite's `Armament` under `!rank-elite` and
  `rank-elite`, and `WithInfantryBody` attacking with its `shoot` sequence (the conscript,
  `e2`, in `mods/ra2/rules/soviet-infantry.yaml`). Our rules add to the conscript what
  every soldier of the mod needs: weapons fired from a garrison and from an open-topped
  carrier, and a pause while a temporal beam holds it.
- **Melee.** Upstream's dogs bite with an `InstantHit` weapon whose `TargetDamage` warhead
  hits only the actor aimed at (`mods/ra2/weapons/melee.yaml`). They start on the stance
  `AttackAnything`, where other soldiers of a player's start on `Defend`, which holds an
  idle unit where it stands (`AutoTarget.cs`).
- **Death voices.** `^Infantry`'s `DeathSounds@normal` plays a soldier's voice for the death
  types it lists, explosions and bullets.
- **Special deaths.** `^Infantry`'s `WithDeathAnimation@effect` plays, for each death type
  it lists, the sequence `die` plus that type's suffix, in the effect palette; the
  sequences `die4` to `die6` of `^BasicInfantry`, which every soldier's image inherits
  but the rocketeer's, name files of their own (`mods/ra2/sequences/defaults.yaml`). The
  rocketeer, an aircraft in upstream's rules, drops `^Infantry`'s death animations: its husk
  falls from where it was in their place.

## Behaviour

### The brute (`brute`)

The brute inherits the conscript, as the initiate does (D-083), for everything our rules
give a soldier, and overrides what is its own (D-092):

- it is trained in the Infantry queue, its prerequisites written by hand after upstream's
  pattern and checked privately (D-080);
- its fists are its rookie's and elite's weapons, a punch and a smash for each, of which it
  uses the one that harms what it attacks (`weapons-by-armor.md`, D-140); from inside an
  open-topped carrier it uses neither, as in the original;
- it occupies no building, so it drops the conscript's garrison weapons and names its own
  cargo type, `Infantry`, over the one that the import gives the conscript (D-083);
- its name, cost, health, speed and sight come from the importer, and its sequences from
  the art importer, with its own file and icon;
- it starts on the stance of upstream's dogs, `AttackAnything`, which walks it up to an
  enemy within the cells its section's `GuardRange` gives (a new importer row, for every
  type with an `AutoTarget`): on the conscript's stance, fists that reach a cell would leave
  an idle brute standing beside the enemies of its owner. The stance also turns an idle unit
  on buildings that bear no weapon, which a player's unit of the original leaves alone, so a
  brute goes for those only under an order to move and attack. A computer's squads move by
  that order, and so does the engine move a unit that guards another and one on its way to
  the rally point of its barracks: those brutes go for such buildings too;
- whether vehicles crush it comes from the importer: a new `[[flag_inherit]]` row gives
  every soldier whose section says it can't be crushed a template, `^Uncrushable`, that
  switches its `Crushable` off (D-092), as `^NotHuman` switches off what makes a soldier
  human (D-091). The battle fortress crushes such a soldier all the same: every soldier is
  also in the crush class that only its locomotor names, by a trait of its own, which the
  template `^OmniCrushResistant` switches off for a soldier whose section says that he
  resists it too. As with every key the importer writes (D-083), the brute takes the
  conscript's template whatever its own section says; M5's rules diff finds any soldier
  whose own section says otherwise;
- its voice comes from the sound import (`announcements.md`).

### Its fists (`Punch`, `PunchE`, `Smash`, `SmashE`)

`InstantHit` weapons with a `TargetDamage` warhead that hits soldiers, vehicles and
buildings, named after the original's weapons so the importer fills in their range,
reload, damage and Versus, and the armors that each refuses. Until it does, the numbers are
placeholders: the brute closes to a cell's reach and strikes with both at once. The
warhead's death type is `BruteDeath`.

### The death of its victims

`^Infantry`'s `DeathSounds@normal` plays the victim's voice for `BruteDeath` and the
mutation's `MutationDeath` too, as the original does for any death but a temporal weapon's.

A new `WithDeathAnimation@brute` on `^Infantry` plays `die10` for `BruteDeath`, after the
original's `InfDeath` number, in the effect palette, while the condition `human` holds;
`^Animal` gains the sequence `die10`, which names the file of the original's animation. A
human soldier killed by the brute plays it in place of its own death. One the game's files
call not human (D-091) plays its first death animation instead, through
`WithDeathAnimation@nothuman`, as the original's do; a vehicle dies as it always does, and a
building does but for its crew, who don't come out ("Edge cases").

## Edge cases

| Edge | What happens | Why | Case |
|------|--------------|-----|------|
| It is ordered to attack a soldier | It walks up to it and punches it to death | `AttackFrontal` with a melee weapon | `punches-soldier` |
| An enemy comes within its `GuardRange`, with no order given | It walks up to it and punches it; one farther off it leaves alone | The stance `AttackAnything`; the importer's `ScanRadius` | `seeks-enemies` |
| It idles near a building without a weapon | It leaves it alone; told to move and attack, or on guard over another unit, it punches it | `AutoTargetPriority@ATTACKANYTHING`, whose condition asks for such a move, as which the engine moves a guard too | `punches-building` while it idles, `punches-on-the-way` as it moves, `punches-on-guard` on guard |
| Its victim dies | The victim plays the brute's death animation, not its own | `WithDeathAnimation@brute` | `punches-soldier`, for the death type; a script can't see which animation plays: the lint `CheckDeathAnimations` checks the image has it, and the screenshots show it |
| Its victim swims | The victim plays its swim death, not the brute's | `^WithSwimSuit`'s `!swimming` (D-099) | none: a script can't see which animation plays; the lint checks the swimmer's image has it |
| Its victim isn't human | It plays its first death animation | `WithDeathAnimation@nothuman` | none: a script can't see which animation plays; the lint checks the image has it |
| It is ordered to attack a vehicle or a building | It strikes it with the blow that harms its armor, from as near as that blow needs | `InvalidTargets`, from the weapons' Versus | `smashes-vehicle`, `punches-building` |
| A building it punches dies | No crew comes out, where an explosion or a bullet frees one | Upstream's buildings answer only those two death types | none: M5's work on crews looks at every death type |
| The target moves off | The brute follows, as any soldier does | `AttackFrontal` | `punches-soldier` (the victim starts away) |
| It rides in an open-topped carrier | It strikes nothing | It drops the conscript's `Armament@opentopped` | `idles-aboard-fortress` |
| Trained | A Yuri player with a Yuri barracks may train it; a Soviet player may not | Prerequisites | `trains-at-yuri-barracks` |
| A vehicle drives over it | Crushed or not as the game's files say; by the battle fortress, crushed unless they say that it resists that too | The templates of the `Crushable` and `OmniCrushResistant` rows | none here: the import writes them, and the importer's tests cover the rows; `crushes-any-soldier` on the fortress's map shows what the templates do |
| A controller or the dominator aims at it | Taken or not as the game's files say | The `ImmuneToPsionics` row | none, as above |
| It boards a transport, which dies | It dies with the transport, as every passenger does | `Cargo` | `dies-with-transport` |
| It is clicked onto a building that soldiers occupy | It takes no order to go in | Its cargo type, `Infantry` | `occupies-no-building` |
| It is mind-controlled, where its files allow | It punches for its controller | `MindControllable` | none: covered by M4b's controller cases for any soldier |
| The genetic mutator kills it | It mutates into the firer's brute | `^Infantry`'s `MutatesOnDeath` | `brute-mutates`, in the mutation map |
| It dies mid-punch | The punch it has thrown lands; no other is thrown | `InstantHit` lands at once | none |
| It punches a rocketeer on the ground, as that leaves its barracks or a hospital heals it | The rocketeer leaves its husk, as after any other blow | The rocketeer drops `^Infantry`'s death animations, the brute's too | none: its rules hold no such animation; the lint `CheckDeathAnimations` refuses an image that lacks an animation its actor may play |

## Alternatives

- **Writing the brute out on the shared templates**, as upstream writes its soldiers. It
  would miss what our rules add to the conscript for every soldier, or copy it.
  Rejected.
- **The conscript's stance, with a longer reach to look.** It would change nothing: that
  stance lets no idle unit move, so its search leaves out whatever the fists can't reach from
  where the brute stands. Rejected.
- **The brute's victims' animation as a weapon fired on death** (`FireWarheadsOnDeath` with
  an effect weapon). It needs a weapon to play a sprite, where upstream's own special
  deaths are one line and one sequence. Rejected.
- **Hand-writing `-Crushable:` on the brute.** It would need no import row, and a map could
  pin it, but it would type a flag of his files into our rules, and the other soldiers
  his files make uncrushable would stay crushable. Rejected.

## Interfaces

The brute itself needs no new code. Rules: `brute` in `rules/yuri-infantry.yaml`;
`^Infantry`'s `WithDeathAnimation@brute` and `@nothuman`, and our additions to upstream's
`^WithSwimSuit`, in `rules/defaults.yaml`; `Punch` and `PunchE` in `weapons/melee.yaml`;
`brute`'s sequences in `sequences/infantry.yaml` and `die10` on `^Animal` there; the AI's
lists. Importer rows, in blocks of M4e's: the `[[flag_inherit]]` rows on `Crushable` and
`OmniCrushResistant`, with their templates `^Uncrushable` and `^OmniCrushResistant` in
`rules/defaults.yaml`; an `[[actor]]` row from `GuardRange` to `AutoTarget.ScanRadius`, by
the conversion `guard_range`, which ends at the original's 16 cells, and whose missing key
leaves the weapon's range to decide, as the original does; and the brute's `[[infantry]]`
art row.

A lint, `OpenRA.Mods.YR/Lint/CheckDeathAnimations.cs`, run by `--check-yaml`, reports each
death animation that an actor may play and that one of its images lacks, naming the actor,
the image and the animation. `WithDeathAnimation` plays its `DeathSequence` with a number
its death types give appended, and the engine's sequence check reads that field only as a
prefix, so an image that lacks a numbered animation passed the check, and the game threw
when the actor died that way. The lint checks the mod's rules once, against the mod's
sequences, and, for a map with actor rules or sequences of its own, the map's rules against
the map's sequences: it is a mod pass and a map pass, as `SequenceLint` explains, not a
sequences pass, whose findings would come once for each theater. An image the sequences
don't define has no animations to lack, and is passed over. Its pure part, `Check`, is
unit-tested.

## Test maps

`brute`: the map's brutes punch with fists of the map's own, values that differ from the
import's, which kill a soldier with one blow and reach a cell and a half, as far as a
passenger of the battle fortress needs, and look for an enemy as many cells off as the map
says. What they punch wears armor of the map's own, which the blow hits in full, and its
soldiers carry a pinned `SpawnActorOnDeath` for `BruteDeath`, whose marker shows a case how
they died. A case per row of the table above that has one, each shown to fail under a break
of its rule, which M4e's report lists.

## Open questions

- Whose colours the original's brute-death animation takes: ModEnc says the neutral
  player's, which matters only if the art is remapped. The screenshots decide the palette.
- Whether the original lets a brute punch from inside an open-topped carrier: ours does,
  within its reach, as every soldier there fires its own weapon.
