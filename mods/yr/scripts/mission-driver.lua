--[[
   Plays a mission of the campaign to its end by itself, for tools/testmaps/play_mission.py, which writes the plan
   that this script reads:
     Plan = {
       Map = the name of the run's copy of the mission, End = "wins" or "loses", Player = the player's house,
       Witness = the type that keeps the player from losing everything, Patience = ticks,
       Commanded = { the other houses that the player commands, ... },
       Guarded = { ID, ... }, Never = { ID, ... }, Unreachable = { ID, ... },
       Stages = { { Ends = { ID, ... }, Optional = true, Given = the number of a stage }, ... },
       Triggers = {
         { Id = ID, Repeats = true, WokenBy = { ID, ... }, Events = { { Kind = "destroyed", House = ..., Type = ...,
           Local = ..., Count = ..., By = { ID, ... } }, ... } }, ...
       }
     }
   A stage is over as soon as one of its triggers has sprung: each before the last gives the player a goal or shows one
   to be reached, and the last ends the mission. That of a goal which the player needn't reach isn't missed if it never
   comes, and where it shows that goal to be reached it counts only once stage `Given` has given the goal. `Never` are
   the goals' triggers that only another difficulty makes spring; `Unreachable` those that no difficulty makes spring,
   which fails the run. `Triggers` are all that lead to a stage's, each with the triggers that wake it (`WokenBy`) or
   that bring one of its events about (`By`).
   The driver looks once a second what the stage's triggers need: those that sleep have to be woken, those that wait for
   other triggers need these to spring, and what else they wait for it brings about itself: it lands tanks beside
   whatever has to go, sends a soldier to where somebody has to come, puts up what has to be built, and clicks on whom
   the player has to select. What its tanks can't get at or can't destroy in time it kills, and says so: this shows that
   a mission can be ended the way that its triggers mean, not that a person's army is strong enough for it. For the
   same reason no enemy comes near what the player mustn't lose: the triggers of `Guarded` wait for its end. In a
   mission that they are to win it touches nothing of theirs, not even where a trigger waits for its loss, which is for
   the enemy to bring about; and they have a thing that nothing can harm, as their army, which nobody leads, may be gone
   before the end. The verdict says when they had nothing else left. What they have to lose in the other kind it kills
   without tanks, which would only be more of theirs.
]]

local TankType = "apoc"
local ScoutType = "e1"
local PlantType = "gapowr"
local TanksPerStrike = 3
local StrikesAtOnce = 6
local StrikeTime = DateTime.Seconds(25)
local ScoutTime = DateTime.Seconds(30)
local FinishTime = DateTime.Seconds(30)
local LookInterval = DateTime.Seconds(1)
local ReportInterval = DateTime.Minutes(1)
local GuardRange = WDist.FromCells(10)
local FarthestLand = 60

local Human
local Foe
local Stage = 1
local LastSprung = 0
local Triggers = { }
local Waiting = { }
local ToBringAbout = { }
local HasSprung = { }
local Missed = 0
local Strikes = { }
local Scouts = { }
local Lookouts = { }
local Made = { }
local HadOwn = false
local BereftSince = nil
local Withheld = { }
local Built = { }
local Finished = { }
local Helped = 0
local KeptOff = 0
local Clicks = 0

local function Say(text)
	print("PLAY " .. DateTime.GameTime .. ": " .. text)
end

-- Something that the driver makes, which doesn't count as the player's own.
local function Make(type, owner, location)
	local actor = Actor.Create(type, true, { Owner = owner, Location = location })
	Made[#Made + 1] = actor
	return actor
end

local function Stands(actor)
	return not actor.IsDead and actor.IsInWorld
end

-- What the mission counts among a house's forces of a kind, as the events that ask what a house has left do: a
-- building that can be neither sold nor repaired, as a civilian's can't, counts as well.
local function CountsAmong(forces)
	return function(actor) return Mission.CountsAmong(actor, forces) end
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
		local tank = Make(TankType, Human, cell)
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

-- Something of a house's that stands, any one; nil if it has nothing.
local function AnyOwn(owner)
	local own = Utils.Where(owner.GetActors(), function(actor) return actor.HasProperty("Health") and Stands(actor) end)
	if #own == 0 then
		return nil
	end

	return Utils.Random(own)
end

-- Puts something up on the nearest free land to something of a house's; nil where there is none or the house has
-- nothing.
local function PutUp(owner, type)
	local own = AnyOwn(owner)
	if own == nil then
		return nil
	end

	local cells = FreeCells(own.Location, 3, FarthestLand, 1)
	if #cells == 0 then
		return nil
	end

	Say("puts up " .. owner.InternalName .. " " .. type)
	return Make(type, owner, cells[1])
end

-- Has a house own `count` things of a type, for as long as a trigger waits for them.
local function Provide(house, type, count)
	if house == nil then
		return
	end

	local key = house .. " " .. type
	local standing = Utils.Where(Built[key] or { }, Stands)
	if #standing < (count or 1) then
		standing[#standing + 1] = PutUp(Player.GetPlayer(house), type)
	end

	Built[key] = standing
end

-- Has a house finish a building as near something of theirs as it can, as if they had built it, for a trigger's event
-- that waits for that. The trigger remembers the event as soon as it has heard of it, so one is enough even if it soon
-- goes; but one that starts over forgets it, so the house tries again while the trigger still waits, half a minute
-- after each try. Where the trigger has heard it and waits for something else, that is a building more each time,
-- which a test can bear.
local function Finish(event)
	local finished = Finished[event] or { }
	if event.House == nil or (finished.Since ~= nil and DateTime.GameTime - finished.Since < FinishTime) then
		return
	end

	finished.Since = DateTime.GameTime
	Finished[event] = finished
	local owner = Player.GetPlayer(event.House)
	local own = AnyOwn(owner)
	local hasRoom = own ~= nil and Mission.Build(event.Type, owner, own.Location, function(building)
		Say("finishes " .. event.House .. " " .. event.Type)
		Made[#Made + 1] = building
	end)

	if not hasRoom and not finished.Told then
		finished.Told = true
		Say("finds nowhere for " .. event.House .. " to finish " .. event.Type)
	end
end

-- Gives a house one more plant at each look, until it has the power that it uses.
local function Power(house)
	if house == nil then
		return
	end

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
	local scout = Make(ScoutType, owner, FreeCells(cell, 1, 4, 1)[1] or cell)
	scout.Move(cell)
	Scouts[trigger] = { Actor = scout, Sent = last.Sent + 1, Since = DateTime.GameTime }
end

-- Has the player see a carrier: with the eyes of a soldier beside one after the other.
local function Discover(trigger)
	local standing = Utils.Where(Mission.Carriers(trigger), Stands)
	local last = Lookouts[trigger] or { Sent = 0 }
	if #standing == 0 or (last.Actor ~= nil and DateTime.GameTime - last.Since < ScoutTime) then
		return
	end

	if last.Actor ~= nil and Stands(last.Actor) then
		last.Actor.Destroy()
	end

	local cells = FreeCells(standing[last.Sent % #standing + 1].Location, 1, FarthestLand, 1)
	local scout = nil
	if #cells > 0 then
		scout = Make(ScoutType, Human, cells[1])
	end

	Lookouts[trigger] = { Actor = scout, Sent = last.Sent + 1, Since = DateTime.GameTime }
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
	["all-buildings-destroyed"] = function(_, event) StrikeHouse(event.House, CountsAmong("Buildings")) end,
	["all-units-destroyed"] = function(_, event) StrikeHouse(event.House, IsOrHoldsUnit) end,
	["all-naval-units-destroyed"] = function(_, event) StrikeHouse(event.House, CountsAmong("Ships")) end,
	["entered-by"] = function(trigger, event) SendScout(trigger, event.House) end,
	["selected-by-player"] = SelectCarrier,
	["discovered-by-player"] = Discover,
	["building-exists"] = function(_, event) Provide(event.House, event.Type) end,
	["building-built"] = function(_, event) Finish(event) end,
	["type-exists"] = function(_, event) Provide(Plan.Player, event.Type, event.Count) end,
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
BringAbout["no-factories-left"] = function(_, event) StrikeHouse(event.House, CountsAmong("Factories")) end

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

-- Whether an event waits for other triggers to bring it about. A variable of the mission's the driver can read, and
-- what the others do to one of the campaign's or to the countdown it can only wait for once one of them has sprung.
local function IsAwaited(event)
	if #event.By == 0 then
		return false
	end

	if event.Local ~= nil then
		return Mission.Local(event.Local) ~= (event.Kind == "local-set")
	end

	return not Utils.Any(event.By, function(cause) return HasSprung[cause] end)
end

-- Has a trigger spring. What other triggers bring about comes first, as what the driver does itself may count for
-- nothing until these have set their variables. It only notes what to bring about, so that all that waits is known
-- before anything is done.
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
	local awaited = Utils.Where(task.Events, IsAwaited)
	if #awaited > 0 then
		Utils.Do(awaited, function(event) Utils.Do(event.By, function(cause) Want(cause, asked) end) end)
		return
	end

	ToBringAbout[#ToBringAbout + 1] = trigger
end

local function BringAboutAll()
	Utils.Do(ToBringAbout, function(trigger)
		Utils.Do(Triggers[trigger].Events, function(event)
			local bringAbout = BringAbout[event.Kind]
			if bringAbout ~= nil then
				bringAbout(trigger, event)
			end
		end)
	end)
end

local function IsOver(stage)
	return Utils.Any(stage.Ends, function(trigger) return HasSprung[trigger] end)
end

-- Whether a stage shows a goal to be reached that the player never got, and needn't have.
local function IsMoot(stage)
	return stage.Given ~= nil and not IsOver(Plan.Stages[stage.Given])
end

-- Comes to the next stage once this one is over, or if nothing new has sprung for longer than any trigger waits.
local function GoOn()
	while Stage < #Plan.Stages do
		local stage = Plan.Stages[Stage]
		if not IsOver(stage) and not IsMoot(stage) then
			if DateTime.GameTime - LastSprung < Plan.Patience then
				return
			end

			Say("goes on without " .. table.concat(stage.Ends, " or "))
			if not stage.Optional then
				Missed = Missed + 1
			end
		end

		Stage = Stage + 1
		LastSprung = DateTime.GameTime
		Say("comes to stage " .. Stage .. " of " .. #Plan.Stages)
	end
end

-- Notes when the player has nothing left but what the driver made, so that the verdict can say so. Their army may come
-- only after the start.
local function LookAfterPlayer()
	Made = Utils.Where(Made, Stands)
	if Plan.End ~= "wins" or BereftSince ~= nil then
		return
	end

	local own = Utils.Where(Human.GetActors(), function(actor)
		return actor.Type ~= Plan.Witness and actor.HasProperty("Health") and Stands(actor)
	end)

	local hasOwn = #own > #Utils.Where(Made, function(actor) return actor.Owner == Human end)
	if HadOwn and not hasOwn then
		BereftSince = DateTime.GameTime
		Say("the player has nothing left of their own")
	end

	HadOwn = HadOwn or hasOwn
end

local function Look()
	GoOn()
	LookAfterStrikes()
	KeepEnemiesOff()
	LookAfterPlayer()
	Waiting = { }
	ToBringAbout = { }
	local asked = { }
	Utils.Do(Plan.Stages[Stage].Ends, function(trigger) Want(trigger, asked) end)
	BringAboutAll()

	if not TestMap.HasResult(Plan.End) then
		Trigger.AfterDelay(LookInterval, Look)
	end
end

local function ReportWaiting()
	Say(#Waiting .. " wait: " .. table.concat(Waiting, " "))
	Trigger.AfterDelay(ReportInterval, ReportWaiting)
end

-- The stages that were passed over, also those after the one at hand that the end has left unreached.
local function CountMissed()
	local missed = Missed
	for number = Stage, #Plan.Stages - 1 do
		local stage = Plan.Stages[number]
		if not stage.Optional and not IsOver(stage) and not IsMoot(stage) then
			missed = missed + 1
		end
	end

	return missed
end

local function EndsWith(what)
	return function()
		local missed = CountMissed()
		local bereft = ""
		if BereftSince ~= nil then
			bereft = ", the player had nothing of their own left from tick " .. BereftSince
		end

		TestMap.Report(Plan.End, what == Plan.End and missed == 0 and #Plan.Unreachable == 0, "it " .. what .. ", and " ..
			missed .. " of " .. #Plan.Stages .. " stages were missed, " .. #Plan.Unreachable .. " goals can't be reached, " ..
			Helped .. " targets needed help, " .. KeptOff .. " enemies were kept off" .. bereft)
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
		-- A tick later, as a trigger that repairs the buildings that the map gives the player would count it among them.
		Trigger.AfterDelay(1, function()
			Actor.Create(Plan.Witness, true, { Owner = Human, Location = Map.RandomCell() })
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

	Utils.Do(Plan.Never, function(trigger) Say("only another difficulty makes " .. trigger .. " spring") end)
	Utils.Do(Plan.Unreachable, function(trigger) Say("nothing makes " .. trigger .. " spring at any difficulty") end)
	Trigger.AfterDelay(DateTime.Seconds(5), function()
		TestMap.Report("begins", true, #Human.GetActors() .. " actors are the player's")
	end)

	Look()
	ReportWaiting()
end
