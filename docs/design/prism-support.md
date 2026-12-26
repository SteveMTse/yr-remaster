# Prism towers supporting each other (M11j, D-419)

A playtester found that our prism towers never linked up to add their damage, as the original's do. This note says
how ours do now.

## What the original does

Public sources only (ModEnc's pages for the `[General]` keys `PrismType`, `PrismSupportMax`, `PrismSupportModifier`,
`PrismSupportDelay` and `PrismSupportDuration`; Ares's documentation of prism forwarding and of the support bugs it
fixed; OpenRA/ra2#133):

- While a prism tower charges a shot, its owner's idle towers within its secondary weapon's range beam it support,
  one a frame, up to `PrismSupportMax` of them.
- Each supporter adds `PrismSupportModifier` to the shot: the shot does 1 + N × P times its damage. The bonuses add.
- A supporter can neither fire nor support for `PrismSupportDelay` frames after its beam.
- A supporter must be idle: reloaded, not charging, supporting or attacking, built, powered. Only its owner's towers
  support; the released game has no chains of support.
- Support beams are drawn in the owner's colour; a supported shot is drawn thicker than a lone one.

## Ours

`AttackPrismTower` replaces the engine's `AttackTesla` on the prism tower. It is AttackTesla's charge-then-fire
logic, ported (that trait is sealed in `OpenRA.Mods.Cnc`), with support added:

- While it charges, each tick it takes on the nearest tower that may support, the one made first of two as near, so
  every machine chooses alike. That tower fires its `support` armament, `PrismSupport`, at the charging tower, and the
  bonus counts only once that beam is fired, as Ares fixed: a tower that can't fire adds nothing.
- The tower's `IFirepowerModifier` gives 100 + N × `SupportModifier` while it fires, one modifier so that the bonuses
  add instead of compounding. The count goes back to none once the shot is fired or the charge is given up.
- A supporter rests `SupportDelay` ticks, in which it neither attacks nor supports. It may support only while idle,
  fully reloaded, not charging, working (not paused by low power or a chronosphere, nor being built) and resting not.
- A supported shot goes out from the `SupportedArmament`, `PrismShotSupported`, the same shot drawn thicker, in the
  place of the primary; the tower picks its armaments by its count of supporters. Both stay enabled, since a disabled
  armament's reload never counts down: an earlier swap by a condition left the supported armament reloading for ever
  after its first shot, so that a tower was supported once in its life (found by the review; `again` covers it). A
  supported shot whose armament still reloads goes out from the primary, with the bonus all the same.
- The import sets `SupportModifier`, `MaxSupporters` and `SupportDelay` from the `[General]` keys, and
  `PrismSupport`'s numbers, whose range is the reach, from the tower's secondary weapon.

The support armament is left out of the attack's `Armaments`, so the tower never attacks with it.

## Rejected

- **Chains of support,** as Ares allows: the released game has none.
- **Allies' towers supporting,** as Ares allows: the original takes its owner's only.
- **forcecore's AttackPrismSupported** (MustaphaTR/OpenRA): it searches several hops with LINQ and sets each shot,
  which costs more than our one search a tick while charging.

## Edge cases

- A supporter destroyed after its beam was fired still counts: its support had come.
- A supporter destroyed, disabled or busy before it is taken on is never counted.
- A target lost mid-charge ends the charge: its supporters keep their rest, as in the original.
- The owner changes: a tower supports its new owner's towers only.

## Tests

Test map `prism-support`, with its own numbers: lone shot; one supporter (150 %); three supporters with a cap of two
(200 %); a tower beyond the reach, an ally's tower and a busy tower (100 % each); a supporter's rest; and a second
supported shot of the same tower (150 %). Planted faults: ignoring the cap fails `cap`; the earlier swap of armaments
by a condition fails `again`. A shot from either armament holds back both, as the original's one weapon does.

## Known gaps

- `PrismSupportDuration` (how long a support beam is drawn) isn't imported; the beam takes its weapon's duration.
- How the beams look waits for a drawn run.
- No scenario yet for these edge cases above: a supporter destroyed after its beam, one destroyed or under
  construction before it is taken on, a target lost mid-charge, and an owner change. Low power can't be tested on its
  own with same-owner towers, since it falls on all of a player's buildings at once.
