# Tech buildings

Neutral buildings on the map that serve whoever an engineer takes them for. M5 (PLAN.md), decision D-141.
Upstream has the oil derrick, the tech airport, the outpost and a hospital; this note is about what it lacks.

Sources: ModEnc's pages `SecretLab`, `Secret Lab System`, `InfantryGainSelfHeal`, `UnitsGainSelfHeal`, the
`SelfHeal*` keys and `Paradrops`, read on 2026-12-21; the engine's `TechTree`, `ProductionQueue` and `World.Remove`.

## What the original does

- **Machine shop and hospital.** While a player holds one, his vehicles or his soldiers mend by themselves wherever
  they are: every so many frames, each regains an amount times the building's own number, and several buildings add
  up. `[General]` gives the frames and the amounts. An `Organic` vehicle, a sea animal, mends as a soldier does. The pages
  say nothing about ships and aircraft; a ship is of the vehicle types, so it mends with them, and an aircraft doesn't.
- **Power plant.** It adds its power to its holder's.
- **Secret lab.** As the map loads, each lab draws one item from the lists of `[General]`, a different one for each lab.
  Whoever holds the lab may build it. The pages are silent on whether it still asks for its other buildings. We take it
  that it doesn't, since the item would else stay out of reach of the players it is meant for, but it needs a building
  that makes its kind.
- **Airport.** It drops the soldiers `[General]` gives its holder's side. The American radar has a list of its own.

## Our design

- `ProvidesMending` marks a building with what it mends (`Type`) and its number (`Shares`). `ReceivesMending`, on what is
  mended, sums the shares of its owner's buildings of its type every `Interval` ticks. The ticks are the world's, so
  everything mends together, as in the original. Only a hurt actor looks for buildings, and only then, so an army costs
  nothing while it is whole.
- `UnlocksSecret` draws its item with the world's random numbers when the building is created, leaving out what other
  labs hold. As the lab joins the world, it takes the item out of its owner's tech tree and puts it back with nothing
  asked for, for each of his queues that builds its kind; as the lab leaves, it puts it back as the rules have it. The
  engine takes a building out of the world while it changes hands, so a capture needs nothing more. The item keeps its
  build limit, and a queue without its factory still builds nothing, so Neutral, who holds the labs first, has no use
  of them.
- The airport's drop for the Yuri side is one more `ParatroopersPower`, as upstream's two are.
- Upstream's outpost has a gun but no list of what it fires at by itself, so it never did. It takes the
  template of a defence against the ground and the air (`outpost`).
- The rules import has a new table, `[[general_types]]`: a field that names actors, from keys of `[General]` that list
  types. It leaves out a type we have no actor for, or can't build, and says so.
- The sequence import places each new building's images over its foundation, and the rules import gives the building,
  and now its rubble, the same size.

## Countries

Upstream gives each country its own type, and the test map `countries` plays all nine. What a type asks for was compared
privately with the original's rules (D-080 did so for the Yuri side). Four kinds of differences are put right in
`mods/yr/rules/prerequisites.yaml`: a type that may ask for any side's building of a kind (`radar`, `refinery` and the
new `tech`), where upstream names one building; the Navy SEAL, which upstream leaves out of every queue; the three
commandos that a spy's stolen technology gives, one for each side's tech centre and at any side's barracks; and the
countries' own types, which go by the country of whoever builds and not by the one that built the factory (D-219). Not
done: the original lets whoever holds certain landmarks train a few types without their other buildings
(`PrerequisiteOverride`).

## Rejected

- `GrantConditionOnPrerequisite` with `ChangesHealth` for the mending: a second building would add nothing, and each
  actor would mend on ticks of its own.
- A second actor for each item a lab may hold, with prerequisites of its own: it would write the game's list into our
  rules, and scripts, bots and conditions that name the item would miss its twin.
- An "or" for the engine's prerequisites, which is an engine patch for one building.

## Edge cases

| Case | What happens |
|---|---|
| The lab is taken, destroyed or sold | its item asks for its usual buildings again; one in production is cancelled and refunded, as when any prerequisite falls (`secret-labs`, `lab-lost`) |
| More labs than items | the labs left over hold none (`lab-lost`) |
| The item is one the holder can build anyway | nothing changes for him, as in the original |
| The sidebar's tooltip of an item that a lab gives | it still names the buildings that the item asks for: the engine reads them from the rules |
| A mended unit is under the chronosphere's or a legionnaire's beam | it doesn't mend: `ReceivesMending` is off (`mending-edges`) |
| A mended unit changes hands | its new owner's buildings mend it (`mending-edges`) |
| A dolphin, a squid or a ship | the hospital mends the beasts, the machine shop the ship (`mending-edges`) |

## Tests

`maps/test/tech-buildings` plays every building and `maps/test/countries` every country; `ReceivesMendingInfoTest`
covers the rules' errors, and `test_rules_from_ini_tech.py` the import.
