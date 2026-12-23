--[[
   Regression test for what a house that guards its area does with its miners (docs/design/mission-player.md, the
   postures and the edge cases); mission-teams has a sentry that guards its area.

   It plays itself. Run
     tools/testmaps/run_test_map.py mission-guarding-miners
   which starts the game on this map and prints the "TEST mission-guarding-miners" lines of the lua log. Both houses
   guard their areas, so that their units take the posture AreaGuard. The cases run at once, each at a place and with a
   house of its own:
     slaves-follow-their-miner   a slave miner lets its slaves out by a field, and they bring it ore; an enemy takes it
                                 over with its slaves and gives them back, and they work on. It drives to another field,
                                 far off, and lets them out there: they bring it ore from there, and neither it nor any
                                 of them goes back to where they first stood idle. An enemy runs past it there: it
                                 follows the enemy a little, comes back, and works on. Sold, it frees its slaves to its
                                 own house: they stay where they are freed, and one that a script walks off goes back
                                 there. A slave that has a miner goes back to work whenever it is idle, before its
                                 posture could send it anywhere, so where a slave guards shows only once it is freed;
     miner-works-far-off         a miner that has stood idle south of its refinery is sent to harvest a field east of
                                 it: it brings its refinery two loads, and never comes back near where it stood. A
                                 miner is never idle while it works, so only the leash could call it back, which calls
                                 back none but one that follows an enemy.
]]

-- Where the slave miner stands by each of its fields, and how far its slaves go from it: the map's rules have them
-- look for ore within ten cells.
local FirstField = CPos.New(70, 0)
local SecondField = CPos.New(100, 0)
local SlaveReach = 12

-- The enemy runs from beside the slave miner at its second field to thirty cells south of there. The miner follows it
-- no farther from where it works than a cell beyond the four that it looks around itself, which the map's rules pin,
-- and what it covers before its leash is looked at again.
local RunnerStart = CPos.New(97, 0)
local RunnerGoal = CPos.New(97, 30)
local ChaseBound = 10

-- So long after the sale a slave that went back to where it first stood idle, thirty cells off, would be on its way.
local FreedSettle = DateTime.Seconds(2)

-- How many cells a script walks a freed slave off.
local WalkOff = 6

-- Where the miner first stands, south of its refinery, and the corner of its field, east of the refinery. A miner that
-- has never been to a refinery looks for ore around itself, so the field lies within its reach from there.
local MinerPost = CPos.New(62, 44)
local MinerField = CPos.New(74, 29)

-- Within so many cells of where it first stood, the miner would have come back; its refinery's dock is farther.
local NearPost = 6

-- The ore of a field lies on the sixteen cells east of where the slave miner stands, out of its way.
local function LayField(miner, onLaid)
	LayOre(miner + CVec.New(6, -1), miner + CVec.New(10, 3), onLaid)
end

SlavesFollowTheirMiner = function()
	local enslavers, runners = Player.GetPlayer("Enslavers"), Player.GetPlayer("Runners")
	local miner, last, left, strayed, workSpot, farthest, back, freed, sold, walker, freedAt, walked
	local money = function() return enslavers.Cash + enslavers.Resources end
	local function SlaveFarFrom(cell)
		return Utils.Any(miner.Slaves, function(slave)
			return slave.IsInWorld and (slave.Location - cell).Length > SlaveReach
		end)
	end

	local function IsHeldBy(player)
		return miner.Owner == player and Utils.All(miner.Slaves, function(slave) return slave.Owner == player end)
	end

	local steps = {
		{
			After = "a slave miner had let its slaves out by a field, and they had brought it ore",
			Act = function() last = money() end,
			Until = function() return money() > last end
		},
		{
			After = "an enemy had taken it over with its slaves as they worked",
			Act = function() miner.Owner = runners end,
			Until = function() return IsHeldBy(runners) end
		},
		{
			After = "the enemy had given them back, and the slaves had brought their miner ore again",
			Act = function()
				miner.Owner = enslavers
				last = money()
			end,
			Until = function() return IsHeldBy(enslavers) and money() > last end
		},
		{
			After = "it had driven to another field, far off, and its slaves had come along",
			Act = function() miner.Move(SecondField) end,
			Until = function() return (miner.Location - SecondField).Length <= 1 and not SlaveFarFrom(SecondField) end
		},
		{
			After = "its slaves had brought it ore from there, and neither it nor any of them had gone back",
			Act = function()
				last = money()
				left, strayed = false, false
			end,
			Until = function()
				left = left or (miner.Location - SecondField).Length > 2

				-- The slaves work by the second field, and not at the first, which still has ore.
				strayed = strayed or SlaveFarFrom(SecondField)
				return money() > last
			end,
			Holds = function() return not left and not strayed end
		},
		{
			After = "an enemy had run past it: it had followed the enemy a little, had come back, and its slaves had"
				.. " brought it ore again",
			Act = function()
				workSpot = miner.Location
				farthest, back = 0, false
				Actor.Create("engineer", true, { Owner = runners, Location = RunnerStart }).Move(RunnerGoal)
			end,
			Until = function()
				local cells = (miner.Location - workSpot).Length
				farthest = math.max(farthest, cells)
				if not back and farthest >= 3 and cells <= 2 then
					back = true
					last = money()
				end

				return farthest > ChaseBound or (back and money() > last)
			end,
			Holds = function() return farthest <= ChaseBound end
		},
		{
			After = "it had been sold, and its slaves, freed to its house, had stayed where they were freed",
			Act = function()
				freed = miner.Slaves
				miner.Sell()
				sold = DateTime.GameTime
			end,
			-- A slave that was inside the miner walks from the miner's middle to a cell of its own, which takes a while at a
			-- soldier's pace; one that strays passes beyond the slaves' reach on its way.
			Until = function()
				return DateTime.GameTime - sold >= FreedSettle and Utils.All(freed, function(slave)
					return slave.IsInWorld and slave.SlaveMiner == nil
						and (slave.IsIdle or (slave.Location - SecondField).Length > SlaveReach)
				end)
			end,
			Holds = function()
				return Utils.All(freed, function(slave)
					return slave.IsIdle and (slave.Location - SecondField).Length <= SlaveReach
				end)
			end
		},
		{
			After = "one of them, walked off by a script, had gone back to where it was freed",
			Act = function()
				walker = freed[1]
				freedAt = walker.Location
				walked = false
				walker.Move(freedAt + CVec.New(0, WalkOff))
			end,
			Until = function()
				local cells = (walker.Location - freedAt).Length
				walked = walked or cells >= WalkOff - 1
				return walked and walker.IsIdle and cells <= 2
			end
		}
	}

	LayField(FirstField, function()
		LayField(SecondField, function()
			miner = Actor.Create("smin", true, { Owner = enslavers, Location = FirstField })
			PlaySteps("slaves-follow-their-miner", steps)
		end)
	end)
end

MinerWorksFarOff = function()
	local diggers = Player.GetPlayer("Diggers")
	local miner = Actor.Create("harv", true, { Owner = diggers, Location = MinerPost })
	local loads, last, away, back = 0, nil, false, false
	local money = function() return diggers.Cash + diggers.Resources end
	PlaySteps("miner-works-far-off", {
		{
			After = "a miner had stood idle south of its refinery",
			Until = function() return miner.IsInWorld and miner.IsIdle end
		},
		{
			After = "it had been sent to harvest a field east of its refinery, and had brought the refinery two loads",
			Act = function()
				last = money()
				LayOre(MinerField, MinerField + CVec.New(4, 4), function() miner.FindResources() end)
			end,
			Until = function()
				local cells = (miner.Location - MinerPost).Length
				away = away or cells > NearPost
				back = back or (away and cells <= NearPost)
				if money() > last then
					loads = loads + 1
					last = money()
				end

				return loads >= 2
			end,
			Holds = function() return away and not back end
		}
	})
end

WorldLoaded = function()
	TestMap.Start("mission-guarding-miners", { "slaves-follow-their-miner", "miner-works-far-off" })
	TestMap.Look(FirstField)

	-- The mission begins in the tick after the one that loads the script.
	Trigger.AfterDelay(1, function()
		SlavesFollowTheirMiner()
		MinerWorksFarOff()
	end)
end
