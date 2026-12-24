--[[
   Regression test for the crates of the later campaigns (docs/design/mission-player.md). In each case a trigger puts a
   crate down and a unit of the case's own house takes it. Who stands beside a crate stands one cell from it, and who
   stands off five cells, out of its reach but not out of a blast's.

     armor        whoever stands around the crate as it is taken, its taker, a comrade and a stranger alike, takes
                  less of a blast than a comrade who stood off.
     firepower    its taker's shot hurts a soldier more than the same shot of a comrade who stood off.
     speed        the tank that takes it drives a lane in about half the time of its twin, which stood off; a
                  helicopter that hovered above it flies no faster than another.
     veteran      its taker and a stranger beside it rise one rank and no more, a comrade who stood off stays as he
                  was, and a power plant beside it stands as it stood.
     heals-base   all that its taker's house has is whole again, however far off, and a stranger beside it is not.
     only-shows   it is gone, and its taker, a comrade beside it and one who stood off take as much of a blast.
]]

-- The actors that the map places.
-- luacheck: read globals ArmorTaker ArmorComrade ArmorStranger ArmorOutsider
-- luacheck: read globals FirepowerTaker FirepowerOutsider TakersTarget OutsidersTarget
-- luacheck: read globals SpeedTaker SpeedTwin HoveringChopper OtherChopper
-- luacheck: read globals VeteranTaker VeteranStranger VeteranOutsider VeteranPlant
-- luacheck: read globals HealsTaker HealsStranger HealsFarSoldier HealsFarPlant
-- luacheck: read globals ShownTaker ShownComrade ShownOutsider

HasCome = function(actor, cell)
	return actor.IsIdle and actor.Location == cell
end

CratesAt = function(cell, type)
	return Map.ActorsInCircle(Map.CenterOfCell(cell), WDist.New(512), function(a) return a.Type == type end)
end

Loss = function(actor)
	return actor.MaxHealth - actor.Health
end

-- How many cells one has yet to go along a lane, which runs along one of the grid's axes.
CellsShort = function(actor, cell)
	return math.abs(actor.Location.X - cell.X) + math.abs(actor.Location.Y - cell.Y)
end

-- The steps with which every case begins: a trigger puts the case's crate down, and its taker comes and takes it.
CrateSteps = function(trigger, type, taker, cell)
	return {
		{
			After = "a trigger had put a crate down",
			Act = function() Mission.Force(trigger) end,
			Until = function() return #CratesAt(cell, type) == 1 end,
			Sprang = { [trigger] = 1 }
		},
		{
			After = "a unit had taken it",
			Act = function() taker.Move(cell) end,
			Until = function() return #CratesAt(cell, type) == 0 and HasCome(taker, cell) end
		}
	}
end

Watch("armor-crate", "armor-blast")
Armor = function()
	local soldiers = { ArmorTaker, ArmorComrade, ArmorStranger, ArmorOutsider }
	PlaySteps("armor", Utils.Concat(CrateSteps("armor-crate", "crate.armor", ArmorTaker, Mission.Waypoint(1)), {
		{
			After = "a blast had hit the four",
			Act = function() Mission.Force("armor-blast") end,
			Until = function() return Utils.All(soldiers, TestMap.IsHurt) end,
			Sprang = { ["armor-blast"] = 1 },
			Holds = function()
				local taken = Loss(ArmorTaker)
				return Loss(ArmorComrade) == taken and Loss(ArmorStranger) == taken and Loss(ArmorOutsider) > taken
			end
		}
	}))
end

Watch("firepower-crate")
Firepower = function()
	local cell = Mission.Waypoint(2)
	PlaySteps("firepower", Utils.Concat(CrateSteps("firepower-crate", "crate.firepower", FirepowerTaker, cell), {
		{
			After = "the taker and the comrade had each shot a soldier once",
			Act = function()
				FirepowerTaker.Attack(TakersTarget, false, true)
				FirepowerOutsider.Attack(OutsidersTarget, false, true)
			end,
			Until = function() return TestMap.IsHurt(TakersTarget) and TestMap.IsHurt(OutsidersTarget) end,
			Holds = function() return Loss(TakersTarget) > Loss(OutsidersTarget) end
		}
	}))
end

Watch("speed-crate")
Speed = function()
	local cell, twinsPlace, othersPlace = Mission.Waypoint(3), Mission.Waypoint(31), Mission.Waypoint(32)
	local lane = CVec.New(-20, 0)
	PlaySteps("speed", Utils.Concat({
		{
			After = "a helicopter hovered above the crate's place, another away from it, and the twin stood off",
			Act = function()
				HoveringChopper.Move(cell)
				OtherChopper.Move(othersPlace)
				SpeedTwin.Move(twinsPlace)
			end,
			Until = function()
				return HoveringChopper.Location == cell and OtherChopper.Location == othersPlace
					and HasCome(SpeedTwin, twinsPlace)
			end
		}
	}, Utils.Concat(CrateSteps("speed-crate", "crate.speed", SpeedTaker, cell), {
		{
			-- Driving as fast as its twin, the taker would come with the twin a cell or two behind at most.
			After = "the taker had driven its lane",
			Act = function()
				SpeedTaker.Move(cell + lane)
				SpeedTwin.Move(twinsPlace + lane)
			end,
			Until = function() return HasCome(SpeedTaker, cell + lane) end,
			Holds = function() return CellsShort(SpeedTwin, twinsPlace + lane) >= 5 end
		},
		{
			-- A helicopter stays in the air where it is sent, so it has come once it is above its place.
			After = "the helicopters had flown theirs",
			Act = function()
				HoveringChopper.Move(cell + lane)
				OtherChopper.Move(othersPlace + lane)
			end,
			Until = function()
				return HoveringChopper.Location == cell + lane or OtherChopper.Location == othersPlace + lane
			end,
			Holds = function()
				return CellsShort(HoveringChopper, cell + lane) <= 1 and CellsShort(OtherChopper, othersPlace + lane) <= 1
			end
		}
	})))
end

Watch("veteran-crate")
Veteran = function()
	PlaySteps("veteran", Utils.Concat(CrateSteps("veteran-crate", "crate.veteran", VeteranTaker, Mission.Waypoint(4)), {
		{
			-- A rank comes at the end of the tick in which the crate was taken, and the taker could rise further.
			After = "the ranks had come",
			Until = function() return VeteranTaker.Level > 0 end,
			Holds = function()
				return VeteranTaker.Level == 1 and VeteranTaker.MaxLevel > 1 and VeteranStranger.Level == 1
					and VeteranOutsider.Level == 0 and not TestMap.IsHurt(VeteranPlant)
			end
		}
	}))
end

Watch("heals-base-crate")
HealsBase = function()
	local hurt = { HealsTaker, HealsStranger, HealsFarSoldier, HealsFarPlant }
	PlaySteps("heals-base", Utils.Concat({
		{
			After = "four had lost half of their health",
			Act = function()
				Utils.Do(hurt, function(actor) actor.Health = math.floor(actor.MaxHealth / 2) end)
			end,
			Holds = function() return Utils.All(hurt, TestMap.IsHurt) end
		}
	}, Utils.Concat(CrateSteps("heals-base-crate", "crate.healbase", HealsTaker, Mission.Waypoint(5)), {
		{
			After = "the crate had done its work",
			Holds = function()
				return Utils.All({ HealsTaker, HealsFarSoldier, HealsFarPlant }, function(actor) return Loss(actor) == 0 end)
					and TestMap.IsHurt(HealsStranger)
			end
		}
	})))
end

Watch("only-shows-crate", "only-shows-blast")
OnlyShows = function()
	local soldiers = { ShownTaker, ShownComrade, ShownOutsider }
	local cell = Mission.Waypoint(6)
	PlaySteps("only-shows", Utils.Concat(CrateSteps("only-shows-crate", "crate.invulnerability", ShownTaker, cell), {
		{
			-- Had the crate kept off harm, the blast would hurt nobody, and the case would fail when its step timed out.
			After = "a blast had hit the three",
			Act = function() Mission.Force("only-shows-blast") end,
			Until = function() return Utils.All(soldiers, TestMap.IsHurt) end,
			Sprang = { ["only-shows-blast"] = 1 },
			Holds = function()
				local taken = Loss(ShownOutsider)
				return Loss(ShownTaker) == taken and Loss(ShownComrade) == taken
			end
		}
	}))
end

WorldLoaded = function()
	TestMap.Start("mission-crates", { "armor", "firepower", "speed", "veteran", "heals-base", "only-shows" })

	TestMap.Look(Mission.Waypoint(2))

	-- Each soldier that is shot at is of a house that nobody is the enemy of, and would shoot back.
	Utils.Do({ TakersTarget, OutsidersTarget }, function(target) target.Stance = "HoldFire" end)

	-- The mission begins in the tick after the one that loads the script.
	Trigger.AfterDelay(1, function()
		Utils.Do({ Armor, Firepower, Speed, Veteran, HealsBase, OnlyShows }, function(case) case() end)
	end)
end
