--[[
   Plays a mission of the campaign to its end by itself, for tools/testmaps/play_mission.py, which writes the plan
   that this script reads:
     Plan = {
       Map = the name of the run's copy of the mission, End = "wins" or "loses", Player = the player's house,
       Guarded = { ID, ... },
       Tasks = { { Trigger = ID, Events = { { Kind = "destroyed", House = ..., Type = ... }, ... } }, ... }
     }
   The tasks are the triggers that lead to the end. While one of them looks at its events, the driver brings those
   about: it lands tanks beside whatever has to go, sends a soldier to where somebody has to come, puts up what has to
   be built, and clicks on whom the player has to select. What its tanks can't get at or can't destroy in time it
   kills, and says so: this shows that a mission can be ended the way that its triggers mean, not that a person's army
   is strong enough for it. For the same reason no enemy comes near what the player mustn't lose: the triggers of
   `Guarded` wait for its end. What the player has to lose it kills without tanks, which would only be more of theirs.
]]

local TankType = "apoc"
local ScoutType = "e1"
local PlantType = "gapowr"
local TanksPerStrike = 3
local StrikesAtOnce = 6
local StrikeTime = DateTime.Seconds(25)
local ScoutTime = DateTime.Seconds(30)
local LookInterval = DateTime.Seconds(1)
local ReportInterval = DateTime.Minutes(1)
local GuardRange = WDist.FromCells(10)

local Human
local Foe
local Strikes = { }
local Scouts = { }
local Withheld = { }
local Built = { }
local Helped = 0
local KeptOff = 0
local Clicks = 0

local function Say(text)
	print("PLAY " .. DateTime.GameTime .. ": " .. text)
end

local function Stands(actor)
	return not actor.IsDead and actor.IsInWorld
end

local function IsBuilding(actor)
	return actor.HasProperty("Sell") or actor.HasProperty("StartBuildingRepairs")
end

local function IsOnMap(cell)
	local place = Map.CenterOfCell(cell)
	local first = Map.TopLeft
	local last = Map.BottomRight
	return place.X > first.X and place.X < last.X and place.Y - place.Z > first.Y and place.Y - place.Z < last.Y
end

local function IsFreeLand(cell)
	if not IsOnMap(cell) then
		return false
	end

	local terrain = Map.TerrainType(cell)
	return terrain ~= "Water" and terrain ~= "Cliff" and terrain ~= "Impassable"
		and #Map.ActorsInCircle(Map.CenterOfCell(cell), WDist.New(700)) == 0
end

-- Up to `count` free cells in the square rings around a cell, the nearest first.
local function FreeCells(center, nearest, farthest, count)
	local found = { }
	for ring = nearest, farthest do
		for x = -ring, ring, 2 do
			for _, y in ipairs({ -ring, ring }) do
				for _, step in ipairs({ CVec.New(x, y), CVec.New(y, x) }) do
					local cell = center + step
					if #found < count and IsFreeLand(cell) then
						found[#found + 1] = cell
					end
				end
			end
		end
	end

	return found
end

local function IsUnderAttack(target)
	return Utils.Any(Strikes, function(strike) return strike.Target == target end)
end

-- What the player has isn't struck in a mission that they are to win, as some triggers wait for its loss too.
local function IsSpared(target)
	return Plan.End == "wins" and target.Owner == Human
end

-- By the player's tanks, unless it is the player's own or has to be another house's doing: then it dies at once, as by
-- that house or by one that is no friend of the player's.
local function Strike(target, by)
	if IsSpared(target) or not Stands(target) then
		return
	end

	if target.Owner == Human or (by ~= nil and by ~= Human) then
		Mission.Kill(target, by or Foe)
		return
	end

	if #Strikes >= StrikesAtOnce or IsUnderAttack(target) then
		return
	end

	local tanks = { }
	for _, cell in ipairs(FreeCells(target.Location, 3, 7, TanksPerStrike)) do
		local tank = Actor.Create(TankType, true, { Owner = Human, Location = cell })
		tank.Attack(target, true, true)
		tanks[#tanks + 1] = tank
	end

	Strikes[#Strikes + 1] = { Target = target, Tanks = tanks, Since = DateTime.GameTime }
end

-- Ends the strikes that are over, and helps those that take too long or whose tanks are lost.
local function LookAfterStrikes()
	Strikes = Utils.Where(Strikes, function(strike)
		local isOver = not Stands(strike.Target)
		local hasFailed = not Utils.Any(strike.Tanks, Stands) or DateTime.GameTime - strike.Since > StrikeTime
		if not isOver and hasFailed then
			Helped = Helped + 1
			Mission.Kill(strike.Target, Human)
			isOver = true
		end

		if isOver then
			Utils.Do(Utils.Where(strike.Tanks, Stands), function(tank) tank.Destroy() end)
		end

		return not isOver
	end)
end

local function StrikeAll(actors, isWanted, by)
	Utils.Do(actors, function(actor)
		if actor.HasProperty("Health") and Stands(actor) and isWanted(actor) then
			Strike(actor, by)
		end
	end)
end

local function StrikeHouse(name, isWanted)
	if name ~= nil then
		StrikeAll(Player.GetPlayer(name).GetActors(), isWanted)
	end
end

local function Anything()
	return true
end

local function IsUnit(actor)
	return actor.HasProperty("Move")
end

-- Whom a building holds, as a bio reactor does, isn't in the world: the building has to go first.
local function IsOrHoldsUnit(actor)
	return IsUnit(actor) or (actor.HasProperty("HasPassengers") and actor.HasPassengers)
end

-- Puts a building up beside something of a house's.
local function PutUp(house, type)
	if house == nil then
		return
	end

	local owner = Player.GetPlayer(house)
	local key = house .. " " .. type
	if Built[key] ~= nil and Stands(Built[key]) then
		return
	end

	local own = Utils.Where(owner.GetActors(), function(actor) return actor.HasProperty("Health") and Stands(actor) end)
	if #own == 0 then
		return
	end

	local cells = FreeCells(Utils.Random(own).Location, 3, 7, 1)
	if #cells > 0 then
		Built[key] = Actor.Create(type, true, { Owner = owner, Location = cells[1] })
		Say("puts up " .. key)
	end
end

-- Whether the player is to lose everything now, which one more soldier of theirs would only put off.
local function IsToLoseAll()
	return Plan.End == "loses" and Utils.Any(Plan.Tasks, function(task)
		return Mission.IsEnabled(task.Trigger) and Utils.Any(task.Events, function(event)
			return event.House == Plan.Player and (event.Kind == "all-destroyed" or event.Kind == "all-units-destroyed" or
				event.Kind == "all-land-units-destroyed")
		end)
	end)
end

-- Sends a soldier to one of the trigger's cells, and another to the next one if his coming wasn't enough: he may not
-- get there, or a variable that the trigger waits for as well may not have been set yet.
local function SendScout(trigger, house)
	local cells = Mission.Cells(trigger)
	if #cells == 0 then
		if Scouts[trigger] == nil then
			Scouts[trigger] = { Sent = 0 }
			Say("knows no way into what carries the tag of " .. trigger)
		end

		return
	end

	local last = Scouts[trigger] or { Sent = 0 }
	if last.Actor ~= nil and Stands(last.Actor) then
		if not last.Actor.IsIdle and DateTime.GameTime - last.Since < ScoutTime then
			return
		end

		last.Actor.Destroy()
	end

	local owner = Human
	if house ~= nil then
		owner = Player.GetPlayer(house)
	end

	if owner == Human and IsToLoseAll() then
		if Withheld[trigger] == nil then
			Withheld[trigger] = true
			Say("sends nobody to " .. trigger .. ", as the player is to lose all")
		end

		return
	end

	local cell = cells[last.Sent % #cells + 1]
	local scout = Actor.Create(ScoutType, true, { Owner = owner, Location = FreeCells(cell, 1, 4, 1)[1] or cell })
	scout.Move(cell)
	Scouts[trigger] = { Actor = scout, Sent = last.Sent + 1, Since = DateTime.GameTime }
end

-- Clicks on one after the other, and again on the first, as the trigger may have looked away as he was selected.
local function SelectCarrier(trigger)
	local standing = Utils.Where(Mission.Carriers(trigger), Stands)
	if #standing > 0 then
		Clicks = Clicks + 1
		standing[Clicks % #standing + 1].Select()
	end
end

local BringAbout = {
	["destroyed"] = function(task) StrikeAll(Mission.Carriers(task.Trigger), Anything) end,
	["type-gone"] = function(_, event)
		Utils.Do(Player.GetPlayers(Anything), function(player)
			StrikeAll(player.GetActorsByType(event.Type), Anything)
		end)
	end,
	["all-destroyed"] = function(_, event) StrikeHouse(event.House, Anything) end,
	["all-buildings-destroyed"] = function(_, event) StrikeHouse(event.House, IsBuilding) end,
	["all-units-destroyed"] = function(_, event) StrikeHouse(event.House, IsOrHoldsUnit) end,
	["entered-by"] = function(task, event) SendScout(task.Trigger, event.House) end,
	["selected-by-player"] = function(task) SelectCarrier(task.Trigger) end,
	["building-exists"] = function(_, event) PutUp(event.House, event.Type) end,
	["full-power"] = function(_, event) PutUp(event.House, PlantType) end
}

BringAbout["destroyed-by-anyone"] = BringAbout["destroyed"]
BringAbout["destroyed-not-infiltrated"] = BringAbout["destroyed"]
BringAbout["attacked-by"] = function(task, event)
	local by = nil
	if event.House ~= nil then
		by = Player.GetPlayer(event.House)
	end

	StrikeAll(Mission.Carriers(task.Trigger), Anything, by)
end
BringAbout["attacked-by-anyone"] = BringAbout["destroyed"]
BringAbout["quarter-health"] = BringAbout["destroyed"]
BringAbout["all-land-units-destroyed"] = BringAbout["all-units-destroyed"]
BringAbout["no-factories-left"] = BringAbout["all-buildings-destroyed"]

local function KeepEnemiesOff()
	Utils.Do(Plan.Guarded, function(trigger)
		Utils.Do(Utils.Where(Mission.Carriers(trigger), Stands), function(carrier)
			local enemies = Map.ActorsInCircle(carrier.CenterPosition, GuardRange, function(actor)
				return IsUnit(actor) and actor.HasProperty("Health") and Human.IsAlliedWith(carrier.Owner)
					and not Human.IsAlliedWith(actor.Owner) and not actor.Owner.IsNonCombatant and Stands(actor)
			end)
			KeptOff = KeptOff + #enemies
			Utils.Do(enemies, function(enemy) Mission.Kill(enemy, Human) end)
		end)
	end)
end

local function Look()
	LookAfterStrikes()
	KeepEnemiesOff()
	Utils.Do(Plan.Tasks, function(task)
		if Mission.IsEnabled(task.Trigger) then
			Utils.Do(task.Events, function(event)
				local bringAbout = BringAbout[event.Kind]
				if bringAbout ~= nil then
					bringAbout(task, event)
				end
			end)
		end
	end)

	if not TestMap.HasResult(Plan.End) then
		Trigger.AfterDelay(LookInterval, Look)
	end
end

local function ReportWaiting()
	local waiting = { }
	for _, task in ipairs(Plan.Tasks) do
		if Mission.IsEnabled(task.Trigger) then
			waiting[#waiting + 1] = task.Trigger
		end
	end

	Say(#waiting .. " wait: " .. table.concat(waiting, " "))
	Trigger.AfterDelay(ReportInterval, ReportWaiting)
end

local function EndsWith(what)
	return function()
		TestMap.Report(Plan.End, what == Plan.End, "it " .. what .. ", and " .. Helped ..
			" targets needed help, " .. KeptOff .. " enemies were kept off")
	end
end

WorldLoaded = function()
	Human = Player.GetPlayer(Plan.Player)
	Foe = Player.GetPlayers(function(player) return not player.IsAlliedWith(Human) and not player.IsNonCombatant end)[1]
	TestMap.Start(Plan.Map, { "begins", Plan.End })
	Trigger.OnPlayerWon(Human, EndsWith("wins"))
	Trigger.OnPlayerLost(Human, EndsWith("loses"))
	Utils.Do(Plan.Tasks, function(task)
		Mission.OnSprung(task.Trigger, function() Say("sprang " .. task.Trigger) end)
	end)

	Trigger.AfterDelay(DateTime.Seconds(5), function()
		TestMap.Report("begins", true, #Human.GetActors() .. " actors are the player's")
	end)

	Look()
	ReportWaiting()
end
