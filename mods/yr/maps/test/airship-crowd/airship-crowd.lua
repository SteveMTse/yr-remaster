--[[
   Regression test for airships that crowd over one target (Wenbo's play-test of 24 December, D-263). Airships sent
   together at one enemy used to push one another out of their bombs' short reach for as long as they flew: the
   engine keeps aircraft at one height apart, each pushed at its full speed, so the push undid every step towards
   the target and they turned in place instead of bombing.

   It plays itself. Run
     tools/testmaps/run_test_map.py airship-crowd
   which starts the game on this map and prints the "TEST airship-crowd" lines of the lua log.
   Tester's eight airships, in the air in two rows a cell apart, are sent at one enemy sentry gun eighteen cells
   east of them:
     all-bomb     every airship hits the gun at least three times within a minute and a half;
     holds-still  while they bomb, none moves half a cell or turns more than a sixteenth of a circle in three
                  seconds;
     stops        once the gun is gone, they hover where they are: two seconds after it, none moves or turns as
                  much in three seconds. An aircraft that idles in the air hovers through an activity of its own,
                  so it never counts as idle.
   Each case starts where the last left the airships, so they run one after another and a failed case ends the run.
   The camera looks at the gun, so a run can also be watched.
]]

Tester = Player.GetPlayer("Tester")
Enemy = Player.GetPlayer("Enemy")

-- A cell is on this isometric map only where its x is well above its y.
AirshipCells =
{
	CPos.New(44, 8), CPos.New(45, 8), CPos.New(46, 8), CPos.New(47, 8),
	CPos.New(44, 9), CPos.New(45, 9), CPos.New(46, 9), CPos.New(47, 9)
}
GunCell = CPos.New(64, 9)

-- Eighteen cells take the airships about thirty seconds at the speed these rules pin, and three bombs each about
-- six more once they are over the gun. Airships that keep pushing one another away get one bomb in at a time at
-- best.
HitsEach = 3
BombingTime = DateTime.Seconds(90)

StillTime = DateTime.Seconds(3)
StillDistance = 512
StillTurn = 64

SettleTime = DateTime.Seconds(2)

Hits = { }

CreateAirships = function()
	local airships = { }
	for i, cell in ipairs(AirshipCells) do
		local above = Map.CenterOfCell(cell) + WVec.New(0, 0, Actor.CruiseAltitude("zep"))
		airships[i] = Actor.Create("zep", true, { Owner = Tester, CenterPosition = above, Facing = Angle.East })
		Hits[i] = 0
	end

	return airships
end

CountHits = function(gun, airships)
	Trigger.OnDamaged(gun, function(_, attacker)
		for i, airship in ipairs(airships) do
			if attacker == airship then
				Hits[i] = Hits[i] + 1
			end
		end
	end)
end

-- A vector has no length in Lua.
HorizontalDistance = function(from, to)
	local delta = to - from
	return math.floor(math.sqrt(delta.X * delta.X + delta.Y * delta.Y))
end

TurnBetween = function(from, to)
	local turn = math.abs(to.Angle - from.Angle)
	return math.min(turn, 1024 - turn)
end

-- What each airship has done, for a verdict's detail: its hits and how far it is from the gun.
Describe = function(airships, gun)
	local parts = { }
	for i, airship in ipairs(airships) do
		local distance = HorizontalDistance(airship.CenterPosition, gun.CenterPosition)
		parts[i] = Hits[i] .. " hits at " .. distance
	end

	return table.concat(parts, ", ")
end

AllBomb = function(airships, gun, onDone)
	local case = "all-bomb"
	for _, airship in ipairs(airships) do
		airship.Attack(gun, true, true)
	end

	local function EveryoneHit()
		for i = 1, #airships do
			if Hits[i] < HitsEach then
				return false
			end
		end

		return true
	end

	TestMap.Poll(DateTime.Seconds(1), BombingTime, EveryoneHit, function()
		TestMap.Report(case, true, "every airship hit the gun at least " .. HitsEach .. " times")
		onDone()
	end, function()
		TestMap.Report(case, false, "hits and distance from the gun: " .. Describe(airships, gun))
	end)
end

-- Passes the case if no airship moves StillDistance or turns StillTurn in StillTime, and fails it otherwise.
StandStill = function(case, airships, onDone)
	local positions = { }
	local facings = { }
	for i, airship in ipairs(airships) do
		positions[i] = airship.CenterPosition
		facings[i] = airship.Facing
	end

	Trigger.AfterDelay(StillTime, function()
		for i, airship in ipairs(airships) do
			local moved = HorizontalDistance(positions[i], airship.CenterPosition)
			local turned = TurnBetween(facings[i], airship.Facing)
			if moved >= StillDistance or turned >= StillTurn then
				TestMap.Report(case, false, "airship " .. i .. " moved " .. moved .. " and turned " .. turned)
				return
			end
		end

		TestMap.Report(case, true, "none moved " .. StillDistance .. " or turned " .. StillTurn)
		onDone()
	end)
end

Stops = function(airships, gun)
	gun.Kill()
	Trigger.AfterDelay(SettleTime, function()
		StandStill("stops", airships, function() end)
	end)
end

WorldLoaded = function()
	TestMap.Start("airship-crowd", { "all-bomb", "holds-still", "stops" })
	TestMap.Look(GunCell)

	local gun = Actor.Create("nalasr", true, { Owner = Enemy, Location = GunCell })
	local airships = CreateAirships()
	CountHits(gun, airships)

	-- Actors a script creates join the world only at the end of the tick.
	Trigger.AfterDelay(DateTime.Seconds(1), function()
		TestMap.RunInTurn({
			function(next) AllBomb(airships, gun, next) end,
			function(next) StandStill("holds-still", airships, next) end,
			function() Stops(airships, gun) end
		})
	end)
end
