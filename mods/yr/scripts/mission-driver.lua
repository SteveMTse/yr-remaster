--[[
   Plays a mission of the campaign to its end by itself, for tools/testmaps/play_mission.py, which writes the plan
   that this script reads:
     Plan = {
       Map = the name of the run's copy of the mission, End = "wins" or "loses", Player = the player's house,
       Witness = the type that keeps the player from losing everything, Patience = ticks,
       Shield = the condition that keeps harm off a unit that the driver sends into a building,
       Commanded = { the other houses that the player commands, ... },
       Guarded = { ID, ... }, GuardedTypes = { event, ... }, Unharmed = { ID, ... }, Final = { ID, ... },
       Never = { ID, ... },
       Unreachable = { ID, ... },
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
   which fails the run. `Unharmed` wait for a house's attack on what carries their tag, which another trigger of the
   tag has the player lose as it is damaged. `Final` end the mission by themselves, either way: the verdict names the
   one that did. `Triggers` are all that lead to a stage's, each with the triggers that wake it (`WokenBy`) or that
   bring one of its events about (`By`).
   The driver looks once a second what the stage's triggers need: those that sleep have to be woken, those that wait for
   other triggers need these to spring, and what else they wait for it brings about itself: it lands tanks beside
   whatever has to go, sends a soldier to where somebody has to come, puts up what has to be built, and clicks on whom
   the player has to select, and has a psychic of the house take over what one of `Unharmed` waits for: his shot does
   no harm (D-228). Once guards have killed a unit that it sent into one of a trigger's buildings, those that it sends
   into that trigger's buildings after it have the run's `Shield`, and the verdict counts such ways in: a person would
   first clear the guards away or sneak past them. What its tanks can't get at or can't destroy in time it kills, and
   says so: this shows that
   a mission can be ended the way that its triggers mean, not that a person's army is strong enough for it. For the
   same reason no enemy comes near what the player mustn't lose, and one that hurts it from afar dies: the triggers
   of `Guarded` wait for its end, and the events of `GuardedTypes` for a house's last building of a type to be gone.
   In a mission that they are to win it touches nothing of theirs, not even where a
   trigger waits for its loss, which is for the enemy to bring about; and they have a thing that nothing can harm, as
   their army, which nobody leads, may be gone before the end. The verdict says when they had nothing else left. What
   they have to lose in the other kind it kills without tanks, which would only be more of theirs.
]]

local TankType = "apoc"
local ControllerType = "yuri"
local ScoutType = "e1"
local SpyType = "spy"
local CaptorType = "engineer"
local PlantType = "gapowr"
local TanksPerStrike = 3
local StrikesAtOnce = 6
local StrikeTime = DateTime.Seconds(25)
local ScoutTime = DateTime.Seconds(30)
local FinishTime = DateTime.Seconds(30)
local LookInterval = DateTime.Seconds(1)
local ReportInterval = DateTime.Minutes(1)
-- From the centre of what is guarded, while a gun reaches as far as a building's edge, up to three cells further out.
local GuardRange = WDist.FromCells(13)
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
local EndedBy = nil
local KeptOff = 0
-- The triggers whose ways in are guarded: a unit that went into one of their buildings was killed on the way.
local Shielded = { }
local GuardedWays = 0
local Avenged = { }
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

-- Land that nothing takes up, with no actor near its centre: a big building's centre lies far from its own edge cells.
local function IsFreeLand(cell)
	if not IsOnMap(cell) or Mission.IsTaken(cell) then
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

-- By a psychic of the house, who takes it over.
local function Seize(target, by)
	if not Stands(target) or target.Owner == by or #Strikes >= StrikesAtOnce or IsUnderAttack(target) then
		return
	end

	local cells = FreeCells(target.Location, 2, 7, 1)
	if #cells == 0 then
		return
	end

	local psychic = Make(ControllerType, by, cells[1])
	psychic.Attack(target, true, true)
	Strikes[#Strikes + 1] = { Target = target, Tanks = { psychic }, Since = DateTime.GameTime, Taker = by }
end

-- Ends the strikes that are over, and helps those that take too long or whose tanks are lost.
local function LookAfterStrikes()
	Strikes = Utils.Where(Strikes, function(strike)
		local isOver = not Stands(strike.Target) or strike.Target.Owner == strike.Taker
		local hasFailed = not Utils.Any(strike.Tanks, Stands) or DateTime.GameTime - strike.Since > StrikeTime
		if not isOver and hasFailed then
			-- What has to be taken over unharmed isn't helped by its death: another psychic tries.
			if strike.Taker == nil then
				Helped = Helped + 1
				Mission.Kill(strike.Target, Human)
			end

			isOver = true
		end

		-- A psychic who has taken his target over stays, as his death would free it.
		local hasTaken = strike.Taker ~= nil and Stands(strike.Target) and strike.Target.Owner == strike.Taker
		if isOver and not hasTaken then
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

-- The ways of a unit into a building that count as its coming in: as a spy, as a soldier who occupies it, and as an
-- engineer who captures it, which changes the most. Each makes the unit beside the building, sends it in, and says
-- whether the building takes that way.
local WaysIn = {
	function(building, owner, cell)
		local spy = Make(SpyType, owner, cell)
		return spy, pcall(function() spy.Infiltrate(building) end)
	end,
	function(building, owner, cell)
		local soldier = Make(ScoutType, owner, cell)
		return soldier, pcall(function() soldier.Garrison(building) end)
	end,
	function(building, owner, cell)
		local engineer = Make(CaptorType, owner, cell)
		if not engineer.CanCapture(building) then
			return engineer, false
		end

		engineer.Capture(building)
		return engineer, true
	end
}

-- Sends a unit into a building by a way in that it takes, each time beginning with the next way. The unit starts
-- beside the building, where it sees it: an order into what its house has never seen ends at once, and the guns
-- around a building have less time for a unit that comes from next to it.
local function SendEntrant(trigger, owner, building, sent)
	local cell = FreeCells(building.Location, 1, 7, 1)[1]
	if cell == nil then
		if not (Scouts[trigger] or { }).Crowded then
			Say("finds no room beside what carries the tag of " .. trigger .. ", and tries again")
		end

		-- Room may come later, and beside another building of the tag sooner.
		Scouts[trigger] = { Sent = sent, Crowded = true }
		return
	end

	for turn = 0, #WaysIn - 1 do
		local entrant, canEnter = WaysIn[(sent - 1 + turn) % #WaysIn + 1](building, owner, cell)
		if canEnter then
			if Shielded[trigger] then
				entrant.GrantCondition(Plan.Shield)
			else
				Trigger.OnKilled(entrant, function()
					if not Shielded[trigger] then
						Shielded[trigger] = true
						GuardedWays = GuardedWays + 1
					end
				end)
			end

			Scouts[trigger] = { Actor = entrant, Sent = sent, Since = DateTime.GameTime }
			return
		end

		entrant.Destroy()
	end

	Say("knows no way into what carries the tag of " .. trigger)
	Scouts[trigger] = { Sent = sent, Barred = true }
end

-- Sends a soldier to one of the trigger's cells, and another to the next one if his coming wasn't enough: he may not
-- get there, or something else that the trigger waits for as well may not have come about yet. Where buildings carry
-- the tag instead, a unit goes into one of them.
local function SendScout(trigger, house)
	local cells = Mission.Cells(trigger)
	local buildings = { }
	if #cells == 0 then
		buildings = Utils.Where(Mission.Carriers(trigger), function(actor)
			return Stands(actor) and not IsUnit(actor)
		end)
		if #buildings == 0 then
			if Scouts[trigger] == nil then
				Scouts[trigger] = { Sent = 0 }
				Say("knows no way into what carries the tag of " .. trigger)
			end

			return
		end
	end

	local last = Scouts[trigger] or { Sent = 0 }
	if last.Barred then
		return
	end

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

	if #buildings > 0 then
		SendEntrant(trigger, owner, buildings[last.Sent % #buildings + 1], last.Sent + 1)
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

	if Utils.Any(Plan.Unharmed, function(id) return id == trigger end) then
		Utils.Do(Mission.Carriers(trigger), function(carrier) Seize(carrier, by or Foe) end)
	else
		StrikeAll(Mission.Carriers(trigger), Anything, by)
	end
end
BringAbout["attacked-by-anyone"] = BringAbout["destroyed"]
BringAbout["quarter-health"] = BringAbout["destroyed"]
BringAbout["all-land-units-destroyed"] = BringAbout["all-units-destroyed"]
BringAbout["no-factories-left"] = function(_, event) StrikeHouse(event.House, CountsAmong("Factories")) end

local function IsEnemyUnit(actor)
	return IsUnit(actor) and actor.HasProperty("Health") and not Human.IsAlliedWith(actor.Owner)
		and not actor.Owner.IsNonCombatant and Stands(actor)
end

-- Whoever hurts what the player mustn't lose dies too, however far he shot from: a gun may outrange the ring.
local function Avenge(carrier)
	if Utils.Any(Avenged, function(actor) return actor == carrier end) then
		return
	end

	Avenged[#Avenged + 1] = carrier
	Trigger.OnDamaged(carrier, function(self, attacker)
		if attacker ~= nil and Human.IsAlliedWith(self.Owner) and IsEnemyUnit(attacker) then
			KeptOff = KeptOff + 1
			Mission.Kill(attacker, Human)
		end
	end)
end

local function Guard(thing)
	Avenge(thing)
	if not Human.IsAlliedWith(thing.Owner) then
		return
	end

	local enemies = Map.ActorsInCircle(thing.CenterPosition, GuardRange, IsEnemyUnit)
	KeptOff = KeptOff + #enemies
	Utils.Do(enemies, function(enemy) Mission.Kill(enemy, Human) end)
end

local function KeepEnemiesOff()
	Utils.Do(Plan.Guarded, function(trigger)
		Utils.Do(Utils.Where(Mission.Carriers(trigger), Stands), Guard)
	end)

	Utils.Do(Plan.GuardedTypes, function(event)
		Utils.Do(Utils.Where(Player.GetPlayer(event.House).GetActorsByType(event.Type), Stands), Guard)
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

		local how = what
		if EndedBy ~= nil then
			how = what .. " by " .. EndedBy
		end

		local verdict = "it " .. how .. ", and " .. missed .. " of " .. #Plan.Stages .. " stages were missed, " ..
			#Plan.Unreachable .. " goals can't be reached, " .. Helped .. " targets needed help, " .. KeptOff ..
			" enemies were kept off, " .. GuardedWays .. " ways in were guarded" .. bereft
		TestMap.Report(Plan.End, what == Plan.End and missed == 0 and #Plan.Unreachable == 0, verdict)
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

	Utils.Do(Plan.Final, function(trigger)
		Mission.OnSprung(trigger, function() EndedBy = EndedBy or trigger end)
	end)

	Utils.Do(Plan.Never, function(trigger) Say("only another difficulty makes " .. trigger .. " spring") end)
	Utils.Do(Plan.Unreachable, function(trigger) Say("nothing makes " .. trigger .. " spring at any difficulty") end)
	Trigger.AfterDelay(DateTime.Seconds(5), function()
		TestMap.Report("begins", true, #Human.GetActors() .. " actors are the player's")
	end)

	Look()
	ReportWaiting()
end
