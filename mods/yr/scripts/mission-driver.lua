--[[
   Plays a mission of the campaign to its end by itself, for tools/testmaps/play_mission.py, which writes the plan
   that this script reads:
     Plan = {
       Map = the name of the run's copy of the mission, End = "wins" or "loses", Player = the player's house,
       Commanded = { the other houses that the player commands, ... },
       Guarded = { ID, ... }, Never = { ID, ... }, Stages = { { ID, ... }, ... },
       Triggers = {
         { Id = ID, Repeats = true, WokenBy = { ID, ... },
           Events = { { Kind = "destroyed", House = ..., Type = ..., Local = ..., By = { ID, ... } }, ... } }, ...
       }
     }
   A stage is over as soon as one of its triggers has sprung: each before the last gives the player a goal or shows one
   to be reached, and the last ends the mission. `Never` are the goals' triggers that nothing has spring at the run's
   difficulty. `Triggers` are all that lead to a stage's, each with the triggers that wake it (`WokenBy`) or that bring
   one of its events about (`By`).
   The driver looks once a second what the stage's triggers need: those that sleep have to be woken, those that wait for
   other triggers need these to spring, and what else they wait for it brings about itself: it lands tanks beside
   whatever has to go, sends a soldier to where somebody has to come, puts up what has to be built, and clicks on whom
   the player has to select. What its tanks can't get at or can't destroy in time it kills, and says so: this shows that
   a mission can be ended the way that its triggers mean, not that a person's army is strong enough for it. For the
   same reason no enemy comes near what the player mustn't lose: the triggers of `Guarded` wait for its end. In a
   mission that they are to win it touches nothing of theirs, not even where a trigger waits for its loss, which is for
   the enemy to bring about; and they have a thing that nothing can harm, as their army, which nobody leads, may be gone
   before the end. What they have to lose in the other kind it kills without tanks, which would only be more of theirs.
]]

local TankType = "apoc"
local ScoutType = "e1"
local PlantType = "gapowr"
local WitnessType = "play.witness"
local TanksPerStrike = 3
local StrikesAtOnce = 6
local StrikeTime = DateTime.Seconds(25)
local ScoutTime = DateTime.Seconds(30)
local LookInterval = DateTime.Seconds(1)
local ReportInterval = DateTime.Minutes(1)
local GuardRange = WDist.FromCells(10)
local FarthestLand = 60
local Patience = DateTime.Minutes(12)

local Human
local Foe
local Stage = 1
local LastSprung = 0
local Triggers = { }
local Waiting = { }
local HasSprung = { }
local Missed = 0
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
					if IsFreeLand(cell) then
						found[#found + 1] = cell
						if #found == count then
							return found
						end
					end
				end
			end
		end
	end

	return found
end

-- Whether a person gives a house's units their orders.
local function IsPersons(owner)
	return owner == Human or Utils.Any(Plan.Commanded, function(name) return owner == Player.GetPlayer(name) end)
end

local function IsUnderAttack(target)
	return Utils.Any(Strikes, function(strike) return strike.Target == target end)
end

local function IsSpared(target)
	return Plan.End == "wins" and IsPersons(target.Owner)
end

-- By the player's tanks, unless it is the player's own or has to be another house's doing: then it dies at once, as by
-- that house or by one that is no friend of the player's.
local function Strike(target, by)
	if IsSpared(target) or not Stands(target) then
		return
	end

	if IsPersons(target.Owner) or (by ~= nil and by ~= Human) then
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

-- Puts something up on the nearest free land to something of a house's; nil where there is none or the house has
-- nothing.
local function PutUp(owner, type)
	local own = Utils.Where(owner.GetActors(), function(actor) return actor.HasProperty("Health") and Stands(actor) end)
	if #own == 0 then
		return nil
	end

	local cells = FreeCells(Utils.Random(own).Location, 3, FarthestLand, 1)
	if #cells == 0 then
		return nil
	end

	Say("puts up " .. owner.InternalName .. " " .. type)
	return Actor.Create(type, true, { Owner = owner, Location = cells[1] })
end

-- Has a house own something of a type, for as long as a trigger waits for it.
local function Provide(house, type)
	if house == nil then
		return
	end

	local key = house .. " " .. type
	if Built[key] == nil or not Stands(Built[key]) then
		Built[key] = PutUp(Player.GetPlayer(house), type)
	end
end

-- Gives a house one more plant at each look, until it has the power that it uses.
local function Power(house)
	local owner = Player.GetPlayer(house)
	if owner.PowerProvided < owner.PowerDrained then
		PutUp(owner, PlantType)
	end
end

-- Whether the player is to lose everything now, which one more soldier of theirs would only put off.
local function IsToLoseAll()
	return Plan.End == "loses" and Utils.Any(Waiting, function(trigger)
		return Utils.Any(Triggers[trigger].Events, function(event)
			return event.House == Plan.Player and (event.Kind == "all-destroyed" or event.Kind == "all-units-destroyed" or
				event.Kind == "all-land-units-destroyed")
		end)
	end)
end

-- Sends a soldier to one of the trigger's cells, and another to the next one if his coming wasn't enough: he may not
-- get there, or something else that the trigger waits for as well may not have come about yet.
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

-- Has the player see a carrier: with the eyes of a soldier beside one after the other.
local function Discover(trigger)
	local standing = Utils.Where(Mission.Carriers(trigger), Stands)
	local last = Scouts[trigger] or { Sent = 0 }
	if #standing == 0 or (last.Actor ~= nil and DateTime.GameTime - last.Since < ScoutTime) then
		return
	end

	if last.Actor ~= nil and Stands(last.Actor) then
		last.Actor.Destroy()
	end

	local cells = FreeCells(standing[last.Sent % #standing + 1].Location, 1, FarthestLand, 1)
	local scout = nil
	if #cells > 0 then
		scout = Actor.Create(ScoutType, true, { Owner = Human, Location = cells[1] })
	end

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
	["destroyed"] = function(trigger) StrikeAll(Mission.Carriers(trigger), Anything) end,
	["type-gone"] = function(_, event)
		Utils.Do(Player.GetPlayers(Anything), function(player)
			StrikeAll(player.GetActorsByType(event.Type), Anything)
		end)
	end,
	["building-gone"] = function(_, event)
		StrikeHouse(event.House, function(actor) return actor.Type == event.Type end)
	end,
	["all-destroyed"] = function(_, event) StrikeHouse(event.House, Anything) end,
	["all-buildings-destroyed"] = function(_, event) StrikeHouse(event.House, IsBuilding) end,
	["all-units-destroyed"] = function(_, event) StrikeHouse(event.House, IsOrHoldsUnit) end,
	["entered-by"] = function(trigger, event) SendScout(trigger, event.House) end,
	["selected-by-player"] = SelectCarrier,
	["discovered-by-player"] = Discover,
	["building-exists"] = function(_, event) Provide(event.House, event.Type) end,
	["type-exists"] = function(_, event) Provide(Plan.Player, event.Type) end,
	["full-power"] = function(_, event) Power(event.House) end
}

BringAbout["destroyed-by-anyone"] = BringAbout["destroyed"]
BringAbout["destroyed-not-infiltrated"] = BringAbout["destroyed"]
BringAbout["attacked-by"] = function(trigger, event)
	local by = nil
	if event.House ~= nil then
		by = Player.GetPlayer(event.House)
	end

	StrikeAll(Mission.Carriers(trigger), Anything, by)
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

-- Whether an event is as its trigger wants it, as far as the driver can tell.
local function IsMet(event)
	return event.Local ~= nil and Mission.Local(event.Local) == (event.Kind == "local-set")
end

-- Has a trigger spring. What other triggers bring about comes first, as what the driver does itself may count for
-- nothing until these have set their variables.
local function Want(trigger, asked)
	if asked[trigger] then
		return
	end

	asked[trigger] = true
	local task = Triggers[trigger]
	if not Mission.IsEnabled(trigger) then
		if task.Repeats or not HasSprung[trigger] then
			Utils.Do(task.WokenBy, function(waker) Want(waker, asked) end)
		end

		return
	end

	Waiting[#Waiting + 1] = trigger
	local isForOthers = false
	Utils.Do(task.Events, function(event)
		if #event.By > 0 and not IsMet(event) then
			isForOthers = true
			Utils.Do(event.By, function(cause) Want(cause, asked) end)
		end
	end)

	if isForOthers then
		return
	end

	Utils.Do(task.Events, function(event)
		local bringAbout = BringAbout[event.Kind]
		if bringAbout ~= nil then
			bringAbout(trigger, event)
		end
	end)
end

-- Comes to the next stage once this one is over, or if nothing new has sprung for longer than any trigger waits.
local function GoOn()
	while Stage < #Plan.Stages do
		local ends = Plan.Stages[Stage]
		if not Utils.Any(ends, function(trigger) return HasSprung[trigger] end) then
			if DateTime.GameTime - LastSprung < Patience then
				return
			end

			Say("goes on without " .. table.concat(ends, " or "))
			Missed = Missed + 1
		end

		Stage = Stage + 1
		LastSprung = DateTime.GameTime
		Say("comes to stage " .. Stage .. " of " .. #Plan.Stages)
	end
end

local function Look()
	GoOn()
	LookAfterStrikes()
	KeepEnemiesOff()
	Waiting = { }
	local asked = { }
	Utils.Do(Plan.Stages[Stage], function(trigger) Want(trigger, asked) end)

	if not TestMap.HasResult(Plan.End) then
		Trigger.AfterDelay(LookInterval, Look)
	end
end

local function ReportWaiting()
	Say(#Waiting .. " wait: " .. table.concat(Waiting, " "))
	Trigger.AfterDelay(ReportInterval, ReportWaiting)
end

local function EndsWith(what)
	return function()
		local missed = Missed + #Plan.Stages - Stage
		TestMap.Report(Plan.End, what == Plan.End and missed == 0, "it " .. what .. ", and " .. missed .. " of " ..
			#Plan.Stages .. " stages were missed, " .. Helped .. " targets needed help, " .. KeptOff ..
			" enemies were kept off")
	end
end

WorldLoaded = function()
	Human = Player.GetPlayer(Plan.Player)
	Foe = Player.GetPlayers(function(player) return not player.IsAlliedWith(Human) and not player.IsNonCombatant end)[1]
	TestMap.Start(Plan.Map, { "begins", Plan.End })
	Trigger.OnPlayerWon(Human, EndsWith("wins"))
	Trigger.OnPlayerLost(Human, EndsWith("loses"))
	Trigger.OnObjectiveAdded(Human, function(_, goal) Say("goal " .. goal .. " given") end)
	Trigger.OnObjectiveCompleted(Human, function(_, goal) Say("goal " .. goal .. " reached") end)
	if Plan.End == "wins" then
		-- Not at once, or it were among the buildings that the map gives the player, which a trigger may repair.
		Trigger.AfterDelay(1, function()
			Actor.Create(WitnessType, true, { Owner = Human, Location = Map.RandomCell() })
		end)
	end

	Utils.Do(Plan.Triggers, function(task)
		Triggers[task.Id] = task
		Mission.OnSprung(task.Id, function()
			Say("sprang " .. task.Id)
			if not HasSprung[task.Id] then
				HasSprung[task.Id] = true
				LastSprung = DateTime.GameTime
			end
		end)
	end)

	Utils.Do(Plan.Never, function(trigger) Say("nothing has " .. trigger .. " spring at this difficulty") end)
	Trigger.AfterDelay(DateTime.Seconds(5), function()
		TestMap.Report("begins", true, #Human.GetActors() .. " actors are the player's")
	end)

	Look()
	ReportWaiting()
end
