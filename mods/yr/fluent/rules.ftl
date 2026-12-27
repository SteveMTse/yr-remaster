## Rules: descriptions of the Yuri country and of the actors upstream lacks, whose names come from the imported string
## table; and the China country's name and description, and its own units', which no file of the game has
## (docs/design/china-side.md)

faction-yuri =
    .description =
    Yuri
    Takes enemies under mind control, mines ore
    with slaves and grinds units into money.

faction-china =
    .name = China
    .description =
    China
    A fourth side, armed as the Soviets are, with units of its own
    and armour that takes a tenth less damage.

actor-cnhtnk =
    .name = Qilin Tank
    .description =
    Main battle tank whose shots hit harder
    than the heavy tank's.
      Strong vs Vehicles, Structures
      Weak vs Infantry, Aircraft

actor-cnapoc =
    .name = Fortress Tank
    .description =
    Super-heavy tank that slowly repairs itself
    from the day it is built.
      Strong vs Vehicles, Infantry, Aircraft
      Weak vs Structures

actor-cne2 =
    .name = Militia
    .description =
    Cheap rifle infantry, raised in numbers.
      Strong vs Infantry
      Weak vs Vehicles, Aircraft

actor-cnv3 =
    .name = Thunder Launcher
    .description =
    Truck that launches a long-range rocket from
    farther away; anti-aircraft fire can shoot it down.
      Strong vs Structures, Infantry
      Weak vs Aircraft

actor-cnwall =
    .name = Great Wall
    .description =
    Wall that takes half the damage of others.

bot-easy =
    .name = Easy AI

bot-normal =
    .name = Normal AI

bot-brutal =
    .name = Brutal AI

# Not an attribute of the base mod's actor-caairp, whose message would replace one of the same name here.
actor-caairp-yuri-drop =
    A cargo plane drops initiates
    anywhere on the map.

actor-ggi =
    .description =
    Infantry with a machine gun. Deployed, fires
    missiles at vehicles and aircraft instead.
      Strong vs Infantry, and deployed vs Vehicles, Aircraft
      Weak vs Structures

actor-naindp =
    .description =
    Makes what you build cheaper and quicker to make,
    each kind by its discount in the game's rules.

actor-garobo =
    .description = Runs robot tanks while powered.

actor-robo =
    .description =
    Crewless hover tank that stops without a powered
    robot control center. Can't be mind-controlled.
      Strong vs Vehicles
      Weak vs Infantry, Aircraft

actor-nabnkr =
    .description =
    Bunker that soldiers who may occupy buildings
    garrison and fire from.

actor-bfrt =
    .description =
    Heavy transport whose passengers fire out of it,
    even on the move. Crushes vehicles in its way.
      Strong vs Infantry, Vehicles while manned
      Weak vs Aircraft

actor-schp =
    .description =
    Helicopter that fights from the air; deployed,
    it lands to shell ground targets from afar.
      Strong vs Ground units, Buildings
      Weak vs Aircraft

## The radar tower's message is upstream's, which a message here would replace whole.
actor-naradr-spyplane =
    .description =
    Sends a spy plane over the target to reveal
    the area around it for a moment.

## The psychic sensor's message is upstream's, which a message here would replace whole.
actor-napsis-radar =
    .description =
    Provides radar, and shows what enemy units
    near it have been ordered to attack.

actor-napsis-psychicreveal =
    .description =
    Lifts the shroud from an area for a while.

support-power-forceshield =
    .description =
    Makes the buildings in a small area invulnerable
    for a while, then blacks out your power.

actor-v3 =
    .description =
    Truck that launches a long-range rocket, which
    anti-aircraft fire can shoot down.
      Strong vs Structures, Infantry
      Weak vs Aircraft

actor-dred =
    .description =
    Battleship that launches long-range missiles,
    which anti-aircraft fire can shoot down.
      Strong vs Structures, Ships
      Weak vs Aircraft, Submarines

actor-boris =
    .description =
    Hero with a rifle who marks a building for an
    air strike by a team of jets.
      Strong vs Infantry, Structures
      Weak vs Vehicles, Aircraft

actor-yappet =
    .description =
    Superweapon whose psychic blast takes control
    of the enemy units in the area it strikes.
    .power-description =
    Blasts an area, then takes for good every enemy
    unit left in it that is on the ground and can be
    mind-controlled.

actor-yagntc =
    .description =
    Superweapon whose blast turns the soldiers it
    kills into brutes of your own.
    .power-description =
    Blasts an area: each soldier it kills rises as
    a brute on your side.

actor-brute =
    .description =
    Strong soldier who walks up to its target and
    punches it.
      Strong vs Infantry, Vehicles
      Weak vs Aircraft

actor-ltnk =
    .description =
    Light battle tank of the Yuri side.
      Strong vs Vehicles
      Weak vs Infantry, Aircraft

actor-smin =
    .description =
    Mobile refinery whose slaves mine the ore around
    it. Deploys to mine, and packs up to move on.
      Strong vs Infantry
      Weak vs Vehicles, Aircraft

actor-yarefn =
    .description =
    Refinery whose slaves mine the ore around it.
    Packs up into a slave miner to move on.

actor-yagrnd =
    .description =
    Takes in your own infantry and vehicles,
    and pays you for each.

actor-yapsyt =
    .description =
    Defence that takes control of enemy units in
    its range while powered.
      Strong vs Infantry, Vehicles
      Weak vs Aircraft

actor-mind =
    .description =
    Tank that takes control of several enemy units,
    but takes harm while it holds too many.
      Strong vs Infantry, Vehicles
      Weak vs Aircraft, Buildings

actor-init =
    .description =
    Cheap infantry whose psychic blast sets what
    it hits alight.
      Strong vs Infantry
      Weak vs Vehicles, Aircraft

actor-yapowr =
    .description =
    Provides power for other structures, and more
    for each soldier inside it.

## M4f's vehicles, ships and defences

actor-ytnk =
    .description =
    Tank whose gattling gun fires faster the longer
    it fires, at ground and air alike.
      Strong vs Infantry, Aircraft
      Weak vs Vehicles, Buildings

actor-tele =
    .description =
    Tank whose beam lifts an enemy vehicle off the
    ground and draws it in, and whose wave harms
    buildings.
      Strong vs Vehicles, Buildings
      Weak vs Infantry, Aircraft

actor-yaggun =
    .description =
    Defence whose gattling gun fires faster the
    longer it fires, at ground and air, while powered.
      Strong vs Infantry, Aircraft
      Weak vs Vehicles

actor-natbnk =
    .description =
    Bunker a vehicle with a turret drives into, to
    fire with more damage, faster and farther.

actor-bsub =
    .description =
    Submarine that hides underwater, fires torpedoes
    at ships and launches cruise missiles at targets
    on land.
      Strong vs Ships, Buildings
      Weak vs Aircraft

actor-caos =
    .description =
    Drone whose gas sends the units around it
    berserk for a while. Deploy to release it at once.
      Strong vs Infantry, Vehicles
      Weak vs Aircraft, Buildings

actor-virus =
    .description =
    Sniper whose kills leave a cloud of poison gas
    that drifts with the wind and hurts every soldier
    it passes over, whoever owns it.
      Strong vs Infantry
      Weak vs Vehicles, Aircraft, Buildings

actor-disk =
    .description =
    Hovering disc whose laser hits units and aircraft.
    Over a power plant it cuts its owner's power;
    over a refinery it takes its owner's money.
      Strong vs Infantry, Vehicles, Aircraft
      Weak vs Buildings

actor-lunr =
    .description =
    Cosmonaut with a jet pack and a laser.
      Strong vs Infantry, Aircraft
      Weak vs Vehicles

## The lobby's checkbox for the engine's developer mode, which is our cheats.
checkbox-cheats =
    .label = Cheats
    .description = Enables cheats and developer commands

checkbox-superweapons =
    .label = Superweapons
    .description = Superweapon buildings can be built
