# M4e — the brute

The brute is the Yuri side's melee soldier: trained at the Yuri barracks, and made by the
genetic mutator out of the soldiers it kills (`docs/design/genetic-mutation.md`). It walks
up to what it attacks and punches it. This note covers the brute itself and how the
soldiers it kills die.

Sources: ModEnc's `InfDeath` page, on how the original's soldiers die; upstream's rules,
read in the mod's files; Wenbo's files, through the importers, for every number, for which
traits the brute keeps, and for its art. Which barracks trains it and which side does are
checked against his rules before commit (D-080). No number, name or prerequisite from his
files is typed here.

## What the original does (ModEnc)

- A soldier killed by a warhead whose `InfDeath` is 10 plays the animation that
  `[General] InfantryBrute` names, owned by the neutral player, in place of its own death.
- A type's own flags say whether vehicles crush it, whether psionics take it, whether it
  may garrison a building and how much room it takes in a transport.

## What upstream does

- **Soldiers.** Each soldier of upstream's is written out on the shared templates:
  `^Infantry`, `^Parachutable`, an auto-target template and `^MindControllable`, with an
  `AttackFrontal`, a rookie's and an elite's `Armament` under `!rank-elite` and
  `rank-elite`, and `WithInfantryBody` attacking with its `shoot` sequence (the conscript,
  `e2`, in `mods/ra2/rules/soviet-infantry.yaml`). Our rules add to the conscript what
  every soldier of the mod needs: weapons fired from a garrison and from an open-topped
  carrier, and a pause while a temporal beam holds it.
- **Melee.** Upstream's dogs bite with an `InstantHit` weapon whose `TargetDamage` warhead
  hits only the actor aimed at (`mods/ra2/weapons/melee.yaml`).
- **Special deaths.** `^Infantry`'s `WithDeathAnimation@effect` plays, for each death type
  it lists, the sequence `die` plus that type's suffix, in the effect palette; the
  sequences `die4` to `die6` of `^Animal`, which every soldier's image inherits but the
  rocketeer's, name files of their own (`mods/ra2/sequences/defaults.yaml`). The
  rocketeer, an aircraft in upstream's rules, drops `^Infantry`'s death animations, which
  its image lacks.

## Behaviour

### The brute (`brute`)

The brute inherits the conscript, as the initiate does (D-083), for everything our rules
give a soldier, and overrides what is its own (D-092):

- it is trained in the Infantry queue, its prerequisites written by hand after upstream's
  pattern and checked privately (D-080);
- its fists are its rookie's and elite's weapons, also fired from an open-topped carrier;
  it has no garrison weapons, so a garrison that took it would add no fire;
- its name, cost, health, speed and sight come from the importer, and its sequences from
  the art importer, with its own file and icon;
- whether vehicles crush it comes from the importer: a new `[[flag_inherit]]` row gives
  every soldier whose section says it can't be crushed a template, `^Uncrushable`, that
  switches its `Crushable` off (D-092), as `^NotHuman` switches off what makes a soldier
  human (D-091);
- it speaks as the conscript until M5 maps the original's sounds, as the initiate does.

### Its fists (`Punch`, `PunchE`)

An `InstantHit` weapon with a `TargetDamage` warhead that hits soldiers, vehicles and
buildings, named after the original's weapons so the importer fills in their range,
reload, damage and Versus. Until it does, the numbers are placeholders: the brute closes to
a cell's reach and hits hard. The warhead's death type is `BruteDeath`.

### The death of its victims

A new `WithDeathAnimation@brute` on `^Infantry` plays `die10` for `BruteDeath`, after the
original's `InfDeath` number, in the effect palette, while the condition `human` holds;
`^Animal` gains the sequence `die10`, which names the file of the original's animation. A
human soldier killed by the brute plays it in place of its own death. One the game's files
call not human (D-091) plays its first death animation instead, through
`WithDeathAnimation@nothuman`, as the original's do; a vehicle or a building dies as it
always does.

## Edge cases

| Edge | What happens | Why | Case |
|------|--------------|-----|------|
| An enemy soldier in sight | The brute walks up to it and punches it to death | `AttackFrontal` with a melee weapon; auto-target | `punches-soldier` |
| Its victim dies | It plays the brute's death animation, not its own | `WithDeathAnimation@brute` | `punches-soldier` |
| Its victim isn't human | It plays its first death animation | `WithDeathAnimation@nothuman` | none: a script can't see which animation plays; the screenshots show it |
| A vehicle or a building | The brute punches it too, by the weapon's Versus | `ValidTargets` | `punches-vehicle`, `punches-building` |
| The target moves off | The brute follows, as any soldier does | `AttackFrontal` | `punches-soldier` (the victim starts away) |
| It rides in an open-topped carrier | It punches what comes within its reach from aboard | `Armament@opentopped` | `punches-from-fortress` |
| Trained | A Yuri player with a Yuri barracks may train it; a Soviet player may not | Prerequisites | `trains-at-yuri-barracks` |
| A vehicle drives over it | Crushed or not as the game's files say | The `Crushable` row's template, `^Uncrushable` | none: the import writes it, and the importer's tests cover the row |
| A controller or the dominator aims at it | Taken or not as the game's files say | The `ImmuneToPsionics` row | none, as above |
| It boards a transport, which dies | It dies with the transport, as every passenger does | `Cargo` | `dies-with-transport` |
| It is mind-controlled, where its files allow | It punches for its controller | `MindControllable` | none: covered by M4b's controller cases for any soldier |
| The genetic mutator kills it | It mutates into the firer's brute | `^Infantry`'s `MutatesOnDeath` | `brute-mutates`, in the mutation map |
| It dies mid-punch | The punch it has thrown lands; no other is thrown | `InstantHit` lands at once | none |
| It punches a rocketeer as it leaves its barracks | The rocketeer dies by no animation, as it does by any other blow | The rocketeer drops `^Infantry`'s death animations, the brute's too, which its image lacks | none: a rocketeer stands on the ground only for the tick it takes off; the lint `CheckDeathAnimations` refuses an image that lacks an animation its actor may play |

## Alternatives

- **Writing the brute out on the shared templates**, as upstream writes its soldiers. It
  would miss what our rules add to the conscript for every soldier, or copy it.
  Rejected.
- **The brute's victims' animation as a weapon fired on death** (`FireWarheadsOnDeath` with
  an effect weapon). It needs a weapon to play a sprite, where upstream's own special
  deaths are one line and one sequence. Rejected.
- **Hand-writing `-Crushable:` on the brute.** It would need no import row, and a map could
  pin it, but it would type a flag of his files into our rules, and the other soldiers
  his files make uncrushable would stay crushable. Rejected.

## Interfaces

No new code. Rules: `brute` in `rules/yuri-infantry.yaml`; `^Infantry`'s
`WithDeathAnimation@brute` and `@nothuman` in `rules/defaults.yaml`; `Punch` and `PunchE` in `weapons/melee.yaml`; `brute`'s
sequences in `sequences/infantry.yaml` and `die10` on `^Animal` there; the AI's lists.
Importer rows, in blocks of M4e's: the `[[flag_inherit]]` row on `Crushable`, with its
template `^Uncrushable` in `rules/defaults.yaml`, and the brute's `[[infantry]]` art row.

## Test maps

`brute`: the map's brutes punch with fists of the map's own, values that differ from the
import's, which kill a soldier with one blow and reach a cell and a half, as far as a
passenger of the battle fortress needs. What they punch wears armor of the map's own, which
the blow hits in full, and its soldiers carry a pinned `SpawnActorOnDeath` for
`BruteDeath`, whose marker shows a case how they died. A case per row of the table above
that has one, each shown to fail under a break of its rule by `breaks_m4e.py`.

## Open questions

- Whose colours the original's brute-death animation takes: ModEnc says the neutral
  player's, which matters only if the art is remapped. The screenshots decide the palette.
- Whether the original lets a brute punch from inside an open-topped carrier: ours does,
  within its reach, as every soldier there fires its own weapon.
