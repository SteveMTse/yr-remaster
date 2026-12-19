--[[
   What the slave miner's test maps share: the players and waits its cases use, the polls that watch a
   miner's slaves gather ore and unload it, and the checks on what becomes of those slaves once their miner
   deploys, dies or changes hands. A map lists this file after test-map.lua, whose TestMap it uses:

     LuaScript:
       Scripts: yr|scripts/test-map.lua, yr|scripts/slave-miner-test.lua, <map>.lua
]]

-- Tester owns the miners every case makes; Enemy kills them or takes one over, and Neutral is who a death no
-- player's unit caused frees its slaves to.
Tester = Player.GetPlayer("Tester")
Enemy = Player.GetPlayer("Enemy")
Neutral = Player.GetPlayer("Neutral")

-- Actors a script creates join the world only at the end of the tick, so a case that orders or checks one it
-- has just made waits this long first: an order given in the same tick is dropped.
SettleDelay = DateTime.Seconds(1)

-- A miner a case makes has its slaves out gathering and each carrying a load back well within this, so a case
-- waiting longer for work fails rather than going on for ever.
WorkTimeout = DateTime.Seconds(90)

-- Far longer than the four seconds these maps' rules give a miner to make a slave in place of one it lost.
RespawnTimeout = DateTime.Seconds(30)

-- Ticks between the looks that watch slaves' loads: often enough that no unload is missed, since a load dropped
-- and taken up again between two looks would pass unseen.
PollInterval = 5

-- Whether a cell in the area from `from` up to but not including `to` still holds ore: a cell with ore takes the
-- ore's terrain type.
AreaHoldsOre = function(from, to)
	for x = from.X, to.X - 1 do
		for y = from.Y, to.Y - 1 do
			if Map.TerrainType(CPos.New(x, y)) == "Ore" then
				return true
			end
		end
	end

	return false
end

-- Makes a miner of Tester's on cell, turned to facing when one is given.
CreateMiner = function(type, cell, facing)
	return Actor.Create(type, true, { Owner = Tester, Location = cell, Facing = facing })
end

-- A slave inside its miner, riding in it or waiting to go out again, is neither dead nor in the world.
IsInside = function(slave)
	return not slave.IsDead and not slave.IsInWorld
end

-- A slave out of its miner, gathering or carrying a load back, is in the world.
IsOut = function(slave)
	return slave.IsInWorld
end

Contains = function(actors, actor)
	for _, each in ipairs(actors) do
		if each == actor then
			return true
		end
	end

	return false
end

-- The same actors, each once, in any order: a case compares the slaves it took with the ones its miner has.
SameActors = function(a, b)
	if #a ~= #b then
		return false
	end

	for _, actor in ipairs(a) do
		if not Contains(b, actor) then
			return false
		end
	end

	return true
end

-- How many cells apart two cells are, counted along the longer of the two axes.
CellsApart = function(a, b)
	return math.max(math.abs(a.X - b.X), math.abs(a.Y - b.Y))
end

-- Calls onSetOff on the first tick that a slave of the miner stands `far` or more cells from it, with the number of
-- its slaves then standing by: out, empty-handed and still within two cells of it.
WhenSetOff = function(case, miner, far, onSetOff)
	TestMap.Poll(1, WorkTimeout, function()
		for _, slave in ipairs(miner.Slaves) do
			if IsOut(slave) and CellsApart(slave.Location, miner.Location) >= far then
				return true
			end
		end

		return false
	end, function()
		local standingBy = 0
		for _, slave in ipairs(miner.Slaves) do
			if IsOut(slave) and slave.Fullness == 0 and CellsApart(slave.Location, miner.Location) <= 2 then
				standingBy = standingBy + 1
			end
		end

		onSetOff(standingBy)
	end, function()
		TestMap.Report(case, false, "no slave of the " .. miner.Type .. " set off for its ore")
	end)
end

-- Calls onFound with the first of the miner's slaves that is out and for which test holds; a case whose slave
-- never shows itself fails after WorkTimeout.
WhenSlave = function(case, miner, test, waitedFor, onFound)
	local found = nil

	TestMap.Poll(PollInterval, WorkTimeout, function()
		for _, slave in ipairs(miner.Slaves) do
			if slave.IsInWorld and test(slave) then
				found = slave
				return true
			end
		end

		return false
	end, function() onFound(found) end, function()
		TestMap.Report(case, false, "no slave of the " .. miner.Type .. " " .. waitedFor)
	end)
end

WhenCarrying = function(case, miner, onFound)
	WhenSlave(case, miner, function(slave) return slave.Fullness > 0 end, "gathered ore", onFound)
end

WhenFull = function(case, miner, onFound)
	WhenSlave(case, miner, function(slave) return slave.Fullness == 100 end, "filled up", onFound)
end

-- Calls onAll with the miner's slaves once it has any and test holds for every one of them.
WhenAll = function(case, miner, test, waitedFor, onAll)
	TestMap.Poll(PollInterval, WorkTimeout, function()
		local slaves = miner.Slaves
		if #slaves == 0 then
			return false
		end

		for _, slave in ipairs(slaves) do
			if not test(slave) then
				return false
			end
		end

		return true
	end, function() onAll(miner.Slaves) end, function()
		TestMap.Report(case, false, "the " .. miner.Type .. "'s slaves never " .. waitedFor)
	end)
end

-- Calls onUnload with each living slave whenever its load has dropped since the last look, which is that slave
-- unloading. The loads are read once now, so the first drop is measured against them; the returned function ends
-- the watch, and a look already waiting for its turn then does nothing at all.
WatchUnloads = function(slaves, onUnload)
	local stopped = false
	local lastLoads = { }

	for _, slave in ipairs(slaves) do
		lastLoads[slave] = slave.Fullness
	end

	local function Look()
		if stopped then
			return
		end

		for _, slave in ipairs(slaves) do
			if not slave.IsDead then
				if slave.Fullness < lastLoads[slave] then
					onUnload(slave)
				end

				lastLoads[slave] = slave.Fullness
			end
		end

		Trigger.AfterDelay(PollInterval, Look)
	end

	Trigger.AfterDelay(PollInterval, Look)

	return function() stopped = true end
end

-- What a form of the slave miner becomes when it deploys or undeploys: an smin deploys into a yarefn, and every
-- deployed form, a map's own among them, undeploys into an smin.
local function OtherForm(type)
	if type == "smin" then
		return "yarefn"
	end

	return "smin"
end

-- Calls onTransformed with the miner's other form once the miner is gone and an actor of that form, its owner's,
-- stands near the cell it transformed at: the type into names, or OtherForm's for the forms it knows. The owner and
-- the type are taken now, while the miner still lives: once it is dead there is no actor left to ask.
WhenTransformed = function(case, miner, cell, onTransformed, into)
	local owner = miner.Owner
	local from = miner.Type
	into = into or OtherForm(from)
	local transformed = nil

	TestMap.Poll(DateTime.Seconds(1), WorkTimeout, function()
		if not miner.IsDead then
			return false
		end

		for _, actor in ipairs(owner.GetActorsByType(into)) do
			if math.abs(actor.Location.X - cell.X) <= 4 and math.abs(actor.Location.Y - cell.Y) <= 4 then
				transformed = actor
				return true
			end
		end

		return false
	end, function() onTransformed(transformed) end, function()
		TestMap.Report(case, false, "the " .. from .. " never became a " .. into)
	end)
end

-- Orders the smin to the cell, from which no slave can reach ore, and passes the case once it stands there with every
-- one of its slaves aboard.
TakesSlavesAlong = function(case, miner, cell, passed, onDone)
	local slaves = miner.Slaves
	miner.Move(cell)

	TestMap.WaitFor(case, function()
		if miner.Location ~= cell then
			return false
		end

		for _, slave in ipairs(slaves) do
			if not IsInside(slave) or not Contains(miner.Slaves, slave) then
				return false
			end
		end

		return SameActors(slaves, miner.Slaves)
	end, WorkTimeout, function()
		TestMap.Report(case, true, passed)
		Clear(slaves)
		Clear({ miner })
		onDone()
	end, "the slaves never all followed the smin in")
end

-- What is wrong with slaves freed as ordinary infantry: nil when every one of them is out, the owner's, without
-- a miner and without a load, and takes orders again. The first problem in the order checked is reported, so a
-- case says what it saw.
FreedProblem = function(slaves, owner)
	for _, slave in ipairs(slaves) do
		if slave.IsDead then
			return "a slave died"
		elseif not slave.IsInWorld then
			return "a slave is still inside"
		elseif slave.Owner ~= owner then
			return "a slave is " .. slave.Owner.InternalName .. "'s"
		elseif slave.SlaveMiner ~= nil then
			return "a slave still has its miner"
		elseif slave.Fullness > 0 then
			return "a slave kept its load"
		elseif not slave.AcceptsOrder("Move") then
			return "a slave still turns orders away"
		end
	end

	return nil
end

-- What is wrong with slaves that stay their miner's: nil when every one of them is alive, the owner's and works
-- for the miner, which has all of them as its own, and none takes an order from a player or a bot.
LinkProblem = function(slaves, miner, owner)
	for _, slave in ipairs(slaves) do
		if slave.IsDead then
			return "a slave died"
		elseif slave.Owner ~= owner then
			return "a slave is " .. slave.Owner.InternalName .. "'s"
		elseif slave.SlaveMiner ~= miner then
			return "a slave left its miner"
		elseif slave.AcceptsOrder("Move") then
			return "a slave takes orders"
		end
	end

	if not SameActors(miner.Slaves, slaves) then
		return "the miner's slaves are not the ones it had"
	end

	return nil
end

-- Destroys what is still standing, so a case that has passed leaves no slaves gathering behind it.
Clear = function(actors)
	for _, actor in ipairs(actors) do
		if not actor.IsDead then
			actor.Destroy()
		end
	end
end
