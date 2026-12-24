--[[
   Regression test for the storms that the later campaigns' triggers start with the weather device's lightning,
   although neither anybody nor the map has the device (docs/design/mission-player.md). Runs by itself and writes its
   results to lua.log. Each case has a place of its own, too far from the others for any bolt of theirs to reach it.

   The cases:
     storms-at-place   a storm at a waypoint strikes the plant there as often as the device's numbers say, and its
                       other bolts strike a plant where the device's offsets put them, in as many volleys as they say;
                       a like plant where those offsets would put them taken the wrong way round is struck by none;
     storm-ends        once the storm's time is over nothing strikes any more: the plant that it struck has the same
                       health two seconds after the storm's end as five seconds later;
     strikes-once      a strike is one bolt on the plant at its waypoint, which takes one bolt's damage, and none
                       follow in the five seconds after it;
     hurts-everybody   a storm hurts the player's soldier and the enemy's alike where they stand at its waypoint, as
                       only a bolt that nobody fires does: on this map a bolt spares the side of whoever fires it;
     storm-somewhere   a storm over a random cell of the map keeps its trigger from nothing that it does next: the
                       trigger forces another, which springs.
]]

-- The actors that the map places.
-- luacheck: read globals StormedPlant ScatterPlant MirrorPlant EndingPlant StruckPlant OwnSoldier EnemySoldier

-- The storm's numbers, as the map's rules pin the device's, and what one bolt takes from a plant that it lands on, as
-- the map's weapons pin it.
local StormTicks = 143
local HitDelay = 19
local ScatterDelay = 7
local BoltDamage = 173

-- A storm strikes on each of its ticks and one more: its place once in every HitDelay + 1 of them, and a volley
-- around it once in every ScatterDelay + 1, as the device counts them.
local PlaceStrikes = math.floor((StormTicks + 1) / (HitDelay + 1))
local Volleys = math.floor((StormTicks + 1) / (ScatterDelay + 1))

-- Time enough after the end of a storm for the damage of its last bolts to have been dealt.
local AfterStorm = DateTime.Seconds(2)

-- How long nothing more may strike.
local Quiet = DateTime.Seconds(5)

-- How many ticks something has been struck on since now. A bolt is one, however many of its warheads deal damage.
local function CountStrikes(actor)
	local strikes = { Count = 0, Last = -1 }
	Trigger.OnDamaged(actor, function()
		if strikes.Last ~= DateTime.GameTime then
			strikes.Last = DateTime.GameTime
			strikes.Count = strikes.Count + 1
		end
	end)

	return strikes
end

Watch("storm-at-place")
local function StormsAtPlace()
	local near = CountStrikes(StormedPlant)
	local aside = CountStrikes(ScatterPlant)
	local mirrorHealth = MirrorPlant.Health
	local began

	PlaySteps("storms-at-place", {
		{
			After = "the storm at the plant had had its time",
			Act = function()
				began = DateTime.GameTime
				Mission.Force("storm-at-place")
			end,
			Until = function() return DateTime.GameTime >= began + StormTicks + AfterStorm end,
			Sprang = { ["storm-at-place"] = 1 },
			Holds = function()
				return near.Count == PlaceStrikes and aside.Count == Volleys and MirrorPlant.Health == mirrorHealth
			end
		}
	})
end

Watch("storm-ends")
local function StormEnds()
	local struck = CountStrikes(EndingPlant)
	local began, health, quietSince

	PlaySteps("storm-ends", {
		{
			After = "the storm had had its time",
			Act = function()
				began = DateTime.GameTime
				Mission.Force("storm-ends")
			end,
			Until = function() return DateTime.GameTime >= began + StormTicks + AfterStorm end,
			Sprang = { ["storm-ends"] = 1 },
			Holds = function() return struck.Count > 0 end
		},
		{
			After = "five more seconds had gone by",
			Act = function()
				health = EndingPlant.Health
				quietSince = DateTime.GameTime
			end,
			Until = function() return DateTime.GameTime >= quietSince + Quiet end,
			Holds = function() return EndingPlant.Health == health end
		}
	})
end

Watch("strike-once")
local function StrikesOnce()
	local struck = CountStrikes(StruckPlant)
	local quietSince

	PlaySteps("strikes-once", {
		{
			After = "a bolt had struck the plant",
			Act = function() Mission.Force("strike-once") end,
			Until = function() return struck.Count > 0 end,
			Sprang = { ["strike-once"] = 1 },
			Holds = function() return StruckPlant.MaxHealth - StruckPlant.Health == BoltDamage end
		},
		{
			After = "five more seconds had gone by",
			Act = function() quietSince = DateTime.GameTime end,
			Until = function() return DateTime.GameTime >= quietSince + Quiet end,
			Holds = function() return struck.Count == 1 end
		}
	})
end

Watch("hurts-everybody")
local function HurtsEverybody()
	PlaySteps("hurts-everybody", {
		{
			After = "both soldiers had been hurt",
			Act = function() Mission.Force("hurts-everybody") end,
			Until = function() return TestMap.IsHurt(OwnSoldier) and TestMap.IsHurt(EnemySoldier) end,
			Sprang = { ["hurts-everybody"] = 1 }
		}
	})
end

Watch("storm-somewhere", "after-storm")
local function StormSomewhere()
	PlaySteps("storm-somewhere", {
		{
			After = "a storm had begun somewhere",
			Act = function() Mission.Force("storm-somewhere") end,
			Sprang = { ["storm-somewhere"] = 1, ["after-storm"] = 1 }
		}
	})
end

WorldLoaded = function()
	TestMap.Start("mission-later-storms", {
		"storms-at-place", "storm-ends", "strikes-once", "hurts-everybody", "storm-somewhere"
	})

	TestMap.Look(Mission.Waypoint(1))

	-- The mission begins in the tick after the one that loads the script.
	Trigger.AfterDelay(1, function()
		Utils.Do({ StormsAtPlace, StormEnds, StrikesOnce, HurtsEverybody, StormSomewhere }, function(case) case() end)
	end)
end
