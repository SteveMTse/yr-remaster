--[[
   Regression test for the steps of the later campaigns' scripts (docs/design/mission-player.md, the steps' table);
   mission-teams has the others.

   It plays itself. Run
     tools/testmaps/run_test_map.py mission-later-errands
   which starts the game on this map and prints the "TEST mission-later-errands" lines of the lua log.
   triggers.yaml holds the triggers, the teams and their scripts. This script springs the triggers, none of which
   waits for anything. The cases all run at once, each at a place and with a house of its own:
     gathers          two soldiers of a team, twelve cells apart, gather where one of them stood as their step
                      began: then they are within three cells of each other, and one of them is where it was;
     leader-falls     the same, but the soldier who stays is killed as the other sets out: the other still comes to
                      where the first stood, and the script goes on;
     scouts           a tank among eight walls, one on each way from where it stands, with open ground round them,
                      scouts, is sent back there, and scouts again: each time it goes straight one of the eight ways,
                      up to the wall on it, before its script goes on;
     scouts-shut-in   a tank that walls shut in comes to the step after its scouting at once, where it stands;
     scouts-by-air    an aircraft, which can't drive, comes to the step after its scouting at once;
     goes-on-idling   a script that has its soldier show an idle picture comes to the step after it within a second;
     harvests         a miner and a soldier take the posture Harvest: the miner brings its refinery two loads while the
                      soldier stands and the script waits; stopped, the miner brings a load again while the script
                      still waits; and the script goes on once the miner is gone;
     slave-stands     a slave without a miner to work for, which can't harvest, takes the posture Harvest: it stands,
                      and its script goes on at once;
     waits-for-ore    a miner that walls shut in off all ore takes the posture Harvest: its script still waits after
                      half a minute, longer than a team lets off a member that gets nowhere;
     slave-works-on   a team takes one of a deployed slave miner's slaves that are out, and takes the posture
                      Harvest over and over: its script goes on at once, and the slave that it took brings its miner
                      ore while it is in the team.
]]

-- The actors that the map places.
-- luacheck: read globals FirstGatherer SecondGatherer FirstLeaderless SecondLeaderless

-- How many cells along or across the scouts' walls stand from the middle.
local Reach = 5

-- A step that is done at once lets the script go on in this time at most.
local AtOnce = DateTime.Seconds(1)

local Neutral = Player.GetPlayer("Neutral")

-- How many cells along or across one cell is from another.
local function Away(cell, other)
	return math.max(math.abs(cell.X - other.X), math.abs(cell.Y - other.Y))
end

-- Whether a unit that set off from one cell and stands at another went one of the eight ways.
local function WentStraight(from, to)
	local x, y = math.abs(to.X - from.X), math.abs(to.Y - from.Y)
	return x == 0 or y == 0 or x == y
end

-- Puts up a wall on each of the eight ways from the middle, `reach` cells along or across, with open ground round it:
-- a tank that took no notice of it would drive round it and on.
local function WallEachWay(middle, reach)
	for x = -1, 1 do
		for y = -1, 1 do
			if x ~= 0 or y ~= 0 then
				Actor.Create("gawall", true, { Owner = Neutral, Location = middle + CVec.New(x * reach, y * reach) })
			end
		end
	end
end

-- Plays a case in which a team's script comes to its second step at once, which sets the local `variable`: forces
-- the trigger `trigger`, whose team of the house `house` has an actor of the type `type`, and asks `stands(actor)`
-- too if it is given.
local function GoesOnAtOnce(case, after, trigger, house, type, variable, stands)
	local owner = Player.GetPlayer(house)
	local actor, came, went

	PlaySteps(case, {
		{
			After = after,
			Act = function() Mission.Force(trigger) end,
			Until = function()
				actor = actor or owner.GetActorsByType(type)[1]
				came = came or (actor and DateTime.GameTime)
				went = DateTime.GameTime
				return Mission.Local(variable)
			end,
			Holds = function()
				return actor ~= nil and went - came <= AtOnce and (stands == nil or stands(actor))
			end
		}
	})
end

-- Lays ore on each cell from the first up to but not including the second, as an ore drill might, and calls `onLaid`
-- once it lies there. A drop that a script makes comes into the world only as the tick ends, and one that dies before
-- lays no ore, so the drops die a tick later.
local function LayOre(from, to, onLaid)
	local drops = { }
	for x = from.X, to.X - 1 do
		for y = from.Y, to.Y - 1 do
			drops[#drops + 1] = Actor.Create("oredrop", true, { Owner = Neutral, Location = CPos.New(x, y) })
		end
	end

	Trigger.AfterDelay(1, function()
		Utils.Do(drops, function(drop) drop.Kill() end)
		onLaid()
	end)
end

-- Puts up a wall in each cell that is `reach` cells along or across from the middle.
local function WallIn(middle, reach)
	for x = -reach, reach do
		for y = -reach, reach do
			if math.max(math.abs(x), math.abs(y)) == reach then
				Actor.Create("gawall", true, { Owner = Neutral, Location = middle + CVec.New(x, y) })
			end
		end
	end
end

Gathers = function()
	local first, second = FirstGatherer.Location, SecondGatherer.Location

	PlaySteps("gathers", {
		{
			After = "two soldiers twelve cells apart had made a team and gathered",
			Act = function() Mission.Force("gathers") end,
			Until = function() return Mission.Local(1) end,
			Holds = function()
				local stayed = FirstGatherer.Location == first or SecondGatherer.Location == second
				return stayed and Away(FirstGatherer.Location, SecondGatherer.Location) <= 3
			end
		}
	})
end

LeaderFalls = function()
	local soldiers = { FirstLeaderless, SecondLeaderless }
	local starts = { FirstLeaderless.Location, SecondLeaderless.Location }
	local follower, fell

	PlaySteps("leader-falls", {
		{
			After = "two soldiers had made a team, and the one who stayed had been killed as the other set out",
			Act = function() Mission.Force("leaderless") end,
			Until = function()
				for i = 1, 2 do
					if follower == nil and soldiers[i].Location ~= starts[i] then
						follower, fell = soldiers[i], starts[3 - i]
						soldiers[3 - i].Kill()
					end
				end

				return Mission.Local(8)
			end,
			Holds = function() return follower ~= nil and not follower.IsDead and follower.Location == fell end
		}
	})
end

Scouts = function()
	local middle = Mission.Waypoint(1)
	local scouts = Player.GetPlayer("Scouts")
	local tank, out, back, outAgain

	-- As far as it could go is up to the wall on its way.
	local wentAllTheWay = function(from, to)
		return to ~= nil and to ~= from and WentStraight(from, to) and Away(to, middle) == Reach - 1
	end

	WallEachWay(middle, Reach)
	PlaySteps("scouts", {
		{
			After = "a team's tank had scouted from the middle of eight walls",
			Act = function() Mission.Force("scouts") end,
			Until = function()
				tank = tank or scouts.GetActorsByType("mtnk")[1]
				out = tank and tank.Location
				return Mission.Local(2)
			end,
			Holds = function() return wentAllTheWay(middle, out) end
		},
		{
			After = "it was sent back to the middle and had scouted again",
			Until = function()
				if Mission.Local(3) and back == nil then
					back = tank.Location
				end

				outAgain = tank.Location
				return Mission.Local(4)
			end,
			Holds = function() return back == middle and wentAllTheWay(back, outAgain) end
		}
	})
end

ScoutsShutIn = function()
	local post = Mission.Waypoint(2)

	WallIn(post, 1)
	GoesOnAtOnce("scouts-shut-in", "a tank that walls shut in had scouted", "walled", "Walled", "mtnk", 5,
		function(tank) return tank.Location == post end)
end

ScoutsByAir = function()
	GoesOnAtOnce("scouts-by-air", "a team's aircraft had scouted", "fliers", "Fliers", "orca", 9)
end

GoesOnIdling = function()
	GoesOnAtOnce("goes-on-idling", "a soldier's script had shown an idle picture", "idlers", "Idlers", "e1", 6)
end

Harvests = function()
	local miners = Player.GetPlayer("Miners")
	local miner, soldier, post, last
	local loads = 0
	local money = function() return miners.Cash + miners.Resources end

	-- A soldier whom the miner nudges out of its way stands beside its place.
	local stands = function() return Away(soldier.Location, post) <= 1 end

	PlaySteps("harvests", {
		{
			After = "a team of a miner and a soldier had come",
			Act = function() Mission.Force("miners") end,
			Until = function()
				miner, soldier = miners.GetActorsByType("harv")[1], miners.GetActorsByType("e1")[1]
				return miner ~= nil and soldier ~= nil
			end
		},
		{
			After = "the miner had brought its refinery two loads",
			Act = function() post, last = soldier.Location, money() end,
			Until = function()
				if money() > last then
					loads = loads + 1
				end

				last = money()
				return loads >= 2
			end,
			Holds = function() return stands() and not Mission.Local(7) end
		},
		{
			After = "the miner had been stopped and had brought its refinery a load again",
			Act = function()
				miner.Stop()
				last = money()
			end,
			Until = function() return money() > last end,
			Holds = function() return stands() and not Mission.Local(7) end
		},
		{
			After = "the miner was destroyed",
			Act = function() miner.Kill() end,
			Until = function() return Mission.Local(7) end,
			Holds = stands
		}
	})
end

SlaveStands = function()
	local post = Mission.Waypoint(6)

	GoesOnAtOnce("slave-stands", "a slave without a miner had taken the posture Harvest", "freed", "Freed", "slav", 10,
		function(slave) return Away(slave.Location, post) <= 1 end)
end

WaitsForOre = function()
	local since

	WallIn(Mission.Waypoint(7), 1)
	PlaySteps("waits-for-ore", {
		{
			After = "a miner that walls shut in off all ore had taken the posture Harvest half a minute before",
			Act = function()
				Mission.Force("stranded")
				since = DateTime.GameTime
			end,
			Until = function() return DateTime.GameTime - since >= DateTime.Seconds(30) end,
			Holds = function() return not Mission.Local(11) end
		}
	})
end

SlaveWorksOn = function()
	local enslavers = Player.GetPlayer("Enslavers")
	local post = Mission.Waypoint(8)
	local miner, taken, came, went, loaded
	local steps = {
		{
			After = "a deployed slave miner's slaves had come out",
			Until = function()
				return #Utils.Where(miner.Slaves, function(slave) return slave.IsInWorld end) > 0
			end
		},
		{
			After = "a team had taken one of them and had gone on past the posture Harvest",
			Act = function()
				Mission.Force("enslaved")
				taken = Mission.Carriers("enslaved-slave")[1]
				came = DateTime.GameTime
			end,
			Until = function()
				went = DateTime.GameTime
				return Mission.Local(12)
			end,
			Holds = function() return taken ~= nil and taken.SlaveMiner == miner and went - came <= AtOnce end
		},
		{
			After = "the slave that the team had taken had carried ore to its miner",
			Until = function()
				loaded = loaded or taken.Fullness > 0
				return loaded and taken.Fullness == 0
			end,
			Holds = function() return Mission.Carriers("enslaved-slave")[1] == taken end
		}
	}

	-- The deployed form lets its slaves out as it makes them, and the map's rules keep it where it is made. The ore lies
	-- east of the building, on enough cells that the slave that the team takes finds some whatever the others take.
	LayOre(post + CVec.New(6, -1), post + CVec.New(10, 3), function()
		miner = Actor.Create("yarefn", true, { Owner = enslavers, Location = post })
		PlaySteps("slave-works-on", steps)
	end)
end

WorldLoaded = function()
	TestMap.Start("mission-later-errands", { "gathers", "leader-falls", "scouts", "scouts-shut-in", "scouts-by-air",
		"goes-on-idling", "harvests", "slave-stands", "waits-for-ore", "slave-works-on" })
	TestMap.Look(Mission.Waypoint(1))

	-- The mission begins in the tick after the one that loads the script.
	Trigger.AfterDelay(1, function()
		Utils.Do({ Gathers, LeaderFalls, Scouts, ScoutsShutIn, ScoutsByAir, GoesOnIdling, Harvests, SlaveStands,
			WaitsForOre, SlaveWorksOn },
			function(case) case() end)
	end)
end
