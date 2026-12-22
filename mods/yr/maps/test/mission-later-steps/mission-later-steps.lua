--[[
   Regression test for the steps of teams' scripts that only the later campaigns have (docs/design/mission-player.md);
   mission-teams has the others.

   It plays itself. Run
     tools/testmaps/run_test_map.py mission-later-steps
   which starts the game on this map and prints the "TEST mission-later-steps" lines of the lua log.
   triggers.yaml holds the teams with their scripts, and the triggers that bring them, which this script springs. The
   cases all run at once, each at a place of its own:
     changes-script        a team whose script hands it to another goes on with that one, and never comes to what
                           follows in the first;
     changes-in-circles    two scripts that hand a team to each other do so again and again;
     calms-down            one that has panicked goes on after it was calmed;
     views-team            the player's view glides to where a team stands, as fast as the step says, while the team
                           goes on, but not to one that rides in a transport;
     shifts-to-building    a house's chronosphere leaves alone a team that rides in a transport, and one that is to
                           stand beside a building that only a friend has; and then it puts both vehicles of that one
                           beside the farthest building of a type, but for the house's own, long before they could
                           drive there.
]]

-- The actors that the map places.
-- luacheck: read globals TealCarrier GoldCarrier FarHand

local Red, Blue, Teal, Gold = Player.GetPlayer("Red"), Player.GetPlayer("Blue"), Player.GetPlayer("Teal"),
	Player.GetPlayer("Gold")

-- Beyond the reach of any glide within the time that a step has to settle.
Elsewhere = CPos.New(130, -20)

-- The glide from there takes less than this at the speed that the script names, and more at a lower one.
GlideTime = 400

-- A shift comes in less time than this, and by road the team would need more than twice as long.
ShiftTime = 300

-- How far from the building to which a team is shifted its members may stand.
BesideBuilding = 9

IsWithin = function(cells, actor, waypoint)
	return (actor.Location - Mission.Waypoint(waypoint)).Length <= cells
end

IsViewOn = function(actor)
	local off = Camera.Position - actor.CenterPosition
	return math.abs(off.X) < 2048 and math.abs(off.Y) < 2048
end

-- Has the house's only unit of a type, which has just come, board a transport.
Board = function(house, type, carrier)
	Trigger.AfterDelay(2, function() house.GetActorsByType(type)[1].EnterTransport(carrier) end)
end

-- The cases follow, in the order of the list above.

ChangesScript = function()
	local soldier = function() return Red.GetActorsByType("e2")[1] end
	PlaySteps("changes-script", {
		{
			After = "the first script had come to its end",
			Act = function() Mission.Force("changes-script") end,
			Until = function() return Mission.Local(1) end,
			Holds = function() return not Mission.Local(2) end
		},
		{
			After = "the second one had come to its end",
			Until = function() return Mission.Local(3) end,
			Holds = function() return IsWithin(3, soldier(), 3) and not Mission.Local(2) end
		}
	})
end

ChangesInCircles = function()
	local areSet = function() return Mission.Local(4) and Mission.Local(5) end
	PlaySteps("changes-in-circles", {
		{
			After = "each script had set its variable",
			Act = function() Mission.Force("changes-in-circles") end,
			Until = areSet
		},
		{
			After = "each had set it once more",
			Act = function()
				Mission.SetLocal(4, false)
				Mission.SetLocal(5, false)
			end,
			Until = areSet
		}
	})
end

CalmsDown = function()
	PlaySteps("calms-down", {
		{
			After = "the script had come to its end",
			Act = function() Mission.Force("calms-down") end,
			Until = function() return Mission.Local(6) end,
			Holds = function() return Blue.GetActorsByType("e1")[1].Location ~= Mission.Waypoint(5) end
		}
	})
end

ViewsTeam = function()
	local began
	local soldier = function() return Teal.GetActorsByType("e2")[1] end
	PlaySteps("views-team", {
		{
			After = "the team had gone on",
			Act = function()
				began = DateTime.GameTime
				Camera.Position = Map.CenterOfCell(Elsewhere)
				Mission.Force("views-team")
			end,
			Until = function() return Mission.Local(7) end,
			Holds = function() return not IsViewOn(soldier()) end
		},
		{
			After = "the view had come to it",
			Until = function() return IsViewOn(soldier()) end,
			Holds = function() return DateTime.GameTime - began < GlideTime end
		},
		{
			After = "the view was to go to one that rides",
			Act = function()
				Mission.Force("views-rider")
				Board(Teal, "e1", TealCarrier)
			end,
			Until = function() return Mission.Local(8) end,
			Holds = function() return TealCarrier.PassengerCount == 1 and IsViewOn(soldier()) end
		}
	})
end

ShiftsToBuilding = function()
	local began
	local place = GoldCarrier.Location
	PlaySteps("shifts-to-building", {
		{
			After = "one that rides was to be shifted",
			Act = function()
				Mission.Force("shifts-rider")
				Board(Gold, "e2", GoldCarrier)
			end,
			Until = function() return Mission.Local(9) end,
			Holds = function() return GoldCarrier.PassengerCount == 1 and GoldCarrier.Location == place end
		},
		{
			After = "a team was to be shifted to a friend's building",
			Act = function() Mission.Force("shifts") end,
			Until = function() return Mission.Local(10) end,
			Holds = function()
				return Utils.All(Gold.GetActorsByType("amcv"), function(unit) return IsWithin(3, unit, 8) end)
			end
		},
		{
			After = "it was to be shifted to the farthest building",
			Act = function() began = DateTime.GameTime end,
			Until = function() return Mission.Local(11) end,
			Holds = function()
				local units = Gold.GetActorsByType("amcv")
				return DateTime.GameTime - began < ShiftTime and #units == 2 and Utils.All(units, function(unit)
					return (unit.Location - FarHand.Location).Length <= BesideBuilding
				end)
			end
		}
	})
end

WorldLoaded = function()
	TestMap.Start("mission-later-steps", {
		"changes-script", "changes-in-circles", "calms-down", "views-team", "shifts-to-building"
	})

	-- The mission begins in the tick after the one that loads the script.
	Trigger.AfterDelay(1, function()
		Utils.Do({ ChangesScript, ChangesInCircles, CalmsDown, ViewsTeam, ShiftsToBuilding }, function(scene) scene() end)
	end)
end
