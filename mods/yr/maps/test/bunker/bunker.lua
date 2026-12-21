--[[
   Regression test for the battle bunker (nabnkr): soldiers board it with their cargo type Occupier and fire from
   inside through their armaments named garrison, neither an enemy's soldier nor a dog nor a Guardian GI can board
   it, and its garrison comes back out when it unloads.

   It plays itself. Run
     tools/testmaps/run_test_map.py bunker
   which starts the game on this map and prints the "TEST bunker" lines of the lua log.
   Tester, Soviet, with a battle bunker and two conscripts four cells west of it:
     enemy-refused     an enemy conscript ordered into the empty bunker is turned away;
     garrison          both conscripts board it;
     dog-refused       a dog ordered into it is turned away and stays on the field;
     guardian-refused  so is a Guardian GI, which the original doesn't let occupy buildings either;
     fires             an enemy engineer four cells east is shot by the garrison inside;
     unload            the bunker unloads and both conscripts are back on the field;
     closes-for-sale   while the bunker is being sold, neither can go in again.
   Each case follows from where the last left the bunker, so they run one after another and a failed case stops
   the later ones. The camera looks at the bunker, so a run can also be watched.

   Every soldier is ordered in as a player orders it (Garrison), so the bunker turns away whoever a player's order
   couldn't bring in, an enemy's soldier included; the engine's EnterTransport would let anyone in.
   The conscripts may garrison only once the rules import has given them the cargo type Occupier from the
   original's rules; without it the garrison case fails.
]]

Tester = Player.GetPlayer("Tester")
Enemy = Player.GetPlayer("Enemy")

-- The bunker and the units around it, each on its own cell so none of them overlaps another. A cell is on this
-- isometric map only where its x is well above its y.
BunkerCell = CPos.New(70, 10)
ConscriptCells = { CPos.New(66, 10), CPos.New(66, 11) }

-- Four cells from the bunker: inside the garrison's fire and out of reach of anything else here. The dog and the
-- Guardian GI stand with the conscripts, so a run can be watched as each is turned away at the door.
EngineerCell = CPos.New(74, 10)
DogCell = CPos.New(66, 12)
GuardianCell = CPos.New(66, 13)

-- Four cells east of the bunker, where Tester's conscripts can't reach the enemy conscript with their rifles; the
-- bunker is still empty then, so nothing fires from it either.
EnemyConscriptCell = CPos.New(74, 11)

-- A building made by script plays its build-up first and the garrison can't fire until it ends, so every case
-- waits that out; ten seconds is long enough for both conscripts to board and an unloaded bunker to empty, and
-- fifteen for a shot at four cells' range to land.
BuildUpDelay = DateTime.Seconds(5)
EnterDelay = DateTime.Seconds(10)
FireDelay = DateTime.Seconds(15)

-- Both conscripts board the bunker; only a cargo type of Occupier lets them in, so this fails when the rules
-- import has not given it to them. A case with no onDone is the last one; its verdict ends the run.
RunGarrison = function(bunker, conscripts, onDone)
	for _, conscript in ipairs(conscripts) do
		conscript.Garrison(bunker)
	end

	Trigger.AfterDelay(EnterDelay, function()
		local count = bunker.PassengerCount

		TestMap.Report("garrison", count == #conscripts, count .. " of " .. #conscripts .. " aboard")

		if count == #conscripts and onDone then
			onDone()
		end
	end)
end

-- A unit an order of its owner's couldn't bring in, an enemy's or one without a cargo type the bunker takes, is
-- turned away at the door: the count stays where it was and the unit stands on the field. It is removed
-- afterwards, so only the garrison can shoot in the later cases.
RunTurnedAway = function(case, type, owner, cell, bunker, garrisoned, onDone)
	local unit = Actor.Create(type, true, { Owner = owner, Location = cell })
	-- A dog isn't even a soldier who could be told to go in, so a player's click on the bunker is all it gets.
	if unit.HasProperty("Garrison") then
		unit.Garrison(bunker)
	else
		unit.ClickOn(bunker)
	end

	Trigger.AfterDelay(EnterDelay, function()
		local count = bunker.PassengerCount
		local refused = count == garrisoned and unit.IsInWorld

		TestMap.Report(case, refused, count .. " aboard with the " .. type .. " "
			.. (unit.IsInWorld and "still on the field" or "gone"))

		if refused then
			unit.Destroy()
			onDone()
		end
	end)
end

-- An enemy engineer has no weapon of its own; only the garrison inside can shoot it, so it dies.
RunFires = function(onDone)
	local target = Actor.Create("engineer", true, { Owner = Enemy, Location = EngineerCell })

	Trigger.AfterDelay(FireDelay, function()
		local detail = target.IsDead and "the engineer died" or "the engineer had " .. target.Health .. " health left"
		TestMap.Report("fires", target.IsDead, detail)

		if target.IsDead then
			onDone()
		end
	end)
end

-- The bunker unloads and both conscripts are back on the field.
RunUnload = function(bunker, conscripts, onDone)
	bunker.UnloadPassengers()

	Trigger.AfterDelay(EnterDelay, function()
		local count = bunker.PassengerCount
		local out = 0

		for _, conscript in ipairs(conscripts) do
			if conscript.IsInWorld then
				out = out + 1
			end
		end

		TestMap.Report("unload", count == 0 and out == #conscripts, count .. " aboard and "
			.. out .. " of " .. #conscripts .. " conscripts back on the field")

		if count == 0 and out == #conscripts then
			onDone()
		end
	end)
end

-- The conscripts stand beside the bunker, so they would be inside long before it has folded up.
RunClosesForSale = function(bunker, conscripts)
	bunker.Sell()
	for _, conscript in ipairs(conscripts) do
		conscript.Garrison(bunker)
	end

	local most = 0
	TestMap.Poll(1, EnterDelay, function()
		if bunker.IsInWorld then
			most = math.max(most, bunker.PassengerCount)
		end

		return not bunker.IsInWorld
	end, function()
		TestMap.Report("closes-for-sale", most == 0, most .. " went in while it was being sold")
	end, function()
		TestMap.Report("closes-for-sale", false, "the bunker was never sold")
	end)
end

WorldLoaded = function()
	TestMap.Start("bunker", { "enemy-refused", "garrison", "dog-refused", "guardian-refused", "fires", "unload",
		"closes-for-sale" })

	local bunker = Actor.Create("nabnkr", true, { Owner = Tester, Location = BunkerCell })
	local conscripts = {}
	for _, cell in ipairs(ConscriptCells) do
		conscripts[#conscripts + 1] = Actor.Create("e2", true, { Owner = Tester, Location = cell })
	end

	TestMap.Look(BunkerCell)

	-- The build-up has to end before the garrison can fire.
	Trigger.AfterDelay(BuildUpDelay, function()
		RunTurnedAway("enemy-refused", "e2", Enemy, EnemyConscriptCell, bunker, 0, function()
			RunGarrison(bunker, conscripts, function()
				RunTurnedAway("dog-refused", "dog", Tester, DogCell, bunker, #conscripts, function()
					RunTurnedAway("guardian-refused", "ggi", Tester, GuardianCell, bunker, #conscripts, function()
						RunFires(function()
							RunUnload(bunker, conscripts, function()
								RunClosesForSale(bunker, conscripts)
							end)
						end)
					end)
				end)
			end)
		end)
	end)
end
