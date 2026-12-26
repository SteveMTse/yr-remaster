--[[
   Regression test for units on the deck of a high bridge (engine-patches/0050-rest-on-movement-layer.patch, D-136):
   whatever brought them there, they stand at its height, and for the engine they stand on the ground there.
   It plays itself. Run
     tools/testmaps/run_test_map.py high-bridge
   which starts the game on this map and prints the "TEST high-bridge" lines of the lua log.
   Every case has its scene on the one deck, or beneath it. Enemy owns the soldiers that a dog leaps at, that the
   mutator turns into a brute and that a tank drives over or past, Tester the rest:
     placed             a soldier that the map places on the deck stands on it from the start;
     created            so does a tank that the script creates there;
     stops              a tank that has driven along the deck stands on it;
     leaps              a dog leaps at a soldier on the deck, and stands on it after;
     moves-in           so does a soldier whom the script moves into one of its cells from where he is, and he never
                        leaves its height on his way;
     mutates            the brute that a soldier on the deck turns into stands on it;
     wreck              the soldier in a transport that has driven along the deck, and is destroyed there, gets out
                        onto it;
     crushes-on-deck    a tank crushes the soldier it drives over on the deck, and not the one beneath him;
     crushes-beneath    a tank that drives beneath the bridge crushes the soldier there, and not the one above him;
     shadows            the shadow of a soldier on the deck falls on the deck, and that of one beneath it on the
                        ground (D-422).
   Each case runs after the last and its verdict starts the next, so a failed case stops the later ones.
   The map's rules lay the deck, whose pieces the map's actors draw, keep the soldiers from stepping aside for a tank,
   let the dog kill with its first bite, and let the transport's passenger out of its wreck.
]]

-- luacheck: read globals PlacedSoldier

Tester = Player.GetPlayer("Tester")
Enemy = Player.GetPlayer("Enemy")

-- The four steps of the map's heights, of 724 each, by which the map's rules lay the deck above the ground.
DeckHeight = 4 * 724

-- The cells along the middle of the deck, on which the scenes stand: the first one and those further on.
FirstCell = CPos.New(60, 22)
Further = function(cells)
	return FirstCell + CVec.New(cells, 0)
end

-- Far more than a unit needs for a few cells of the deck, for a leap or to turn into a brute.
ActTimeout = DateTime.Seconds(15)

-- Long enough for a soldier to have got out of a wreck.
SettleDelay = DateTime.Seconds(1)

-- How far the unit is above the ground of its cell, whatever layer that cell is on.
HeightOf = function(unit)
	return unit.CenterPosition.Z - Map.CenterOfCell(unit.Location).Z
end

-- Whether the unit stands on the deck; fails the case if it doesn't.
StandsOnDeck = function(case, unit, what)
	local height = HeightOf(unit)
	if unit.Location.Layer == DeckLayer and height == DeckHeight then
		return true
	end

	TestMap.Report(case, false, what .. " is " .. height .. " above the ground, and the deck " .. DeckHeight)
	return false
end

-- Once the unit is idle: passes the case if it stands on the deck, and goes on.
WhenIdleOnDeck = function(case, unit, what, onDone)
	TestMap.WaitFor(case, function() return unit.IsIdle end, ActTimeout, function()
		if StandsOnDeck(case, unit, what) then
			TestMap.Report(case, true, what .. " stands on the deck")
			onDone()
		end
	end, what .. " never came to rest")
end

-- Sends a unit to a cell, and goes on once it has come to rest there.
SendTo = function(case, unit, target, onThere)
	unit.Move(target)
	TestMap.WaitFor(case, function() return unit.Location == target and unit.IsIdle end, ActTimeout, onThere,
		"the " .. unit.Type .. " never got to its cell")
end

RunPlaced = function(onDone)
	local case = "placed"
	TestMap.Look(FirstCell)

	if StandsOnDeck(case, PlacedSoldier, "the map's soldier") then
		TestMap.Report(case, true, "the map's soldier stands on the deck")
		Remove(PlacedSoldier)
		onDone()
	end
end

RunCreated = function(onDone)
	local case = "created"
	local tank = CreateOnDeck("htnk", Tester, FirstCell)

	if StandsOnDeck(case, tank, "the script's tank") then
		TestMap.Report(case, true, "the script's tank stands on the deck")
		Remove(tank)
		onDone()
	end
end

RunStops = function(onDone)
	local case = "stops"
	local tank = CreateOnDeck("htnk", Tester, FirstCell)

	Trigger.AfterDelay(1, function()
		SendTo(case, tank, OnDeck(Further(4)), function()
			WhenIdleOnDeck(case, tank, "the tank that drove along it", function()
				Remove(tank)
				onDone()
			end)
		end)
	end)
end

RunLeaps = function(onDone)
	local case = "leaps"
	local dog = CreateOnDeck("dog", Tester, FirstCell)
	local victim = CreateOnDeck("e2", Enemy, Further(2))

	Trigger.AfterDelay(1, function()
		dog.Attack(victim, true, true)
		TestMap.WaitFor(case, function() return victim.IsDead end, ActTimeout, function()
			WhenIdleOnDeck(case, dog, "the dog that leapt", function()
				Remove(dog)
				onDone()
			end)
		end, "the dog never killed the soldier")
	end)
end

RunMovesIn = function(onDone)
	local case = "moves-in"
	local soldier = CreateOnDeck("e1", Tester, Further(2))

	Trigger.AfterDelay(1, function()
		soldier.MoveIntoWorld(OnDeck(FirstCell))
		TestMap.Poll(1, ActTimeout, function()
			return soldier.IsIdle or HeightOf(soldier) ~= DeckHeight
		end, function()
			if StandsOnDeck(case, soldier, "the soldier moving in") then
				TestMap.Report(case, true, "the soldier moved into the deck's cell at its height")
				Remove(soldier)
				onDone()
			end
		end, function()
			TestMap.Report(case, false, "the soldier never got to his cell")
		end)
	end)
end

RunMutates = function(onDone)
	local case = "mutates"
	local soldier = CreateOnDeck("e1", Enemy, FirstCell)

	Trigger.AfterDelay(1, function()
		soldier.Kill("MutationDeath")
		TestMap.WaitFor(case, function() return #Enemy.GetActorsByType("brute") > 0 end, ActTimeout, function()
			local brute = Enemy.GetActorsByType("brute")[1]
			WhenIdleOnDeck(case, brute, "the brute", function()
				Remove(brute)
				onDone()
			end)
		end, "the soldier never turned into a brute")
	end)
end

RunWreck = function(onDone)
	local case = "wreck"
	local transport = CreateOnDeck("htk", Tester, FirstCell)
	local soldier = Actor.Create("e1", false, { Owner = Tester })
	transport.LoadPassenger(soldier)

	Trigger.AfterDelay(1, function()
		SendTo(case, transport, OnDeck(Further(2)), function()
			transport.Kill()
			Trigger.AfterDelay(SettleDelay, function()
				if soldier.IsDead then
					TestMap.Report(case, false, "the soldier died with the transport")
				elseif StandsOnDeck(case, soldier, "the soldier from the wreck") then
					TestMap.Report(case, true, "the soldier got out of the wreck onto the deck")
					Remove(soldier)
					onDone()
				end
			end)
		end)
	end)
end

-- Of two soldiers of Enemy's, one on the deck and one beneath him, sends a tank over the one at the tank's height, and
-- passes the case if that one is dead and the other isn't.
DriveOver = function(case, start, target, crushed, spared, onDone)
	local tank = CreateHoldingFire("htnk", Tester, start)

	Trigger.AfterDelay(1, function()
		SendTo(case, tank, target, function()
			if not crushed.IsDead then
				TestMap.Report(case, false, "the tank drove over the soldier on its way, and he lives")
			elseif spared.IsDead then
				TestMap.Report(case, false, "the tank crushed the soldier at the other height")
			else
				TestMap.Report(case, true, "the tank crushed the soldier on its way, and not the one at the other height")
				Utils.Do({ tank, spared }, Remove)
				onDone()
			end
		end)
	end)
end

RunCrushesOnDeck = function(onDone)
	local on = CreateOnDeck("e1", Enemy, Further(3))
	local beneath = CreateHoldingFire("e1", Enemy, Further(3))
	DriveOver("crushes-on-deck", OnDeck(FirstCell), OnDeck(Further(6)), on, beneath, onDone)
end

RunCrushesBeneath = function(onDone)
	local on = CreateOnDeck("e1", Enemy, Further(3))
	local beneath = CreateHoldingFire("e1", Enemy, Further(3))
	DriveOver("crushes-beneath", FirstCell, Further(6), beneath, on, onDone)
end

RunShadows = function(onDone)
	local case = "shadows"
	local on = CreateOnDeck("e1", Tester, Further(2))
	local beneath = CreateHoldingFire("e1", Tester, Further(2))
	local onDepth = on.ShadowDepth
	local beneathDepth = beneath.ShadowDepth
	TestMap.Report(case, onDepth == 0 and beneathDepth == 0, "the shadow of the soldier on the deck falls "
		.. onDepth .. " below him, and that of the one beneath " .. beneathDepth)
	Utils.Do({ on, beneath }, Remove)
	onDone()
end

WorldLoaded = function()
	TestMap.Start("high-bridge", { "placed", "created", "stops", "leaps", "moves-in", "mutates", "wreck",
		"crushes-on-deck", "crushes-beneath", "shadows" })

	TestMap.RunInTurn({ RunPlaced, RunCreated, RunStops, RunLeaps, RunMovesIn, RunMutates, RunWreck,
		RunCrushesOnDeck, RunCrushesBeneath, RunShadows })
end
