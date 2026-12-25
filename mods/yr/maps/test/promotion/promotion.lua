--[[
   Regression test for promotion: what a unit has to destroy for each rank and what each rank brings it
   (docs/design/promotion.md).

   It plays itself. Run
     tools/testmaps/run_test_map.py promotion
   which starts the game on this map and prints the "TEST promotion" lines of the lua log.
   Tester owns who fires, Enemy what is fired at. Each case has a lane of its own; what fires stands three columns west
   of its target. The cases, in the order they run:
     veteran-at-its-worth   a rifleman who has destroyed all but one of his rank's worth is no veteran; with the
                            last one he is;
     elite-at-twice         at twice that worth he is elite;
     untrainable-stays      a conscript, here a type whose section says Trainable=no, gains no rank by what he
                            destroys, but keeps the ranks that a mission gives;
     elite-not-stacked      an elite rifleman's shot takes the elite rank's bonus alone, not the veteran's too;
     sight-grows            a rifleman sees further at each rank, and an elite one by the elite rank's share alone;
     heals-from-veteran     a hurt rookie doesn't heal, and a veteran whose abilities say so does;
     garrison-earns-rank    a rifleman in a battle bunker becomes a veteran by what he destroys from inside it, as
                            in the original (a friend of Wenbo's saw no one promoted, 25 December).
   Each case runs after the last and its verdict starts the next, so a failed case stops the later ones. The map's
   rules and weapons fix every worth, bonus and damage that the cases check.
]]

Tester = Player.GetPlayer("Tester")
Enemy = Player.GetPlayer("Enemy")

VeteranCell = CPos.New(40, 6)
UntrainableCell = CPos.New(60, 6)
NotStackedCell = CPos.New(80, 6)
HealsCell = CPos.New(100, 6)
SightCell = CPos.New(90, 20)
BunkerCell = CPos.New(60, 20)
FiresFromBunker = CVec.New(5, 1)
FiresFrom = CVec.New(-3, 0)

-- A shot's damage before the rank's bonus.
ShotDamage = 100
VeteranFirepower = 150
EliteFirepower = 200

-- Actors a script creates join the world only at the end of the tick.
SettleDelay = DateTime.Seconds(1)

-- What fires turns to its target and kills it within this.
KillTimeout = DateTime.Seconds(10)

-- The rifleman sees four cells, six as a veteran and eight as an elite; twelve were the bonuses added. Each cell
-- is a whole cell beyond the one reach and within the next.
SeenByAVeteran = CVec.New(5, 0)
SeenByAnElite = CVec.New(7, 0)
SeenByNone = CVec.New(9, 0)

-- A sight that has grown shows the ground within a tick or two.
LookWait = DateTime.Seconds(1)

-- The rifleman heals a point every ten ticks once he is a veteran: well within this.
HealWait = DateTime.Seconds(4)

Place = function(type, owner, cell)
	local actor = Actor.Create(type, true, { Owner = owner, Location = cell, Facing = Angle.East })
	actor.Stance = "HoldFire"
	return actor
end

Lost = function(actor)
	return actor.MaxHealth - actor.Health
end

-- Has the shooter kill a new unit of the type in the lane, then calls onKilled.
Kill = function(case, shooter, type, cell, onKilled)
	local victim = Place(type, Enemy, cell)
	Trigger.AfterDelay(SettleDelay, function()
		shooter.Attack(victim, true, true)
		TestMap.Poll(1, KillTimeout, function() return victim.IsDead end, onKilled, function()
			TestMap.Report(case, false, "the " .. shooter.Type .. " didn't kill the " .. type)
		end)
	end)
end

-- Calls onDone once the shooter has killed each type of the list in turn, from the first'th on.
KillAll = function(case, shooter, types, cell, onDone, first)
	first = first or 1
	if first > #types then
		onDone()
		return
	end

	Kill(case, shooter, types[first], cell, function()
		KillAll(case, shooter, types, cell, onDone, first + 1)
	end)
end

-- Reports whether the actor has the level and calls onDone if so.
HasLevel = function(case, actor, level, what, onDone)
	local has = actor.Level == level
	TestMap.Report(case, has, has and what or "the " .. actor.Type .. " is at level " .. actor.Level .. ", not " .. level)
	if has then
		onDone()
	end
end

Rifleman = nil

RunVeteranAtItsWorth = function(onDone)
	local case = "veteran-at-its-worth"
	Rifleman = Place("e1", Tester, VeteranCell + FiresFrom)
	TestMap.Look(VeteranCell)
	KillAll(case, Rifleman, { "civ1" }, VeteranCell, function()
		if Rifleman.Level ~= 0 then
			TestMap.Report(case, false, "the rifleman was promoted short of his rank's worth")
			return
		end

		KillAll(case, Rifleman, { "engineer" }, VeteranCell, function()
			HasLevel(case, Rifleman, 1, "the rifleman became a veteran at his rank's worth", onDone)
		end)
	end)
end

RunEliteAtTwice = function(onDone)
	local case = "elite-at-twice"
	KillAll(case, Rifleman, { "civ1" }, VeteranCell, function()
		if Rifleman.Level ~= 1 then
			TestMap.Report(case, false, "the rifleman became elite short of twice his rank's worth")
			return
		end

		KillAll(case, Rifleman, { "engineer" }, VeteranCell, function()
			HasLevel(case, Rifleman, 2, "the rifleman became elite at twice his rank's worth", onDone)
		end)
	end)
end

RunUntrainableStays = function(onDone)
	local case = "untrainable-stays"
	local conscript = Place("e2", Tester, UntrainableCell + FiresFrom)
	TestMap.Look(UntrainableCell)
	KillAll(case, conscript, { "civ1", "engineer", "civ1", "engineer" }, UntrainableCell, function()
		if conscript.Level ~= 0 then
			TestMap.Report(case, false, "the conscript gained a rank by what he destroyed")
			return
		end

		conscript.GiveLevels(1, true)
		HasLevel(case, conscript, 1, "the conscript gained nothing by what he destroyed, and kept a rank given", onDone)
	end)
end

-- Fires one shot at a target that outlives it, and calls onHit with what the target lost.
ShotAt = function(case, shooter, cell, onHit)
	local target = Place("civ2", Enemy, cell)
	Trigger.AfterDelay(SettleDelay, function()
		shooter.Attack(target, true, true)
		TestMap.Poll(1, KillTimeout, function() return Lost(target) > 0 end, function()
			local lost = Lost(target)
			target.Destroy()
			onHit(lost)
		end, function()
			TestMap.Report(case, false, "the " .. shooter.Type .. " never hit")
		end)
	end)
end

RunEliteNotStacked = function(onDone)
	local case = "elite-not-stacked"
	local rifleman = Place("e1", Tester, NotStackedCell + FiresFrom)
	TestMap.Look(NotStackedCell)
	local shots = { }
	local AtRank = function(level, onShot)
		Trigger.AfterDelay(SettleDelay, function()
			if level > 0 then
				rifleman.GiveLevels(1, true)
			end

			ShotAt(case, rifleman, NotStackedCell + CVec.New(0, level), function(lost)
				shots[#shots + 1] = lost
				onShot()
			end)
		end)
	end

	AtRank(0, function()
		AtRank(1, function()
			AtRank(2, function()
				local expected = { ShotDamage, ShotDamage * VeteranFirepower / 100, ShotDamage * EliteFirepower / 100 }
				local detail = "the shots did " .. table.concat(shots, ", ") .. " at each rank"
				local right = shots[1] == expected[1] and shots[2] == expected[2] and shots[3] == expected[3]
				TestMap.Report(case, right, detail)
				if right then
					onDone()
				end
			end)
		end)
	end)
end

-- Reports which of the cells Tester has seen, as a word for each.
Seen = function(cells)
	local words = { }
	for _, cell in ipairs(cells) do
		words[#words + 1] = Tester.HasExplored(cell) and "seen" or "unseen"
	end

	return table.concat(words, ", ")
end

RunSightGrows = function(onDone)
	local case = "sight-grows"
	local cells = { SightCell + SeenByAVeteran, SightCell + SeenByAnElite, SightCell + SeenByNone }
	local rifleman = Place("e1", Tester, SightCell)
	TestMap.Look(SightCell)
	local AtRank = function(level, expected, onRank)
		Trigger.AfterDelay(LookWait, function()
			local seen = Seen(cells)
			if seen ~= expected then
				TestMap.Report(case, false, "at level " .. level .. " Tester had " .. seen .. ", not " .. expected)
				return
			end

			if level < 2 then
				rifleman.GiveLevels(1, true)
			end

			onRank()
		end)
	end

	AtRank(0, "unseen, unseen, unseen", function()
		AtRank(1, "seen, unseen, unseen", function()
			AtRank(2, "seen, seen, unseen", function()
				TestMap.Report(case, true, "the rifleman saw further at each rank, by the elite share alone at the last")
				onDone()
			end)
		end)
	end)
end

RunHealsFromVeteran = function(onDone)
	local case = "heals-from-veteran"
	local rookie = Place("e1", Tester, HealsCell)
	local veteran = Place("e1", Tester, HealsCell + CVec.New(0, 2))
	TestMap.Look(HealsCell)
	Trigger.AfterDelay(SettleDelay, function()
		veteran.GiveLevels(1, true)
		rookie.Health = rookie.MaxHealth / 2
		veteran.Health = veteran.MaxHealth / 2
		Trigger.AfterDelay(HealWait, function()
			local rookieHealed = rookie.Health > rookie.MaxHealth / 2
			local veteranHealed = veteran.Health > veteran.MaxHealth / 2
			local right = veteranHealed and not rookieHealed
			local detail = "the rookie " .. (rookieHealed and "healed" or "didn't heal") .. ", the veteran "
				.. (veteranHealed and "healed" or "didn't")
			TestMap.Report(case, right, detail)
			if right then
				onDone()
			end
		end)
	end)
end

-- A rifleman walks into the bunker beside him within this.
EnterTimeout = DateTime.Seconds(10)

RunGarrisonEarnsRank = function()
	local case = "garrison-earns-rank"
	local bunker = Actor.Create("nabnkr", true, { Owner = Tester, Location = BunkerCell })
	local rifleman = Place("e1", Tester, BunkerCell + CVec.New(-2, 0))
	TestMap.Look(BunkerCell)
	Trigger.AfterDelay(SettleDelay, function()
		rifleman.Garrison(bunker)
		TestMap.WaitFor(case, function() return not rifleman.IsInWorld end, EnterTimeout, function()
			KillAll(case, bunker, { "civ1", "engineer" }, BunkerCell + FiresFromBunker, function()
				HasLevel(case, rifleman, 1, "the rifleman became a veteran by what he destroyed from the bunker",
					function() end)
			end)
		end, "the rifleman didn't enter the bunker")
	end)
end

WorldLoaded = function()
	TestMap.Start("promotion", {
		"veteran-at-its-worth", "elite-at-twice", "untrainable-stays", "elite-not-stacked", "sight-grows",
		"heals-from-veteran", "garrison-earns-rank"
	})
	TestMap.RunInTurn({
		RunVeteranAtItsWorth, RunEliteAtTwice, RunUntrainableStays, RunEliteNotStacked, RunSightGrows, RunHealsFromVeteran,
		RunGarrisonEarnsRank
	})
end
