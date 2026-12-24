--[[
   Regression test for a mission's triggers (docs/design/mission-player.md): what each event waits for and what it lets
   pass, how often a tag springs, and what the actions do.

   It plays itself. Run
     tools/testmaps/run_test_map.py mission-triggers
   which starts the game on this map and prints the "TEST mission-triggers" lines of the lua log.
   triggers.yaml holds the triggers, as the importer writes a mission's. Most have nothing to do but to spring, and
   this script counts how often each does: a case has things happen at a place of its own, one after the other, and
   says each time how often its triggers must have sprung by then. Some have no events, and this script springs them
   to see what their actions do. The player has nothing on the map but an ally's vehicle in a corner, and the map
   stays black but for what a trigger shows. The cases all run at once, except for the last one, which ends the
   mission:
     enters-cell            a soldier who comes onto a cell twice springs the triggers for his house and for anyone
                            twice, and a building that is put up on one is nobody who comes;
     stands-there-already   one who stands on his cell as the mission begins comes only once he has left it;
     flies-over             an aircraft over a cell, or one that lands on it, is there only for a trigger that asks for
                            aircraft as well, and a soldier on the next cell isn't there for either;
     drives-over            a car that drives over a high bridge comes over the cell beneath its deck;
     selected               the player selects a vehicle, which isn't what the engine does as that becomes a building
                            with the same tag;
     crosses-lines          a soldier far from a cell crosses the row that it lies in, and then its column;
     captor-enters          an engineer has come into the building that he captures, as his house's. Its own house
                            has lost it, and his him, unless a trigger leaves out who goes into a building;
     captor-comes-first     what waits for him springs before what waits for the loss, and can switch that off;
     spy-enters             a spy has come into a building, whom another trigger tells from the engineer. He is lost
                            as well, and the building isn't;
     occupant-enters        a soldier has come into the bunker that he occupies;
     tells-hits-apart       a friend's hit, an enemy's, the one that leaves a quarter of the health, and a repair;
     judged-as-it-was       a hit counts as an enemy's by whose the target was then, and the tag goes on with its
                            carrier when that changes hands;
     seized-as-attacked     a psychic who takes a car over has attacked it, as its foe and as his house, and has done
                            it no harm;
     tells-ends-apart       a death by an enemy, one by its own house, a sale, and who vanishes without any;
     controlled             a car is lost once another house's controller takes it over, and not again as triggers give
                            it to a third house and back, which leaves it under control, nor as it goes back once that
                            ends; taken over again, it is lost again;
     given-as-taken         a car that a trigger gives away in the tick in which a controller takes it over goes to
                            whom it was given, once the controller is gone;
     taken-as-it-deploys    a car that becomes a building in the tick in which a controller takes it over isn't lost,
                            and the building is its house's;
     controlled-in-team     a member of a team is lost to the team's tag just so, and then doesn't carry it any more;
     captured-in-team       so is a building that a member has become as an engineer captures it, who has come into it;
     taken-with-rider       who rides in a car is lost as a controller takes the car over, and goes back with it as that
                            ends;
     given-with-rider       one under control rides in a car that a trigger gives away. He is given away with it, and
                            goes back to his own house once the controller is gone;
     vanishes-on-the-way    of two engineers whose team vanishes as one of them has captured a building only that one is
                            lost, though the other was about to go into it; and so of a team of the player's own, whose
                            members keep its tag once it is over;
     dominated              a psychic dominator takes a unit from the house that has it by then, be it by mind control,
                            but not from its own;
     rides-away             one who vanishes with the car that he has got into isn't lost;
     springs-for-all        a tag for all of its carriers waits for each that is left, and then acts on all, once;
     springs-once           a tag that springs once has sprung for good,
     springs-once-more      unless a team comes that is to carry it: then it does once more, also for who comes onto a
                            cell of the tag's;
     goes-with-the-form     a vehicle that becomes a building isn't destroyed, the building carries its tag, and its
                            house has finished it, as a construction yard comes of nothing else; so has the house of a
                            slave miner that becomes a refinery, but not that of a refinery that becomes a miner again;
     one-after-the-other    a soldier who comes springs one trigger of a chain, and none that this one enables;
     acts-on-triggers       one that is taken out of the game can't be enabled, one that is disabled can be sprung, and
                            one that springs takes the other trigger of its tag with it;
     low-power              a house that makes just what it uses isn't short of power;
     credits                a house's credits are its cash and what it has in store;
     factories              a house without barracks sits idle, also with those that somebody else has;
     losses                 what others kill or take of a house's counts, and nothing that it destroys or gives away
                            itself; a building of nobody's that its soldiers hold is lost to nobody as the enemy takes
                            it, and they are lost;
     none-left              infantry and vehicles, ships, and buildings are gone one after the other, and no plane
                            counts;
     types                  a house's own building, how many there are of a type, and that the last one has gone;
     built                  a building counts as built once its house has placed it or a script has had the house
                            finish it, where there is room, if need be far off, two at once in two places, and not if a
                            trigger puts it up;
     taken                  a building takes up each of its cells, also one far from its centre, which no actor's
                            centre is near, and a soldier his; the cell beside the building, and one off the map, are
                            free, and so is the soldier's once he has gone;
     bridge-falls           a bridge over a cell falls, and not the one over another;
     crate                  a crate pays who takes it, and another gives them a unit;
     blast                  a blast hurts what is at its waypoint and nothing two cells away;
     gives-carriers         every carrier of a tag becomes another house's, which is no loss,
     destroys-carriers      or dies as by an explosion, which is the end of each, of a lamp and of a building too that
                            no weapon harms,
     sells-carrier          or is sold;
     empties-carrier        those in a bunker are put out of it;
     wakes-carriers         two that keep still among their enemies fire once they are woken;
     discovery              the player discovers what a trigger shows: around a waypoint, on the land that it lies on,
                            or on the whole map; and after all has gone dark, who has come since;
     camera                 the player's view starts at a waypoint, jumps to another, glides back at its speed, and
                            leaves the part of the map that it is kept to only once it may;
     shows-all              whatever else shows or plays something does so, one after the other;
     countdown              the countdown stands while it is stopped, runs out once, and anew when it is set again;
     clocks                 a time goes by from when a trigger is enabled, and again from each time that it springs;
     tech-level             a type can be built by the houses whose level is as high as its own, and below 0 by none;
     difficulty             the mission has only the triggers of its difficulty, whatever springs them;
     variables              variables that are on at the start, and those that a trigger sets or clears;
     waits-for-variable     the clock of a trigger stands still as long as a variable isn't as it wants;
     player-wins            the player wins, with which the mission is over for every trigger.

   The map's rules and weapons fix the numbers that the cases count on. Every soldier here fires one shot and no more.
]]

-- The actors that the map places: see each case. The script gives some of them to another house, or heals them.
-- luacheck: globals Struck Turncoat GivenTaxi GivenPlant RedsLab
-- luacheck: read globals GateRunner Squatter Nighthawk SkyWalker Walker Prize Captor Vault Thief Nest Lodger
-- luacheck: read globals FriendsShooter RedShooter RedMarksman BlueMarksman Slain Slayer Suicide Sold Vanished
-- luacheck: read globals Seized Seizer
-- luacheck: read globals GuardA GuardB GuardC PairA PairB Single Mover ChainRunner IdleBarracks OwnSoldier OwnPlant
-- luacheck: read globals FirstSoldier SoldiersFirstFoe SecondSoldier SoldiersController FirstPlant PlantsFirstFoe
-- luacheck: read globals SecondPlant PlantsCaptor HeldBunker BunkersHolder BunkersCaptor
-- luacheck: read globals LastSoldier LastTaxi LastPlant LastShip LastPlane Camper CampersTower
-- luacheck: read globals OnlyTruck BridgeCar Chosen BridgeOne Finder InTheBlast BesideTheBlast
-- luacheck: read globals GiftA GiftB DoomedA DoomedB DoomedLamp DoomedPlant Witness
-- luacheck: read globals ForSale Shelter SleepersTarget PeacefulTarget Secured SecuredsCaptor
-- luacheck: read globals Controlled Controller Decoy TakersPlant TakersTower TaxisController Rider Ride
-- luacheck: read globals YardsCaptor TakenRider TakenCar TakenCarsController GivenRider GivenCar GivenRidersController
-- luacheck: read globals Raided RutWalker BuildersYard BlueMiner BlueRefinery
-- luacheck: read globals Dominated RedsPuppet RedsPuppeteer DominantsPuppet DominantsPuppeteer

Tester = Player.GetPlayer("Tester")
Red = Player.GetPlayer("Red")
Blue = Player.GetPlayer("Blue")
Dominant = Player.GetPlayer("Dominant")
Strider = Player.GetPlayer("Strider")
Friend = Player.GetPlayer("Friend")
Dim = Player.GetPlayer("Dim")
Poor = Player.GetPlayer("Poor")
Idle = Player.GetPlayer("Idle")
Builder = Player.GetPlayer("Builder")
Ally = Player.GetPlayer("Ally")

HasCome = function(actor, cell)
	return actor.IsIdle and actor.Location == cell
end

-- An aircraft that has nothing left to do comes down where it is.
HasLanded = function(aircraft)
	return aircraft.IsIdle and aircraft.CenterPosition.Z == 0
end

Hurt = function(actor)
	actor.Health = actor.Health - 1
end

-- The cases follow, in the order of the list above.

Gate = CPos.New(64, -52)
Plot = CPos.New(64, -57)
Watch("gate-red", "gate-blue", "gate-anyone", "plot-entered")
EntersCell = function()
	PlaySteps("enters-cell", {
		{
			After = "a soldier came onto the cell",
			Act = function() GateRunner.Move(Gate) end,
			Until = function() return HasCome(GateRunner, Gate) end,
			Sprang = { ["gate-red"] = 1, ["gate-blue"] = 0, ["gate-anyone"] = 1 }
		},
		{
			After = "he had gone on and come back",
			Act = function()
				GateRunner.Move(Gate + CVec.New(4, 0))
				GateRunner.Move(Gate)
			end,
			Until = function() return HasCome(GateRunner, Gate) end,
			Sprang = { ["gate-red"] = 2, ["gate-blue"] = 0, ["gate-anyone"] = 2 }
		},
		{
			After = "a building was put up on another cell",
			Act = function() Actor.Create("gapowr", true, { Owner = Red, Location = Plot }) end,
			Sprang = { ["plot-entered"] = 0 }
		}
	})
end

Watch("post-entered")
StandsThereAlready = function()
	local post = Squatter.Location
	PlaySteps("stands-there-already", {
		{
			After = "the mission had begun",
			Sprang = { ["post-entered"] = 0 }
		},
		{
			After = "he had left the cell and come back",
			Act = function()
				Squatter.Move(post + CVec.New(3, 0))
				Squatter.Move(post)
			end,
			Until = function() return HasCome(Squatter, post) end,
			Sprang = { ["post-entered"] = 1 }
		}
	})
end

Sky = CPos.New(92, -52)
Watch("sky-over", "sky-entered")
FliesOver = function()
	local before = Nighthawk.Location
	local beyond = Sky + CVec.New(6, 0)
	local planeIsGone = false
	PlaySteps("flies-over", {
		{
			After = "a helicopter had flown over the cell",
			Act = function() Nighthawk.Move(beyond) end,
			Until = function() return HasLanded(Nighthawk) end,
			Sprang = { ["sky-over"] = 1, ["sky-entered"] = 0 }
		},
		{
			After = "it had landed on the cell",
			Act = function() Nighthawk.Move(Sky) end,
			Until = function() return HasLanded(Nighthawk) and Nighthawk.Location == Sky end,
			Sprang = { ["sky-over"] = 2, ["sky-entered"] = 0 }
		},
		{
			After = "a plane had flown over the cell",
			Act = function()
				Nighthawk.Destroy()
				local plane = Actor.Create("orca", true, {
					Owner = Red,
					CenterPosition = Map.CenterOfCell(before) + WVec.New(0, 0, Actor.CruiseAltitude("orca")),
					Facing = Angle.SouthEast
				})
				Trigger.OnRemovedFromWorld(plane, function() planeIsGone = true end)
				plane.Move(beyond)
				plane.Destroy()
			end,
			Until = function() return planeIsGone end,
			Sprang = { ["sky-over"] = 3, ["sky-entered"] = 0 }
		},
		{
			After = "a soldier had come to the next cell",
			Act = function() SkyWalker.Move(Sky + CVec.New(1, 0)) end,
			Until = function() return HasCome(SkyWalker, Sky + CVec.New(1, 0)) end,
			Sprang = { ["sky-over"] = 3, ["sky-entered"] = 0 }
		},
		{
			After = "he had come onto the cell",
			Act = function() SkyWalker.Move(Sky) end,
			Until = function() return HasCome(SkyWalker, Sky) end,
			Sprang = { ["sky-over"] = 4, ["sky-entered"] = 1 }
		}
	})
end

Watch("deck-entered")
DrivesOver = function()
	local beyond = BridgeCar.Location + CVec.New(14, 0)
	PlaySteps("drives-over", {
		{
			After = "the car had come to the other side",
			Act = function() BridgeCar.Move(beyond) end,
			Until = function() return HasCome(BridgeCar, beyond) end,
			Sprang = { ["deck-entered"] = 1 }
		}
	})
end

Watch("chosen-selected")
Selected = function()
	local yard = function() return Ally.GetActorsByType("gacnst")[1] end
	PlaySteps("selected", {
		{
			After = "the player had selected the vehicle",
			Act = function() Chosen.Select() end,
			Sprang = { ["chosen-selected"] = 1 }
		},
		{
			After = "it had become a yard, which was selected in its place",
			Act = function() Chosen.Deploy() end,
			Until = function() return yard() ~= nil end,
			Sprang = { ["chosen-selected"] = 1 }
		},
		{
			After = "the player had selected the yard",
			Act = function() yard().Select() end,
			Sprang = { ["chosen-selected"] = 2 }
		}
	})
end

Lines = CPos.New(112, -52)
Watch("row-crossed", "column-crossed")
CrossesLines = function()
	local beyondRow = Lines + CVec.New(-6, 2)
	local beyondBoth = Lines + CVec.New(3, 2)
	PlaySteps("crosses-lines", {
		{
			After = "he had crossed the row",
			Act = function() Walker.Move(beyondRow) end,
			Until = function() return HasCome(Walker, beyondRow) end,
			Sprang = { ["row-crossed"] = 1, ["column-crossed"] = 0 }
		},
		{
			After = "he had crossed the column",
			Act = function() Walker.Move(beyondBoth) end,
			Until = function() return HasCome(Walker, beyondBoth) end,
			Sprang = { ["row-crossed"] = 1, ["column-crossed"] = 1 }
		}
	})
end

Watch("prize-by-red", "prize-by-blue", "prize-spied", "prize-gone", "prize-by-foe", "prize-not-used-up", "captor-gone",
	"captor-not-used-up")
CaptorEnters = function()
	PlaySteps("captor-enters", {
		{
			After = "an engineer had captured the building",
			Act = function() Captor.Capture(Prize) end,
			Until = function() return Prize.Owner == Red end,
			Sprang = {
				["prize-by-red"] = 1, ["prize-by-blue"] = 0, ["prize-spied"] = 0, ["prize-gone"] = 1, ["prize-by-foe"] = 0,
				["prize-not-used-up"] = 1, ["captor-gone"] = 1, ["captor-not-used-up"] = 0
			}
		},
		{
			After = "it was destroyed",
			Act = function() Prize.Kill() end,
			Sprang = { ["prize-gone"] = 2, ["prize-by-foe"] = 0, ["prize-not-used-up"] = 2 }
		}
	})
end

Watch("secured-by-red", "secured-gone")
CaptorComesFirst = function()
	PlaySteps("captor-comes-first", {
		{
			After = "an engineer had captured the building",
			Act = function() SecuredsCaptor.Capture(Secured) end,
			Until = function() return Secured.Owner == Red end,
			Sprang = { ["secured-by-red"] = 1, ["secured-gone"] = 0 }
		}
	})
end

Watch("vault-by-red", "vault-by-blue", "vault-spied", "vault-gone", "vault-not-used-up", "thief-gone",
	"thief-not-used-up")
SpyEnters = function()
	PlaySteps("spy-enters", {
		{
			After = "a spy had got into the building",
			Act = function() Thief.Infiltrate(Vault) end,
			Until = function() return Thief.IsDead end,
			Sprang = {
				["vault-by-red"] = 1, ["vault-by-blue"] = 0, ["vault-spied"] = 1, ["vault-gone"] = 0, ["thief-gone"] = 1,
				["thief-not-used-up"] = 0
			}
		},
		{
			After = "it was destroyed",
			Act = function() Vault.Kill() end,
			Sprang = { ["vault-gone"] = 1, ["vault-not-used-up"] = 1 }
		}
	})
end

Watch("nest-by-red", "nest-by-blue", "nest-spied")
OccupantEnters = function()
	PlaySteps("occupant-enters", {
		{
			After = "a soldier had gone into the bunker",
			Act = function() Lodger.EnterTransport(Nest) end,
			Until = function() return Nest.HasPassengers end,
			Sprang = { ["nest-by-red"] = 1, ["nest-by-blue"] = 0, ["nest-spied"] = 0 }
		}
	})
end

Watch("struck-by-friend", "struck-by-red", "struck-by-foe", "struck-at-all", "struck-to-a-quarter")
TellsHitsApart = function()
	local whole = Struck.MaxHealth
	PlaySteps("tells-hits-apart", {
		{
			After = "a friend had hit it",
			Act = function() FriendsShooter.Attack(Struck, false, true) end,
			Until = function() return Struck.Health < whole end,
			Sprang = {
				["struck-by-friend"] = 1, ["struck-by-red"] = 0, ["struck-by-foe"] = 0, ["struck-at-all"] = 1,
				["struck-to-a-quarter"] = 0
			}
		},
		{
			After = "an enemy had hit it and left it a quarter of its health",
			Act = function() RedShooter.Attack(Struck, false, true) end,
			Until = function() return Struck.Health == whole / 4 end,
			Sprang = {
				["struck-by-friend"] = 1, ["struck-by-red"] = 1, ["struck-by-foe"] = 1, ["struck-at-all"] = 2,
				["struck-to-a-quarter"] = 1
			}
		},
		{
			After = "it was whole again",
			Act = function() Struck.Health = whole end,
			Sprang = {
				["struck-by-friend"] = 1, ["struck-by-red"] = 1, ["struck-by-foe"] = 1, ["struck-at-all"] = 2,
				["struck-to-a-quarter"] = 1
			}
		},
		{
			After = "it had hurt itself",
			Act = function() Hurt(Struck) end,
			Sprang = {
				["struck-by-friend"] = 1, ["struck-by-red"] = 1, ["struck-by-foe"] = 1, ["struck-at-all"] = 3,
				["struck-to-a-quarter"] = 1
			}
		}
	})
end

-- The car becomes the house's whose soldier hits it, before any trigger has looked at the hit.
Watch("turncoat-by-foe")
JudgedAsItWas = function()
	Trigger.OnDamaged(Turncoat, function(_, attacker) Turncoat.Owner = attacker.Owner end)
	PlaySteps("judged-as-it-was", {
		{
			After = "an enemy's hit had won it over",
			Act = function() RedMarksman.Attack(Turncoat, false, true) end,
			Until = function() return Turncoat.Owner == Red end,
			Sprang = { ["turncoat-by-foe"] = 1 }
		},
		{
			After = "its first house had won it back in the same way",
			Act = function() BlueMarksman.Attack(Turncoat, false, true) end,
			Until = function() return Turncoat.Owner == Blue end,
			Sprang = { ["turncoat-by-foe"] = 2 }
		}
	})
end

-- In the original the psychic takes it over with a shot that does no harm (D-228).
Watch("seized-by-red", "seized-by-foe", "seized-hurt")
SeizedAsAttacked = function()
	PlaySteps("seized-as-attacked", {
		{
			After = "a psychic had taken it over",
			Act = function() Seizer.Attack(Seized, true, true) end,
			Until = function() return Seized.Owner == Red end,
			Sprang = { ["seized-by-red"] = 1, ["seized-by-foe"] = 1, ["seized-hurt"] = 0 }
		}
	})
end

Watch("slain-gone", "slain-by-foe", "slain-not-used-up", "suicide-gone", "suicide-by-foe", "suicide-not-used-up",
	"sold-gone", "sold-by-foe", "sold-not-used-up", "vanished-gone", "vanished-by-foe", "vanished-not-used-up")
TellsEndsApart = function()
	PlaySteps("tells-ends-apart", {
		{
			After = "an enemy had killed one",
			Act = function() Slayer.Attack(Slain, false, true) end,
			Until = function() return Slain.IsDead end,
			Sprang = { ["slain-gone"] = 1, ["slain-by-foe"] = 1, ["slain-not-used-up"] = 1 }
		},
		{
			After = "one had killed himself",
			Act = function() Suicide.Kill() end,
			Sprang = { ["suicide-gone"] = 1, ["suicide-by-foe"] = 0, ["suicide-not-used-up"] = 1 }
		},
		{
			After = "a building was sold",
			Act = function() Sold.Sell() end,
			Until = function() return not Sold.IsInWorld end,
			Sprang = { ["sold-gone"] = 1, ["sold-by-foe"] = 0, ["sold-not-used-up"] = 1 }
		},
		{
			After = "one had vanished",
			Act = function() Vanished.Destroy() end,
			Until = function() return not Vanished.IsInWorld end,
			Sprang = { ["vanished-gone"] = 0, ["vanished-by-foe"] = 0, ["vanished-not-used-up"] = 0 }
		}
	})
end

Watch("controlled-gone", "controlled-by-foe", "controlled-not-used-up")
IsControlled = function()
	local function Becomes(after, act, owner, losses)
		return {
			After = after,
			Act = act,
			Until = function() return Controlled.Owner == owner end,
			Sprang = { ["controlled-gone"] = losses, ["controlled-by-foe"] = 0, ["controlled-not-used-up"] = losses }
		}
	end

	local function Take() Controller.Attack(Controlled, true, true) end
	PlaySteps("controlled", {
		Becomes("a controller had taken it over", Take, Red, 1),
		Becomes("a trigger had given it to a third house", function() Mission.Force("controlled-given") end,
			Player.GetPlayer("Keeper"), 1),
		Becomes("another had given all of that house's back", function() Mission.Force("keeper-gives-all") end, Red, 1),
		Becomes("the controller had let go of it for another", function() Controller.Attack(Decoy, true, true) end, Blue, 1),
		Becomes("he had taken it over again", Take, Red, 2),
		Becomes("he had died", function() Controller.Kill() end, Blue, 2)
	})
end

GivenAsTaken = function()
	local dominant = Player.GetPlayer("Dominant")
	local place = TakersTower.Location + CVec.New(3, 0)
	local car = Actor.Create("taxi", true, { Owner = Player.GetPlayer("Giver"), Location = place })
	local wasGiven = false
	PlaySteps("given-as-taken", {
		{ After = "the tower had come to work" },
		{
			After = "it had taken the car over",
			Act = function()
				TakersTower.Attack(car, false, true)

				-- The map names the plant before the tower, so in the tick in which the tower fires the plant comes first.
				Trigger.OnIdle(TakersPlant, function()
					Trigger.Clear(TakersPlant, "OnIdle")
					Mission.Force("giver-gives-all")
				end)
			end,
			Until = function()
				wasGiven = wasGiven or car.Owner == Dim
				return car.Owner == dominant
			end,
			Holds = function() return not wasGiven end
		},
		{
			After = "the tower had fallen",
			Act = function() TakersTower.Kill() end,
			Until = function() return car.Owner == Dim end
		}
	})
end

-- The map names the car before the tower, so of the two it comes first in the tick in which both act.
Watch("camper-gone")
TakenAsItDeploys = function()
	PlaySteps("taken-as-it-deploys", {
		{ After = "the tower had come to work" },
		{
			After = "the car had become a plant as the tower took it over",
			Act = function()
				CampersTower.Attack(Camper, false, true)
				Camper.Deploy()
			end,
			Until = function() return #Friend.GetActorsByType("gapowr") == 1 end,
			Sprang = { ["camper-gone"] = 0 }
		}
	})
end

Watch("taxi-gone")
IsControlledInTeam = function()
	local taken, left
	PlaySteps("controlled-in-team", {
		{
			After = "a team of two had come",
			Act = function() Mission.Force("taxis-come") end,
			Until = function()
				local team = Utils.Where(Blue.GetActorsByType("taxi"), function(taxi)
					return (taxi.Location - Mission.Waypoint(36)).Length <= 3
				end)
				taken, left = team[1], team[2]
				return #team == 2
			end
		},
		{
			After = "a controller had taken one of them over",
			Act = function() TaxisController.Attack(taken, true, true) end,
			Until = function() return taken.Owner == Red end,
			Sprang = { ["taxi-gone"] = 1 }
		},
		{
			After = "that one was destroyed",
			Act = function() taken.Kill() end,
			Sprang = { ["taxi-gone"] = 1 }
		},
		{
			After = "the other was destroyed",
			Act = function() left.Kill() end,
			Sprang = { ["taxi-gone"] = 2 }
		}
	})
end

Watch("yard-gone", "yard-by-red")
IsCapturedInTeam = function()
	local yard
	PlaySteps("captured-in-team", {
		{
			After = "a team had come and settled",
			Act = function() Mission.Force("settlers-come") end,
			Until = function()
				yard = Strider.GetActorsByType("gacnst")[1]
				return yard ~= nil
			end,
			Sprang = { ["yard-gone"] = 0, ["yard-by-red"] = 0 }
		},
		{
			After = "an engineer had captured the yard",
			Act = function() YardsCaptor.Capture(yard) end,
			Until = function() return yard.Owner == Red end,
			Sprang = { ["yard-gone"] = 1, ["yard-by-red"] = 1 }
		},
		{
			After = "it was destroyed",
			Act = function() yard.Kill() end,
			Sprang = { ["yard-gone"] = 1 }
		}
	})
end

Watch("taken-rider-gone")
IsTakenWithRider = function()
	PlaySteps("taken-with-rider", {
		{
			After = "a soldier had got into a car",
			Act = function() TakenRider.EnterTransport(TakenCar) end,
			Until = function() return TakenCar.HasPassengers end,
			Sprang = { ["taken-rider-gone"] = 0 }
		},
		{
			After = "a controller had taken it over",
			Act = function() TakenCarsController.Attack(TakenCar, true, true) end,
			Until = function() return TakenCar.Owner == Red and TakenRider.Owner == Red end,
			Sprang = { ["taken-rider-gone"] = 1 }
		},
		{
			After = "the controller had died",
			Act = function() TakenCarsController.Kill() end,
			Until = function() return TakenCar.Owner == Blue and TakenRider.Owner == Blue end,
			Sprang = { ["taken-rider-gone"] = 1 }
		}
	})
end

IsGivenWithRider = function()
	local keeper = Player.GetPlayer("Keeper")
	PlaySteps("given-with-rider", {
		{
			After = "a controller had taken a soldier over",
			Act = function() GivenRidersController.Attack(GivenRider, true, true) end,
			Until = function() return GivenRider.Owner == Red end
		},
		{
			After = "he had got into a car of the controller's house",
			Act = function() GivenRider.EnterTransport(GivenCar) end,
			Until = function() return GivenCar.HasPassengers end
		},
		{
			After = "a trigger had given that to a third house",
			Act = function() Mission.Force("car-given") end,
			Until = function() return GivenCar.Owner == keeper and GivenRider.Owner == keeper end
		},
		{
			After = "the controller had died",
			Act = function() GivenRidersController.Kill() end,
			Until = function() return GivenRider.Owner == Blue end,
			Holds = function() return GivenCar.Owner == keeper end
		}
	})
end

-- The first team is of a house that sees the building from the start. The player's map has gone dark by then, so the
-- trigger that sends their team shows them the building first.
Watch("raider-gone", "own-raider-gone")
VanishesOnTheWay = function()
	local raiders, ownRaiders
	PlaySteps("vanishes-on-the-way", {
		{
			After = "a team of two engineers had come",
			Act = function() Mission.Force("raiders-come") end,
			Until = function()
				raiders = Strider.GetActorsByType("engineer")
				return #raiders == 2
			end,
			Sprang = { ["raider-gone"] = 0 }
		},
		{
			After = "one had captured the building",
			Until = function()
				return Raided.Owner == Strider and Utils.All(raiders, function(raider) return raider.IsDead end)
			end,
			Sprang = { ["raider-gone"] = 1 }
		},
		{
			After = "a team of the player's own of two engineers had come",
			Act = function() Mission.Force("own-raiders-come") end,
			Until = function()
				ownRaiders = Tester.GetActorsByType("engineer")
				return #ownRaiders == 2
			end,
			Sprang = { ["own-raider-gone"] = 0 }
		},
		{
			After = "one of those had captured the building from the first team's house",
			Until = function()
				return Raided.Owner == Tester and Utils.All(ownRaiders, function(raider) return raider.IsDead end)
			end,
			Sprang = { ["own-raider-gone"] = 1 }
		}
	})
end

Watch("dominated-gone", "reds-puppet-gone", "dominants-puppet-gone")
IsDominated = function()
	local order, cell = "PsychicDominatorPowerInfoOrder", CPos.New(34, 2)
	PlaySteps("dominated", {
		{
			After = "a controller each had taken two over, and the dominator had charged",
			Act = function()
				RedsPuppeteer.Attack(RedsPuppet, true, true)
				DominantsPuppeteer.Attack(DominantsPuppet, true, true)
			end,
			Until = function()
				return RedsPuppet.Owner == Red and DominantsPuppet.Owner == Dominant and Dominant.IsSupportPowerReady(order)
			end,
			Sprang = { ["dominated-gone"] = 0, ["reds-puppet-gone"] = 1, ["dominants-puppet-gone"] = 1 }
		},
		{
			After = "the dominator had taken all three",
			Act = function() Dominant.OrderSupportPower(order, cell) end,
			Until = function() return Dominated.Owner == Dominant and RedsPuppet.Owner == Dominant end,
			Sprang = { ["dominated-gone"] = 1, ["reds-puppet-gone"] = 2, ["dominants-puppet-gone"] = 1 },
			Holds = function() return DominantsPuppet.Owner == Dominant end
		}
	})
end

Watch("rider-gone")
RidesAway = function()
	PlaySteps("rides-away", {
		{
			After = "he had got into the car",
			Act = function() Rider.EnterTransport(Ride) end,
			Until = function() return Ride.HasPassengers end,
			Sprang = { ["rider-gone"] = 0 }
		},
		{
			After = "both had vanished",
			Act = function() Ride.Destroy() end,
			Until = function() return Rider.IsDead end,
			Sprang = { ["rider-gone"] = 0 }
		}
	})
end

Watch("guards-gone", "pair-hurt")
SpringsForAll = function()
	PlaySteps("springs-for-all", {
		{
			After = "one of three had vanished and one had died",
			Act = function()
				GuardC.Destroy()
				GuardA.Kill()
			end,
			Until = function() return not GuardC.IsInWorld end,
			Sprang = { ["guards-gone"] = 0 }
		},
		{
			After = "the last of them had died",
			Act = function() GuardB.Kill() end,
			Sprang = { ["guards-gone"] = 1 }
		},
		{
			After = "one of two was hurt",
			Act = function() Hurt(PairA) end,
			Sprang = { ["pair-hurt"] = 0 }
		},
		{
			After = "the same was hurt again",
			Act = function() Hurt(PairA) end,
			Sprang = { ["pair-hurt"] = 0 }
		},
		{
			After = "the other was hurt",
			Act = function() Hurt(PairB) end,
			Sprang = { ["pair-hurt"] = 1 },
			Holds = function() return PairA.Owner == Friend and PairB.Owner == Friend end
		},
		{
			After = "both were hurt once more",
			Act = function()
				Hurt(PairA)
				Hurt(PairB)
			end,
			Sprang = { ["pair-hurt"] = 1 }
		}
	})
end

Watch("single-hurt")
SpringsOnce = function()
	PlaySteps("springs-once", {
		{
			After = "it was hurt",
			Act = function() Hurt(Single) end,
			Sprang = { ["single-hurt"] = 1 }
		},
		{
			After = "it was hurt again",
			Act = function() Hurt(Single) end,
			Sprang = { ["single-hurt"] = 1 }
		}
	})
end

Watch("rutted")
SpringsOnceMore = function()
	local start, cell = RutWalker.Location, RutWalker.Location + CVec.New(3, 0)
	local function Comes(after, times)
		return {
			After = after,
			Act = function()
				RutWalker.Move(cell)
				RutWalker.Move(start)
			end,
			Until = function() return HasCome(RutWalker, start) end,
			Sprang = { ["rutted"] = times }
		}
	end

	PlaySteps("springs-once-more", {
		Comes("a soldier had come over the cell", 1),
		Comes("he had come again", 1),
		{
			After = "a team had come that carries the tag",
			Act = function() Mission.Force("ruts-come") end,
			Sprang = { ["rutted"] = 1 }
		},
		Comes("he had come once more", 2)
	})
end

Watch("mover-gone", "blues-yard-built", "blues-refinery-built", "blues-miner-built")
GoesWithTheForm = function()
	PlaySteps("goes-with-the-form", {
		{
			After = "the vehicle had become a yard",
			Act = function() Mover.Deploy() end,
			Until = function() return #Blue.GetActorsByType("gacnst") == 1 end,
			Sprang = { ["mover-gone"] = 0, ["blues-yard-built"] = 1 }
		},
		{
			After = "the yard was destroyed",
			Act = function() Blue.GetActorsByType("gacnst")[1].Kill() end,
			Sprang = { ["mover-gone"] = 1, ["blues-yard-built"] = 1 }
		},
		{
			After = "a slave miner had become a refinery",
			Act = function() BlueMiner.Deploy() end,
			Until = function() return not BlueMiner.IsInWorld and #Blue.GetActorsByType("yarefn") == 2 end,
			Sprang = { ["blues-refinery-built"] = 1, ["blues-miner-built"] = 0 }
		},
		{
			After = "the refinery that stood from the start had become a slave miner",
			Act = function() BlueRefinery.Deploy() end,
			Until = function() return not BlueRefinery.IsInWorld and #Blue.GetActorsByType("smin") == 1 end,
			Sprang = { ["blues-refinery-built"] = 1, ["blues-miner-built"] = 0 }
		}
	})
end

Chain = CPos.New(82, -37)
Watch("chain-first", "chain-second", "chain-third")
OneAfterTheOther = function()
	local away = ChainRunner.Location
	local comeBack = function()
		ChainRunner.Move(away)
		ChainRunner.Move(Chain)
	end
	local hasCome = function() return HasCome(ChainRunner, Chain) end
	PlaySteps("one-after-the-other", {
		{
			After = "a soldier came onto the cell",
			Act = function() ChainRunner.Move(Chain) end,
			Until = hasCome,
			Sprang = { ["chain-first"] = 1, ["chain-second"] = 0, ["chain-third"] = 0 }
		},
		{
			After = "he came again",
			Act = comeBack,
			Until = hasCome,
			Sprang = { ["chain-first"] = 1, ["chain-second"] = 1, ["chain-third"] = 0 }
		},
		{
			After = "he came a third time",
			Act = comeBack,
			Until = hasCome,
			Sprang = { ["chain-first"] = 1, ["chain-second"] = 1, ["chain-third"] = 1 }
		}
	})
end

-- The clock of the trigger that goes with the forced one would have run out by the end of this.
CoupleIsDue = DateTime.Seconds(13)
Watch("ended-clock", "asleep-clock", "couple-forced", "couple-left")
ActsOnTriggers = function()
	PlaySteps("acts-on-triggers", {
		{
			After = "one had sprung that is disabled",
			Act = function() Mission.Force("forces-another") end,
			Sprang = { ["asleep-clock"] = 1 }
		},
		{
			After = "one had sprung that takes the other of its tag with it, and one was taken out and enabled",
			Act = function()
				Mission.Force("couple-forced")
				Mission.Force("ends-another")
			end,
			Until = function() return DateTime.GameTime > CoupleIsDue end,
			Sprang = { ["couple-forced"] = 1, ["couple-left"] = 0, ["ended-clock"] = 0, ["asleep-clock"] = 1 }
		}
	})
end

Watch("dim-low", "dim-full")
LowPower = function()
	local feeds = function() return IsSpringing("dim-full") and not IsSpringing("dim-low") end
	local second
	PlaySteps("low-power", {
		{
			After = "the plant made just what the barracks use",
			Sprang = { ["dim-low"] = 0 },
			Holds = feeds
		},
		{
			After = "there was more to feed",
			Act = function() second = Actor.Create("nahand", true, { Owner = Dim, Location = CPos.New(97, -35) }) end,
			Until = function() return Dim.PowerDrained > Dim.PowerProvided end,
			Holds = function() return IsSpringing("dim-low") and not IsSpringing("dim-full") end
		},
		{
			After = "there was no more than before",
			Act = function() second.Kill() end,
			Holds = feeds
		}
	})
end

Watch("poor-short")
Credits = function()
	local isShort = function() return IsSpringing("poor-short") end
	local hasEnough = function() return not IsSpringing("poor-short") end
	PlaySteps("credits", {
		{
			After = "the house had nothing",
			Holds = isShort
		},
		{
			After = "it had just enough",
			Act = function() Poor.Cash = 500 end,
			Holds = hasEnough
		},
		{
			After = "it had spent a credit",
			Act = function() Poor.Cash = 499 end,
			Holds = isShort
		},
		{
			After = "it had a part of them in store",
			Act = function()
				Poor.Cash = 300
				Poor.Resources = 200
			end,
			Holds = hasEnough
		},
		{
			After = "there was less in store",
			Act = function() Poor.Resources = 199 end,
			Holds = isShort
		}
	})
end

Watch("idle-sits")
Factories = function()
	local sits = function() return IsSpringing("idle-sits") end
	local others
	PlaySteps("factories", {
		{
			After = "the mission had begun",
			Sprang = { ["idle-sits"] = 0 }
		},
		{
			After = "the house had lost its barracks and had a power plant left",
			Act = function() IdleBarracks.Kill() end,
			Holds = sits
		},
		{
			After = "another house had put some up",
			Act = function() others = Actor.Create("gapile", true, { Owner = Red, Location = CPos.New(120, -35) }) end,
			Holds = sits
		},
		{
			After = "it was given those",
			Act = function() others.Owner = Idle end,
			Until = function() return others.Owner == Idle end,
			Holds = function() return not sits() end
		},
		{
			After = "they were taken back",
			Act = function() others.Owner = Red end,
			Until = function() return others.Owner == Red end,
			Holds = sits
		}
	})
end

Watch("losing-units", "losing-buildings", "nobodys-buildings", "held-gone", "holder-gone")
Losses = function()
	PlaySteps("losses", {
		{
			After = "the house had killed a soldier, destroyed a plant and given a car and a plant away",
			Act = function()
				OwnSoldier.Kill()
				OwnPlant.Kill()
				GivenTaxi.Owner = Red
				GivenPlant.Owner = Red
			end,
			Until = function() return GivenTaxi.Owner == Red and GivenPlant.Owner == Red end,
			Sprang = { ["losing-units"] = 0, ["losing-buildings"] = 0 }
		},
		{
			After = "an enemy had destroyed one of each",
			Act = function()
				SoldiersFirstFoe.Attack(FirstSoldier, false, true)
				PlantsFirstFoe.Attack(FirstPlant, false, true)
			end,
			Until = function() return FirstSoldier.IsDead and FirstPlant.IsDead end,
			Sprang = { ["losing-units"] = 0, ["losing-buildings"] = 0 }
		},
		{
			After = "it had taken over the mind of a second soldier",
			Act = function() SoldiersController.Attack(SecondSoldier, true, true) end,
			Until = function() return SecondSoldier.Owner == Red end,
			Sprang = { ["losing-buildings"] = 0 },
			Holds = function() return IsSpringing("losing-units") end
		},
		{
			After = "a soldier of the house had moved into a bunker of nobody's",
			Act = function() BunkersHolder.Garrison(HeldBunker) end,
			Until = function() return HeldBunker.Owner == Player.GetPlayer("Losing") end,
			Sprang = { ["losing-buildings"] = 0, ["nobodys-buildings"] = 0, ["held-gone"] = 0, ["holder-gone"] = 0 }
		},
		{
			After = "the enemy had captured that",
			Act = function() BunkersCaptor.Capture(HeldBunker) end,
			Until = function() return HeldBunker.Owner == Red end,
			Sprang = { ["losing-buildings"] = 0, ["nobodys-buildings"] = 0, ["held-gone"] = 0, ["holder-gone"] = 1 }
		},
		{
			After = "it had captured a second plant",
			Act = function() PlantsCaptor.Capture(SecondPlant) end,
			Until = function() return SecondPlant.Owner == Red end,
			Holds = function() return IsSpringing("losing-units") and IsSpringing("losing-buildings") end
		}
	})
end

Watch("fading-all", "fading-units", "fading-on-land", "fading-at-sea", "fading-buildings")
NoneLeft = function()
	PlaySteps("none-left", {
		{
			After = "the house had lost its last soldier",
			Act = function() LastSoldier.Kill() end,
			Sprang = {
				["fading-all"] = 0, ["fading-units"] = 0, ["fading-on-land"] = 0, ["fading-at-sea"] = 0, ["fading-buildings"] = 0
			}
		},
		{
			After = "it had lost its last vehicle",
			Act = function() LastTaxi.Kill() end,
			Sprang = { ["fading-all"] = 0, ["fading-units"] = 0, ["fading-at-sea"] = 0, ["fading-buildings"] = 0 },
			Holds = function() return IsSpringing("fading-on-land") end
		},
		{
			After = "it had lost its last ship",
			Act = function() LastShip.Kill() end,
			Sprang = { ["fading-all"] = 0, ["fading-buildings"] = 0 },
			Holds = function() return IsSpringing("fading-at-sea") and IsSpringing("fading-units") end
		},
		{
			After = "it had lost its last building and had a plane left",
			Act = function() LastPlant.Kill() end,
			Holds = function()
				return IsSpringing("fading-buildings") and IsSpringing("fading-all") and not LastPlane.IsDead
			end
		}
	})
end

Watch("lab-there", "lab-missing", "two-limousines", "no-truck")
Types = function()
	PlaySteps("types", {
		{
			After = "another house had the building, and there was one limousine and one truck",
			Sprang = { ["lab-there"] = 0, ["two-limousines"] = 0, ["no-truck"] = 0 },
			Holds = function() return IsSpringing("lab-missing") end
		},
		{
			After = "the house had got it, a second limousine had come, and the truck had gone",
			Act = function()
				RedsLab.Owner = Builder
				Actor.Create("limo", true, { Owner = Blue, Location = CPos.New(178, -42) })
				OnlyTruck.Destroy()
			end,
			Until = function() return RedsLab.Owner == Builder and not OnlyTruck.IsInWorld end,
			Holds = function()
				return IsSpringing("lab-there") and not IsSpringing("lab-missing") and IsSpringing("two-limousines")
					and IsSpringing("no-truck")
			end
		}
	})
end

Watch("plant-built", "barracks-built", "reds-plant-built")
Built = function()
	local site = CPos.New(38, -25)
	local offTheEdge = CPos.New(20, -40)
	local finished = { }
	local function onFinished(building) finished[#finished + 1] = building end
	local hasRoom, refusals
	PlaySteps("built", {
		{
			After = "a trigger had put up a plant",
			Act = function() Mission.Force("puts-up") end,
			Until = function() return #Builder.GetActorsByType("gapowr") == 1 end,
			Sprang = { ["plant-built"] = 0 },
			Holds = function() return Builder.GetActorsByType("gapowr")[1].Location == Mission.Waypoint(20) end
		},
		{
			After = "the house's yard had one ready",
			Act = function()
				Builder.Cash = 5000
				Builder.Build({ "gapowr" })
			end,
			Until = function() return Builder.IsBuildingReady("gapowr") end,
			Sprang = { ["plant-built"] = 0 }
		},
		{
			After = "it had placed it",
			Act = function() Builder.PlaceBuilding("gapowr", site) end,
			Until = function() return #Builder.GetActorsByType("gapowr") == 2 end,
			Sprang = { ["plant-built"] = 1, ["barracks-built"] = 0, ["reds-plant-built"] = 0 }
		},
		{
			After = "a script had the house finish one where its yard stands",
			Act = function() hasRoom = Mission.Build("gapowr", Builder, BuildersYard.Location, onFinished) end,
			Until = function() return #finished == 1 end,
			Sprang = { ["plant-built"] = 2, ["barracks-built"] = 0, ["reds-plant-built"] = 0 },
			Holds = function()
				return hasRoom and finished[1].Owner == Builder and finished[1].Location ~= BuildersYard.Location
			end
		},
		{
			After = "it had the house finish two at once where the yard stands",
			Act = function()
				Mission.Build("gapowr", Builder, BuildersYard.Location, onFinished)
				Mission.Build("gapowr", Builder, BuildersYard.Location, onFinished)
			end,
			Until = function() return #finished == 3 end,
			Sprang = { ["plant-built"] = 4 },
			Holds = function() return finished[2].Location ~= finished[3].Location end
		},
		{
			After = "it had looked for room for another far off the map, and asked for a soldier, for nothing and for nobody's",
			Act = function()
				hasRoom = Mission.Build("gapowr", Builder, CPos.New(-500, -500), onFinished)
				refusals = {
					select(2, pcall(Mission.Build, "e1", Builder, site)),
					select(2, pcall(Mission.Build, nil, Builder, site)),
					select(2, pcall(Mission.Build, "gapowr", nil, site))
				}
			end,
			Sprang = { ["plant-built"] = 4 },
			Holds = function()
				return not hasRoom and #finished == 3 and #Builder.GetActorsByType("gapowr") == 5
					and tostring(refusals[1]):find("is no building", 1, true) ~= nil
					and tostring(refusals[2]):find("nil is no building", 1, true) ~= nil
					and tostring(refusals[3]):find("Nobody to finish", 1, true) ~= nil
			end
		},
		{
			After = "it had the house finish one off the edge of the map, on the nearest ground more than ten cells away",
			Act = function() hasRoom = Mission.Build("gapowr", Builder, offTheEdge, onFinished) end,
			Until = function() return #finished == 4 end,
			Sprang = { ["plant-built"] = 5 },
			Holds = function()
				local away = finished[4].Location - offTheEdge
				return hasRoom and away.X * away.X + away.Y * away.Y > 10 * 10
			end
		}
	})
end

Taken = function()
	local yard = BuildersYard.Location
	local besideYard = yard + CVec.New(-1, -1)
	local soldier
	PlaySteps("taken", {
		{
			After = "the mission had begun",
			Holds = function()
				return Mission.IsTaken(yard) and Mission.IsTaken(yard + CVec.New(2, 2)) and not Mission.IsTaken(besideYard)
					and not Mission.IsTaken(CPos.New(-500, -500))
			end
		},
		{
			After = "a soldier had come to the cell beside the yard",
			Act = function()
				soldier = Actor.Create("e1", true, { Owner = Player.GetPlayer("Neutral"), Location = besideYard })
			end,
			Holds = function() return Mission.IsTaken(besideYard) end
		},
		{
			After = "he had gone",
			Act = function() soldier.Destroy() end,
			Holds = function() return not Mission.IsTaken(besideYard) end
		}
	})
end

Watch("bridge-one-fell", "bridge-two-fell")
BridgeFalls = function()
	PlaySteps("bridge-falls", {
		{
			After = "one of two bridges had fallen",
			Act = function() BridgeOne.Kill() end,
			Sprang = { ["bridge-one-fell"] = 1, ["bridge-two-fell"] = 0 }
		}
	})
end

CratePays = 700
Crate = function()
	local cell, aside = Mission.Waypoint(30), Mission.Waypoint(30) + CVec.New(0, 3)
	local before = Red.Cash
	local findCrates = function(type)
		return Map.ActorsInCircle(Map.CenterOfCell(cell), WDist.New(512), function(a) return a.Type == type end)
	end
	PlaySteps("crate", {
		{
			After = "a trigger had put one down",
			Act = function() Mission.Force("crate-comes") end,
			Until = function() return #findCrates("crate.money") == 1 end,
			Holds = function() return Red.Cash == before end
		},
		{
			After = "a soldier had come to it",
			Act = function() Finder.Move(cell) end,
			Until = function() return HasCome(Finder, cell) end,
			Holds = function() return Red.Cash == before + CratePays and #findCrates("crate.money") == 0 end
		},
		{
			After = "he had made room",
			Act = function() Finder.Move(aside) end,
			Until = function() return HasCome(Finder, aside) end
		},
		{
			After = "a trigger had put one with a unit there",
			Act = function() Mission.Force("unit-crate-comes") end,
			Until = function() return #findCrates("crate.unit") == 1 end,
			Holds = function() return #Red.GetActorsByType("sref") == 0 end
		},
		{
			After = "he had come to that",
			Act = function() Finder.Move(cell) end,
			Until = function() return HasCome(Finder, cell) end,
			Holds = function()
				return #Red.GetActorsByType("sref") == 1 and #findCrates("crate.unit") == 0
					and Red.Cash == before + CratePays
			end
		}
	})
end

BlastHurts = 100
Blast = function()
	local whole = InTheBlast.MaxHealth
	PlaySteps("blast", {
		{
			After = "it had gone off",
			Act = function() Mission.Force("blast-goes-off") end,
			Holds = function() return InTheBlast.Health == whole - BlastHurts and BesideTheBlast.Health == whole end
		}
	})
end

Watch("gifts-gone")
GivesCarriers = function()
	PlaySteps("gives-carriers", {
		{
			After = "the trigger had sprung",
			Act = function() Mission.Force("gifts-given") end,
			Sprang = { ["gifts-gone"] = 0 },
			Holds = function() return GiftA.Owner == Friend and GiftB.Owner == Friend end
		}
	})
end

Watch("doomed-gone")
DestroysCarriers = function()
	PlaySteps("destroys-carriers", {
		{
			After = "the trigger had sprung",
			Act = function() Mission.Force("doomed-die") end,
			Sprang = { ["doomed-gone"] = 4 },
			Holds = function()
				return DoomedA.IsDead and DoomedB.IsDead and DoomedLamp.IsDead and DoomedPlant.IsDead
					and Witness.Health < Witness.MaxHealth
			end
		}
	})
end

Watch("for-sale-gone")
SellsCarrier = function()
	PlaySteps("sells-carrier", {
		{
			After = "it was sold",
			Act = function() Mission.Force("for-sale-sells") end,
			Until = function() return not ForSale.IsInWorld end,
			Sprang = { ["for-sale-gone"] = 1 }
		}
	})
end

EmptiesCarrier = function()
	Shelter.LoadPassenger(Actor.Create("e2", false, { Owner = Red }))
	Shelter.LoadPassenger(Actor.Create("e2", false, { Owner = Red }))
	local findSoldiers = function()
		return Map.ActorsInCircle(Shelter.CenterPosition, WDist.FromCells(4), function(a) return a.Type == "e2" end)
	end
	PlaySteps("empties-carrier", {
		{
			After = "two had gone in",
			Holds = function() return Shelter.PassengerCount == 2 and #findSoldiers() == 0 end
		},
		{
			After = "they were put out",
			Act = function() Mission.Force("shelter-empties") end,
			Until = function() return not Shelter.HasPassengers end,
			Holds = function() return #findSoldiers() == 2 end
		}
	})
end

WakesCarriers = function()
	local whole = SleepersTarget.MaxHealth
	local patience = DateTime.Seconds(5)
	PlaySteps("wakes-carriers", {
		{
			After = "they had let their enemies be for a while",
			Until = function() return DateTime.GameTime > patience end,
			Holds = function() return SleepersTarget.Health == whole and PeacefulTarget.Health == whole end
		},
		{
			After = "they had fired",
			Act = function() Mission.Force("sleepers-wake") end,
			Until = function() return SleepersTarget.Health < whole and PeacefulTarget.Health < whole end
		}
	})
end

Watch("near-seen", "far-seen", "island-seen", "late-seen")
Discovery = function()
	PlaySteps("discovery", {
		{
			After = "a while",
			Until = function() return DateTime.GameTime > DateTime.Seconds(2) end,
			Sprang = { ["near-seen"] = 0, ["far-seen"] = 0, ["island-seen"] = 0 }
		},
		{
			After = "a trigger had shown what is around the waypoint",
			Act = function() Mission.Force("reveal-around") end,
			Sprang = { ["near-seen"] = 1, ["far-seen"] = 0, ["island-seen"] = 0 }
		},
		{
			After = "one had shown the land that it lies on",
			Act = function() Mission.Force("reveal-zone") end,
			Sprang = { ["near-seen"] = 1, ["far-seen"] = 1, ["island-seen"] = 0 }
		},
		{
			After = "one had shown the whole map",
			Act = function() Mission.Force("reveal-map") end,
			Sprang = { ["near-seen"] = 1, ["far-seen"] = 1, ["island-seen"] = 1 }
		},
		{
			After = "all had gone dark",
			Act = function() Mission.Force("reshroud") end
		},
		{
			After = "a team had come in the dark",
			Act = function() Mission.Force("late-comes") end,
			Sprang = { ["late-seen"] = 0 }
		},
		{
			After = "the first had shown its place again",
			Act = function() Mission.Force("reveal-around") end,
			Sprang = { ["near-seen"] = 1, ["far-seen"] = 1, ["island-seen"] = 1, ["late-seen"] = 1 }
		}
	})
end

-- The upper left of the bounds 30, 70, 10, 20, which holds the second waypoint and neither row nor column of the first.
NarrowViewsCorner = WPos.New(30 * 1448, 70 * 724, 0)

-- The ten cells between the two waypoints take the view forty ticks at the trigger's speed, or one more: it stands on a
-- whole pixel, a little off the cell's middle.
GlideTicks = 40
ViewsCell = function(cell)
	local off = Camera.Position - Map.CenterOfCell(cell)
	return math.abs(off.X) < 100 and math.abs(off.Y) < 100
end

MovesCamera = function()
	local began, ended
	PlaySteps("camera", {
		{
			After = "the mission had begun",
			Holds = function() return ViewsCell(Mission.Waypoint(33)) end
		},
		{
			After = "it had jumped",
			Act = function() Mission.Force("camera-jumps") end,
			Holds = function() return ViewsCell(Mission.Waypoint(32)) end
		},
		{
			After = "it had glided on",
			Act = function()
				Mission.Force("camera-glides")
				began = DateTime.GameTime
			end,
			Until = function()
				ended = DateTime.GameTime
				return ViewsCell(Mission.Waypoint(33))
			end,
			Holds = function() return ended - began == GlideTicks or ended - began == GlideTicks + 1 end
		},
		{
			After = "it had jumped away from the part that it was kept to",
			Act = function()
				Mission.Force("view-narrows")
				Mission.Force("camera-jumps")
			end,
			Holds = function()
				local off = Camera.Position - NarrowViewsCorner
				return math.abs(off.X) < 100 and math.abs(off.Y) < 100
			end
		},
		{
			After = "it had jumped with the whole map to see",
			Act = function()
				Mission.Force("view-widens")
				Mission.Force("camera-jumps")
			end,
			Holds = function() return ViewsCell(Mission.Waypoint(32)) end
		}
	})
end

ShowsAll = function()
	PlaySteps("shows-all", {
		{
			After = "the trigger had sprung",
			Act = function() Mission.Force("shows-everything") end,
			Holds = function() return Mission.Local(90) end
		}
	})
end

-- Strider's plan has a level of 5, and Dim has none.
TechLevel = function()
	local canBuild = function(striders, dims)
		return function()
			local type = { "mission.mtnk" }
			return Strider.HasPrerequisites(type) == striders and Dim.HasPrerequisites(type) == dims
		end
	end

	PlaySteps("tech-level", {
		{ After = "the mission had begun", Holds = canBuild(false, false) },
		{
			After = "its level was as high as the one's",
			Act = function() Mission.Force("for-some") end,
			Holds = canBuild(true, false)
		},
		{
			After = "it was 0",
			Act = function() Mission.Force("for-all") end,
			Holds = canBuild(true, true)
		},
		{
			After = "it was below 0",
			Act = function() Mission.Force("for-nobody") end,
			Holds = canBuild(false, false)
		}
	})
end

-- What the countdown is set to, how far it runs before it is stopped, and when it runs on.
CountdownTicks = 60
StopsAfter = 20
StartsAfter = 120
Watch("timer-over")
Countdown = function()
	local began
	local overAfter = function(ticks) return Springs["timer-over"][#Springs["timer-over"]] - began == ticks end
	PlaySteps("countdown", {
		{
			After = "it had stood still for a while and run out",
			Act = function()
				began = DateTime.GameTime
				Mission.Force("timer-set")
				Trigger.AfterDelay(StopsAfter, function() Mission.Force("timer-stop") end)
				Trigger.AfterDelay(StartsAfter, function() Mission.Force("timer-start") end)
			end,
			Until = function() return #Springs["timer-over"] == 1 end,
			Holds = function() return overAfter(StartsAfter + CountdownTicks - StopsAfter) end
		},
		{
			After = "it was started once more",
			Act = function()
				began = DateTime.GameTime
				Mission.Force("timer-start")
			end,
			Until = function() return DateTime.GameTime > began + 2 * CountdownTicks end,
			Sprang = { ["timer-over"] = 1 }
		},
		{
			After = "it was set anew",
			Act = function()
				began = DateTime.GameTime
				Mission.Force("timer-set")
			end,
			Until = function() return #Springs["timer-over"] == 2 end,
			Holds = function() return overAfter(CountdownTicks) end
		}
	})
end

-- The ticks between a moment and each time that a trigger sprang after it, from the one before.
Waits = function(trigger, from)
	local waits = { }
	for _, time in ipairs(Springs[trigger]) do
		table.insert(waits, time - from)
		from = time
	end

	return waits
end

Watch("every-two-seconds", "two-seconds-after", "now-and-then", "after-a-second")
Clocks = function()
	local second = 15
	local enabledAt
	local allTwoSeconds = function(waits)
		return Utils.All(waits, function(w) return w == 2 * second end)
	end
	PlaySteps("clocks", {
		{
			After = "the mission had begun",
			Until = function() return DateTime.GameTime > 5 * second end,
			Sprang = { ["after-a-second"] = 1, ["two-seconds-after"] = 0 }
		},
		{
			After = "one was enabled and the others had sprung many times",
			Act = function()
				enabledAt = DateTime.GameTime
				Mission.Enable("two-seconds-after")
			end,
			Until = function() return #Springs["now-and-then"] == 10 end,
			Holds = function()
				local random = Waits("now-and-then", 0)
				return Springs["after-a-second"][1] == second and allTwoSeconds(Waits("every-two-seconds", 0))
					and #Springs["two-seconds-after"] > 2 and allTwoSeconds(Waits("two-seconds-after", enabledAt))
					and Utils.All(random, function(w) return w >= 20 and w <= 60 end)
					and Utils.Any(random, function(w) return w ~= random[1] end)
			end
		}
	})
end

Watch("only-when-easy", "up-to-medium")
Difficulty = function()
	PlaySteps("difficulty", {
		{
			After = "those of other difficulties would have sprung",
			Until = function() return #Springs["up-to-medium"] == 2 end,
			Sprang = { ["only-when-easy"] = 0 }
		},
		{
			After = "one was to be sprung",
			Act = function() Mission.Force("only-when-easy") end,
			Sprang = { ["only-when-easy"] = 0 }
		}
	})
end

Watch("starts-on", "turned-over", "never-cleared", "never-set")
Variables = function()
	PlaySteps("variables", {
		{
			After = "the mission had begun",
			Sprang = { ["starts-on"] = 1, ["turned-over"] = 1, ["never-cleared"] = 0, ["never-set"] = 0 },
			Holds = function()
				return Springs["starts-on"][1] <= Springs["turned-over"][1] and not Mission.Local(5) and Mission.Local(6)
			end
		}
	})
end

Watch("once-allowed")
WaitsForVariable = function()
	local second = 15
	local allowedAt
	PlaySteps("waits-for-variable", {
		{
			After = "its time had gone by several times",
			Until = function() return DateTime.GameTime > 5 * second end,
			Sprang = { ["once-allowed"] = 0 }
		},
		{
			After = "the variable was set",
			Act = function()
				allowedAt = DateTime.GameTime
				Mission.SetLocal(10, true)
			end,
			Until = function() return #Springs["once-allowed"] == 1 end,
			Holds = function()
				local waited = Springs["once-allowed"][1] - allowedAt
				return waited >= second and waited <= second + 2
			end
		}
	})
end

Watch("player-wins", "player-loses")
PlayerWins = function()
	local case = "player-wins"
	local hasWon, hasLost = false, false
	Trigger.OnPlayerWon(Tester, function() hasWon = true end)
	Trigger.OnPlayerLost(Tester, function() hasLost = true end)
	local isLast = function()
		return Utils.All(TestMap.Cases, function(other) return other == case or TestMap.HasResult(other) end)
	end
	TestMap.Poll(5, 2 * SceneTimeout, isLast, function()
		PlaySteps(case, {
			{
				After = "a trigger had given the player the mission, and done the rest that it had to do",
				Act = function() Mission.Force("player-wins") end,
				Until = function() return hasWon end,
				Holds = function() return Mission.Local(98) end
			},
			{
				After = "another was to take it from them",
				Act = function() Mission.Force("player-loses") end,
				Sprang = { ["player-wins"] = 1, ["player-loses"] = 0 },
				Holds = function() return not hasLost and not Mission.Local(99) end
			}
		})
	end, function()
		TestMap.Report(case, false, "the other cases were never over")
	end)
end

WorldLoaded = function()
	TestMap.Start("mission-triggers", {
		"enters-cell", "stands-there-already", "flies-over", "drives-over", "selected", "crosses-lines",
		"captor-enters", "captor-comes-first", "spy-enters", "occupant-enters", "tells-hits-apart", "judged-as-it-was",
		"seized-as-attacked", "tells-ends-apart", "controlled", "given-as-taken", "taken-as-it-deploys",
		"controlled-in-team", "captured-in-team", "taken-with-rider", "given-with-rider", "vanishes-on-the-way",
		"dominated", "rides-away", "springs-for-all", "springs-once", "springs-once-more", "goes-with-the-form",
		"one-after-the-other", "acts-on-triggers", "low-power", "credits", "factories", "losses", "none-left", "types",
		"built", "taken", "bridge-falls", "crate", "blast", "gives-carriers", "destroys-carriers", "sells-carrier",
		"empties-carrier", "wakes-carriers", "discovery", "camera", "shows-all", "countdown", "clocks", "tech-level",
		"difficulty", "variables", "waits-for-variable", "player-wins"
	})

	Trigger.AfterDelay(1, function()
		Utils.Do({
			EntersCell, StandsThereAlready, FliesOver, DrivesOver, Selected, CrossesLines, CaptorEnters,
			CaptorComesFirst, SpyEnters, OccupantEnters, TellsHitsApart, JudgedAsItWas, SeizedAsAttacked,
			TellsEndsApart, IsControlled, GivenAsTaken, TakenAsItDeploys, IsControlledInTeam, IsCapturedInTeam,
			IsTakenWithRider, IsGivenWithRider, VanishesOnTheWay, IsDominated, RidesAway, SpringsForAll, SpringsOnce,
			SpringsOnceMore, GoesWithTheForm, OneAfterTheOther, ActsOnTriggers, LowPower, Credits, Factories, Losses,
			NoneLeft, Types, Built, Taken, BridgeFalls, Crate, Blast, GivesCarriers, DestroysCarriers, SellsCarrier,
			EmptiesCarrier, WakesCarriers, Discovery, MovesCamera, ShowsAll, Countdown, Clocks, TechLevel, Difficulty,
			Variables, WaitsForVariable, PlayerWins
		}, function(scene) scene() end)
	end)
end
