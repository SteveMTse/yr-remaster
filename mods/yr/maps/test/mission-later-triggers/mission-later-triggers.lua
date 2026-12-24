--[[
   Regression test for the events and actions of triggers that only the later campaigns have
   (docs/design/mission-player.md); mission-triggers has those of the first one.

   It plays itself. Run
     tools/testmaps/run_test_map.py mission-later-triggers
   which starts the game on this map and prints the "TEST mission-later-triggers" lines of the lua log.
   triggers.yaml holds the triggers. This script springs those that have no events and counts how often the others
   spring. The player has a scout on the map, which is black but for what the scout sees and what a trigger shows. The
   cases all run at once, each at a place of its own and most with a house of their own:
     springs-at-once   a trigger with AtOnce springs as the mission begins, one that is disabled then once it is
                       enabled, and one that waits for something else as well only when that has come;
     destroys-tag      no trigger of a tag that was destroyed springs when what it waited for comes, nor if it is
                       forced, and one of another tag does;
     darkens-around    the map is dark again around the two waypoints that one trigger darkens, but not where the
                       scout looks nor farther off: the player discovers who comes there, but nobody at the waypoints
                       until a trigger shows the first of them again, which darkens another place as well; and once one
                       trigger has teleported the player's units on their way and darkened the whole map, it is dark
                       where the scout was, where one was who changed hands before he could jump and jumped for his new
                       house, and where one was lost before it could, even for an ally's soldiers, whom the engine never
                       hides; one that takes too long stays, and so does what the scout has found since;
     teleports-all     a house's soldier, its tank, which was driving there and back elsewhere, and its transport stand
                       at the waypoint and stay there, although each guards the area around its post; the helicopter
                       flies on to where it was sent, the plant and another house's soldier are where they were, the
                       soldier in the transport rides along and gets out where that drives to then, and one who was
                       after the first soldier has lost it, although a comrade sees where it is now;
     keeps-members     two soldiers of a team that are teleported on their way walk on to where its script sends them,
                       and so does a tank that is teleported as it is taken into a team on its way elsewhere; two that
                       are teleported as they go to board a slower transport of their team board it at the waypoint. A
                       script that is told how one of them crushes a soldier there teleports them once more;
     jumps-when-free   a soldier who climbs out of a transport as both are teleported stands at the waypoint in the end,
                       and is drawn there, and so does one who changes hands before he could jump; one who dies before
                       he could is let be, and so is a miner that takes too long, which goes on with its work; where
                       there is no room nobody goes, but they stop;
     goes-on-working   a miner that worked for a refinery harvests near where it is teleported to, although it was to
                       jump elsewhere just before; the slaves of a slave miner on wheels go along, but not those of a
                       deployed one, nor a transport on its way out of the map;
     plays-music       a trigger that plays music goes on with its next action. Whether the music is heard is for the
                       ear: a script can't ask what plays;
     counts-forces     the mission counts a civilian's hut among a house's buildings but not its factories, a barracks
                       among both, a soldier among its infantry and its units but not its buildings, and a street lamp
                       and a camera among nothing, as the events that ask what a house has left do; it knows no forces
                       called None, nor any of a name that it lacks.
]]

-- The actors that the map places.
-- luacheck: read globals Scout Straggler Dawdler RedSoldier RedTank RedChopper RedPlant RedCarrier BlueSoldier Pursuer
-- luacheck: read globals GreenTank GreenVictim TealFortress TealBoarder TealOtherBoarder
-- luacheck: read globals GoldCarrier GoldVictim GoldMiner GreyRovingMiner SilverMiner WhiteMiner
-- luacheck: globals Deserter GoldTurncoat

IsWithin = function(cells, actor, waypoint)
	return (actor.Location - Mission.Waypoint(waypoint)).Length <= cells
end

-- Whether an actor is where one stands that was set down at a waypoint.
IsBeside = function(actor, waypoint)
	return IsWithin(3, actor, waypoint)
end

-- Whether a unit is drawn where the game has it stand.
IsDrawnInPlace = function(actor)
	local off = actor.CenterPosition - Map.CenterOfCell(actor.Location)
	return math.abs(off.X) < 1024 and math.abs(off.Y) < 1024
end

-- A soldier in a transport.
RiderIn = function(carrier)
	local rider = Actor.Create("e2", false, { Owner = carrier.Owner })
	carrier.LoadPassenger(rider)
	return rider
end

-- The cases follow, in the order of the list above.

Watch("at-once", "woken", "also-waits")
SpringsAtOnce = function()
	PlaySteps("springs-at-once", {
		{
			After = "a while",
			Until = function() return DateTime.GameTime > DateTime.Seconds(2) end,
			Sprang = { ["at-once"] = 1, ["woken"] = 0, ["also-waits"] = 0 }
		},
		{
			After = "the second was enabled",
			Act = function() Mission.Enable("woken") end,
			Sprang = { ["at-once"] = 1, ["woken"] = 1, ["also-waits"] = 0 }
		},
		{
			After = "what the third waits for had come",
			Act = function() Mission.SetLocal(1, true) end,
			Sprang = { ["at-once"] = 1, ["woken"] = 1, ["also-waits"] = 1 }
		}
	})
end

Watch("doomed-first", "doomed-second", "spared")
DestroysTag = function()
	PlaySteps("destroys-tag", {
		{
			After = "the tag was destroyed",
			Act = function() Mission.Force("destroys") end
		},
		{
			After = "what all three wait for had come",
			Act = function() Mission.SetLocal(2, true) end,
			Sprang = { ["doomed-first"] = 0, ["doomed-second"] = 0, ["spared"] = 1 }
		},
		{
			After = "the first was forced",
			Act = function() Mission.Force("doomed-first") end,
			Sprang = { ["doomed-first"] = 0, ["doomed-second"] = 0, ["spared"] = 1 }
		}
	})
end

-- How many ticks a teleport waits for whoever has yet to end a step: TeleportPatience in rules.yaml.
Patience = 300

Watch("first-seen", "second-seen", "beside-seen", "far-seen", "behind-seen", "ahead-seen", "deserted-seen", "left-seen")
Watch("passed-seen")
DarkensAround = function()
	local places = { [Straggler] = Straggler.Location, [Dawdler] = Dawdler.Location }
	local hasSetOut = function(tank) return tank.Location ~= places[tank] end
	local sent, hadYetToJump

	PlaySteps("darkens-around", {
		{
			After = "a trigger had shown the whole map",
			Act = function() Mission.Force("shows-all") end
		},
		{
			After = "one had darkened what is around both waypoints",
			Act = function() Mission.Force("darkens") end
		},
		{
			After = "one had come to each of them, one beside the scout, and one farther off",
			Act = function() Mission.Force("visitors-come") end,
			Sprang = { ["first-seen"] = 0, ["second-seen"] = 0, ["beside-seen"] = 1, ["far-seen"] = 1 }
		},
		{
			After = "the first was shown again",
			Act = function() Mission.Force("shows-again") end,
			Sprang = { ["first-seen"] = 1, ["second-seen"] = 0, ["beside-seen"] = 1, ["far-seen"] = 1 }
		},
		{
			After = "the scout, a slow soldier and two tanks that are slower still were on their way",
			Act = function()
				Scout.Move(Scout.Location + CVec.New(0, 10))
				Deserter.Move(Deserter.Location + CVec.New(0, 10))
				Straggler.Move(Straggler.Location + CVec.New(0, 1))
				Dawdler.Move(Dawdler.Location + CVec.New(0, 1))
			end,
			Until = function() return hasSetOut(Straggler) and hasSetOut(Dawdler) end
		},
		{
			After = "one trigger had teleported them and darkened the whole map, and the scout had jumped",
			Act = function()
				Mission.Force("teleports-scouts")
				sent = DateTime.GameTime
			end,
			Until = function() return IsBeside(Scout, 34) end
		},
		{
			-- Whoever jumps later darkens the map once more, so it is dark there now or never by the scout's own jump.
			After = "somebody had come to where the scout had been and one beside it, and the soldier had yet to jump",
			Act = function() Mission.Force("scouts-visitors-come") end,
			Sprang = { ["behind-seen"] = 0, ["ahead-seen"] = 1 },
			Holds = function() return not IsBeside(Deserter, 34) end
		},
		{
			After = "the soldier had changed hands, was teleported with his new house and had jumped",
			Act = function()
				Deserter.Owner = Player.GetPlayer("Purple")
				Trigger.AfterDelay(1, function() Mission.Force("teleports-deserter") end)
			end,
			Until = function() return IsBeside(Deserter, 34) end
		},
		{
			After = "somebody had come to where he had been",
			Act = function() Mission.Force("deserters-visitor-comes") end,
			Sprang = { ["deserted-seen"] = 0 }
		},
		{
			After = "the tank was lost before it could jump, and somebody had come to where it had been",
			Act = function()
				hadYetToJump = not IsBeside(Straggler, 34)
				Straggler.Kill()
				Trigger.AfterDelay(2, function() Mission.Force("stragglers-visitor-comes") end)
			end,
			Sprang = { ["left-seen"] = 0 },
			Holds = function() return hadYetToJump end
		},
		{
			After = "the scout had walked on before the other tank's time was up",
			Act = function() Scout.Move(Mission.Waypoint(34) + CVec.New(0, 12)) end,
			Until = function() return not IsWithin(6, Scout, 34) end,
			Holds = function() return DateTime.GameTime < sent + Patience end
		},
		{
			After = "its time was up",
			Until = function() return DateTime.GameTime > sent + Patience end,
			Holds = function() return not Dawdler.IsDead and not IsBeside(Dawdler, 34) end
		},
		{
			After = "somebody had come to where the scout had walked",
			Act = function() Mission.Force("passer-comes") end,
			Sprang = { ["passed-seen"] = 1 }
		}
	})
end

TeleportsAll = function()
	local start, flight = RedTank.Location, RedChopper.Location + CVec.New(0, 20)
	local rider = RiderIn(RedCarrier)
	local plants, soldiers = RedPlant.Location, BlueSoldier.Location
	local onlyTheyMoved = function()
		return IsBeside(RedSoldier, 10) and IsBeside(RedTank, 10)
			and RedPlant.Location == plants and BlueSoldier.Location == soldiers
	end

	PlaySteps("teleports-all", {
		{
			After = "the tank and the helicopter had set out",
			Act = function()
				-- The drive that a teleport interrupts may end by itself, but the one that waits behind it doesn't.
				RedTank.Move(start + CVec.New(0, 20))
				RedTank.Move(start)
				RedChopper.Move(flight)
				Pursuer.Attack(RedSoldier, true, true)
			end,
			Until = function() return RedTank.Location ~= start end
		},
		{
			After = "the soldier, the tank and the transport were teleported",
			Act = function() Mission.Force("teleports") end,
			Holds = function() return onlyTheyMoved() and IsBeside(RedCarrier, 10) end
		},
		{
			-- Within a teleport's patience, which would fetch him back if it waited for whoever is aboard.
			After = "the soldier in the transport had got out elsewhere",
			Act = function()
				RedCarrier.Move(Mission.Waypoint(10) + CVec.New(6, 0))
				RedCarrier.UnloadPassengers()
			end,
			Until = function() return rider.IsInWorld and rider.IsIdle end,
			Holds = function() return onlyTheyMoved() and not IsBeside(rider, 10) end
		},
		{
			After = "the helicopter had come to where it was sent",
			Until = function() return RedChopper.Location == flight end,
			Holds = onlyTheyMoved
		},
		{
			After = "the pursuer had given up",
			Until = function() return Pursuer.IsIdle end,
			Holds = function() return not RedSoldier.IsDead and onlyTheyMoved() end
		}
	})
end

KeepsMembers = function()
	local walkers = function() return Player.GetPlayer("Green").GetActorsByType("e2") end
	PlaySteps("keeps-members", {
		{
			After = "a team of two had set out, and a tank of no team",
			Act = function()
				GreenTank.Move(GreenTank.Location + CVec.New(30, 0))
				Mission.Force("walkers-come")
			end,
			Until = function()
				return #walkers() == 2 and not Utils.Any(walkers(), function(walker) return IsBeside(walker, 20) end)
			end
		},
		{
			After = "they were teleported, the tank as it was taken into a team, and all once more as a soldier was crushed",
			Act = function()
				-- A script is told so at once, while some of them have yet to jump.
				Trigger.OnKilled(GreenVictim, function() Mission.Force("teleports-again") end)
				Mission.Force("teleports-walkers")
			end,
			Until = function()
				return Utils.All(walkers(), function(walker) return IsBeside(walker, 22) end) and IsBeside(GreenTank, 22)
			end,
			Holds = function() return GreenVictim.IsDead and not Mission.Local(4) and not Mission.Local(5) end
		},
		{
			After = "the scripts of both teams had gone on",
			Until = function() return Mission.Local(4) and Mission.Local(5) end,
			Holds = function()
				return Utils.All(walkers(), function(walker) return IsBeside(walker, 21) end) and IsBeside(GreenTank, 23)
			end
		},
		{
			After = "two were on their way to board a transport of their team, which was crawling along",
			Act = function()
				TealFortress.Move(TealFortress.Location + CVec.New(-3, 0))
				Mission.Force("boards")
			end,
			Until = function() return not TealBoarder.IsIdle and not TealOtherBoarder.IsIdle end
		},
		{
			After = "all three were teleported, for which the transport had yet to end a step",
			Act = function() Mission.Force("teleports-boarders") end,
			Until = function() return IsBeside(TealBoarder, 24) and IsBeside(TealOtherBoarder, 24) end,
			Holds = function() return not IsBeside(TealFortress, 24) end
		},
		{
			After = "they had boarded it at the waypoint",
			Until = function() return Mission.Local(6) end,
			Holds = function() return TealFortress.PassengerCount == 2 and IsBeside(TealFortress, 24) end
		}
	})
end

JumpsWhenFree = function()
	local rider = RiderIn(GoldCarrier)
	local areThere = function() return IsBeside(rider, 40) and IsBeside(GoldCarrier, 40) end

	-- A step between two cells can't be broken off, so whoever is on one when all are teleported has yet to jump then.
	local start = GoldMiner.Location
	local hadYetToJump

	PlaySteps("jumps-when-free", {
		{
			After = "a transport, the soldier climbing out of it and others on their way were teleported",
			Act = function()
				local ahead = CVec.New(0, 10)
				GoldVictim.Move(GoldVictim.Location + ahead)
				GoldTurncoat.Move(GoldTurncoat.Location + ahead)
				Trigger.AfterDelay(20, function() GoldCarrier.UnloadPassengers() end)

				-- Then the soldier is no passenger any more, but in the world only by the next tick.
				Trigger.OnPassengerExited(GoldCarrier, function()
					Mission.Force("teleports-climbers")
					Trigger.AfterDelay(2, function()
						hadYetToJump = not IsBeside(GoldVictim, 40) and not IsBeside(GoldTurncoat, 40)
						GoldVictim.Kill()
						GoldTurncoat.Owner = BlueSoldier.Owner
					end)
				end)
			end,
			Until = function() return rider.IsInWorld and areThere() and IsBeside(GoldTurncoat, 40) end,
			Holds = function() return hadYetToJump and areThere() and IsDrawnInPlace(rider) end
		},
		{
			After = "the miner that took too long had ended its step to the ore and begun the next",
			Until = function() return (GoldMiner.Location - start).Length > 1 end,
			Holds = function() return (GoldMiner.Location - start).Length == 2 end
		},
		{
			After = "two had set out and were sent to where there is no room",
			Act = function()
				rider.Move(Mission.Waypoint(40) + CVec.New(0, -20))
				GoldCarrier.Move(Mission.Waypoint(40) + CVec.New(0, -20))
				Mission.Force("teleports-into-pond")
			end,
			Until = function() return rider.IsIdle and GoldCarrier.IsIdle end,
			Holds = areThere
		}
	})
end

GoesOnWorking = function()
	local leaver, jump
	local wasSentTwice = false
	local white, grey, silver = WhiteMiner.Owner, GreyRovingMiner.Owner, SilverMiner.Owner
	local savings = white.Cash + white.Resources
	local slavesNear = function(owner, waypoint)
		return #Utils.Where(owner.GetActorsByType("slav"), function(slave) return IsWithin(15, slave, waypoint) end)
	end
	local areSlavesOut = function() return slavesNear(grey, 54) > 0 and slavesNear(silver, 52) > 0 end

	PlaySteps("goes-on-working", {
		{
			After = "a miner had brought its refinery ore",
			Until = function() return white.Cash + white.Resources > savings end
		},
		{
			After = "it was to jump to one place, and to another before it could",
			Act = function()
				-- It has only just begun a step then, which takes it longer than this.
				local place = WhiteMiner.Location
				TestMap.Poll(1, SceneTimeout, function() return WhiteMiner.Location ~= place end, function()
					Mission.Force("teleports-workers-first")
					Trigger.AfterDelay(2, function()
						wasSentTwice = not IsBeside(WhiteMiner, 53)
						Mission.Force("teleports-workers")
					end)
				end, function() end)
			end,
			Until = function() return IsBeside(WhiteMiner, 50) end,
			Holds = function() return wasSentTwice end
		},
		{
			After = "the slaves of both slave miners were out",
			-- One on wheels lets them out where it stops, if there is ore near.
			Act = function() GreyRovingMiner.Move(GreyRovingMiner.Location + CVec.New(0, 1)) end,
			Until = areSlavesOut
		},
		{
			After = "a transport had unloaded and was on its way out of the map",
			Act = function() Mission.Force("leavers-come") end,
			Until = function()
				leaver = leaver or grey.GetActorsByType("htk")[1]
				return leaver ~= nil and leaver.PassengerCount == 0 and not IsBeside(leaver, 51)
			end,
			Holds = areSlavesOut
		},
		{
			After = "the houses of all these were teleported",
			Act = function()
				Mission.Force("teleports-slavers")
				Mission.Force("teleports-deployed")
				jump = DateTime.GameTime
			end,
			-- Long enough for a slave to end its step, but not to walk after its miner.
			Until = function() return DateTime.GameTime >= jump + 30 end,
			Holds = function()
				return IsBeside(GreyRovingMiner, 53) and slavesNear(grey, 54) == 0 and slavesNear(silver, 53) == 0
					and leaver.IsInWorld and not IsBeside(leaver, 53)
			end
		},
		{
			After = "the other house's miner had come to the ore near its place, and the transport was gone",
			Until = function() return IsWithin(5, WhiteMiner, 52) and not leaver.IsInWorld end
		}
	})
end

Watch("plays", "after-music")
PlaysMusic = function()
	PlaySteps("plays-music", {
		{
			After = "the music began",
			Act = function() Mission.Force("plays") end,
			Sprang = { ["plays"] = 1, ["after-music"] = 1 }
		}
	})
end

-- What the mission driver asks before it strikes a house's buildings or factories (mods/yr/scripts/mission-driver.lua).
-- None of them enters the world, so no house's census counts them. Each still needs a cell inside the map, for the
-- record of it that each player keeps under fog: on this grid, cell (x, y) lies in row x + y and column (x - y) / 2.
CountsForces = function()
	local function Make(type)
		return Actor.Create(type, false, { Owner = Player.GetPlayer("Neutral"), Location = CPos.New(100, 20) })
	end

	local function Counts(actor, ...)
		for _, forces in ipairs({ ... }) do
			if not Mission.CountsAmong(actor, forces) then
				return false
			end
		end

		return true
	end

	local function CountsNone(actor, ...)
		for _, forces in ipairs({ ... }) do
			if Mission.CountsAmong(actor, forces) then
				return false
			end
		end

		return true
	end

	local made
	PlaySteps("counts-forces", {
		{
			After = "a hut, a barracks, a soldier, a street lamp and a camera were made",
			Act = function()
				made = {
					Hut = Make("cabhut"), Barracks = Make("gapile"), Soldier = Make("e1"), Lamp = Make("INGALITE"),
					Camera = Make("CAMERA")
				}
			end,
			Holds = function()
				return Counts(made.Hut, "Buildings", "All") and CountsNone(made.Hut, "Factories", "Units")
					and Counts(made.Barracks, "Buildings", "Factories", "All") and CountsNone(made.Barracks, "Infantry")
					and Counts(made.Soldier, "Infantry", "Units", "All")
					and CountsNone(made.Soldier, "Vehicles", "Buildings")
					and CountsNone(made.Lamp, "Buildings", "All") and CountsNone(made.Camera, "All")
					and not pcall(Mission.CountsAmong, made.Hut, "None")
					and not pcall(Mission.CountsAmong, made.Hut, "Walls")
			end
		}
	})
end

WorldLoaded = function()
	TestMap.Start("mission-later-triggers", {
		"springs-at-once", "destroys-tag", "darkens-around", "teleports-all", "keeps-members", "jumps-when-free",
		"goes-on-working", "plays-music", "counts-forces"
	})

	TestMap.Look(Mission.Waypoint(34))

	-- The mission begins in the tick after the one that loads the script.
	Trigger.AfterDelay(1, function()
		Utils.Do({
			SpringsAtOnce, DestroysTag, DarkensAround, TeleportsAll, KeepsMembers, JumpsWhenFree, GoesOnWorking,
			PlaysMusic, CountsForces
		}, function(scene) scene() end)
	end)
end
