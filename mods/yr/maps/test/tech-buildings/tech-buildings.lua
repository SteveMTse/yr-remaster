--[[
   Regression test for the tech buildings: neutral buildings that serve whoever an engineer takes them for, and stop
   serving him once another player's engineer takes them.

   It plays itself. Run
     tools/testmaps/run_test_map.py tech-buildings
   which starts the game on this map and prints the "TEST tech-buildings" lines of the lua log.
   Tester, whose country is America, Enemy, who is Soviet, and Yurian, of the Yuri side, are each other's enemies. The
   map places the buildings, each neutral, and a base of Tester's that trains soldiers and vehicles. Its rules give them
   numbers of the map's own, and let the secret labs hold two items of other countries:
     derrick-idles       a derrick pays its neutral holder nothing;
     derrick-pays        taken, it pays Tester the map's sum at once, nothing more until its time between payments
                         has passed from then, and from then on;
     derrick-changes     taken by Enemy, it pays him, and Tester no longer;
     power-plant         a power plant adds to Tester's power, and once Enemy takes it, to Enemy's alone;
     machine-shops       a machine shop mends Tester's tank from afar, and not his soldier; a second one mends it twice
                         as fast; none does once both are destroyed;
     hospitals           the two kinds of hospital do so for his soldier, and not for his tank;
     mending-edges       a machine shop and a hospital mend a ship and the beasts of the sea too, but no tank that a
                         legionnaire holds, and a tank that changes hands only for its new owner's shop;
     secret-labs         Tester can build neither item; one lab gives him one of them, a second lab the other, and the
                         first one's is gone again once Enemy takes that lab;
     lab-lost            what a lab gives is cancelled and refunded when the lab falls, and with more labs than items
                         one holds nothing;
     outpost             an outpost leaves an enemy's soldier alone until Tester takes it, and then kills him;
     yuri-airport        a tech airport that Yurian takes drops initiates where Yurian says.
   Each case starts when the one before it has passed, so a failed case ends the run. The camera looks at each case's
   building as it starts, so a run can also be watched.
]]

Tester = Player.GetPlayer("Tester")
Enemy = Player.GetPlayer("Enemy")
Yurian = Player.GetPlayer("Yurian")

-- The buildings map.yaml names.
-- luacheck: read globals Derrick PowerPlant MachineShop SecondShop Hospital SecondHospital FirstLab SecondLab Outpost
-- luacheck: read globals Airport

-- An engineer starts three cells west of what he takes, so he is there within seconds.
CaptureTimeout = DateTime.Minutes(1)
EngineerOffset = CVec.New(-3, 1)

-- Long enough for a building to show that it does nothing, and for several payments of the map's derrick.
WatchDelay = DateTime.Seconds(5)

-- What the map's derrick pays its taker at once, and the ticks after which it pays next; rules.yaml sets both.
DerrickSum = 300
DerrickInterval = 25

-- Actors a script creates join the world only at the end of the tick.
SettleDelay = DateTime.Seconds(1)

DropCell = CPos.New(90, -10)

-- How many cells from there the plane's soldiers may come down, one after another.
DropSpread = 8

-- Where the hurt ones stand whom the machine shops and the hospitals mend.
MendingCell = CPos.New(76, -8)

-- Where the script puts buildings of its own, eight cells apart.
SparePlace = CPos.New(60, 6)

-- Enough for what the secret labs give Tester to build.
StartingCash = 50000

-- Reports the case and goes on to the next one if it has passed.
Finish = function(case, passed, detail, onDone)
	TestMap.Report(case, passed, detail)
	if passed then
		onDone()
	end
end

-- Sends one of the player's engineers into the building and calls onTaken once it is the player's.
Take = function(case, player, engineerType, building, onTaken)
	local engineer = Actor.Create(engineerType, true, { Owner = player, Location = building.Location + EngineerOffset })
	Trigger.AfterDelay(SettleDelay, function()
		engineer.Capture(building)
		TestMap.WaitFor(case, function() return building.Owner == player end, CaptureTimeout, onTaken,
			"the engineer never took the " .. building.Type)
	end)
end

RunDerrickIdles = function(onDone)
	local case = "derrick-idles"
	TestMap.Look(Derrick.Location)
	local neutral = Player.GetPlayer("Neutral")
	local before = neutral.Cash
	Trigger.AfterDelay(WatchDelay, function()
		Finish(case, neutral.Cash == before, "the neutral holder had " .. before .. " and later " .. neutral.Cash,
			onDone)
	end)
end

-- Take finds the new owner only within a second, so the cash is looked at from the tick of the capture: one tick
-- after it, and three ticks before the first payment is due.
RunDerrickPays = function(onDone)
	local case = "derrick-pays"
	TestMap.Look(Derrick.Location)
	local before = Tester.Cash
	local atOnce, waited
	Trigger.OnCapture(Derrick, function()
		if atOnce ~= nil then
			return
		end

		Trigger.AfterDelay(1, function()
			atOnce = Tester.Cash
			Trigger.AfterDelay(DerrickInterval - 3, function()
				waited = Tester.Cash
			end)
		end)
	end)

	Take(case, Tester, "engineer", Derrick, function()
		Trigger.AfterDelay(WatchDelay, function()
			Finish(case, atOnce == before + DerrickSum and waited == atOnce and Tester.Cash > atOnce, "Tester had "
				.. before .. ", " .. tostring(atOnce) .. " as the derrick was taken, " .. tostring(waited)
				.. " just before its next payment was due and " .. Tester.Cash .. " later", onDone)
		end)
	end)
end

RunDerrickChanges = function(onDone)
	local case = "derrick-changes"
	TestMap.Look(Derrick.Location)
	Take(case, Enemy, "sengineer", Derrick, function()
		local testers, enemys = Tester.Cash, Enemy.Cash
		Trigger.AfterDelay(WatchDelay, function()
			Finish(case, Tester.Cash == testers and Enemy.Cash > enemys, "after Enemy took the derrick, Tester's "
				.. "cash went from " .. testers .. " to " .. Tester.Cash .. " and Enemy's from " .. enemys .. " to "
				.. Enemy.Cash, onDone)
		end)
	end)
end

RunPowerPlant = function(onDone)
	local case = "power-plant"
	TestMap.Look(PowerPlant.Location)
	local testers, enemys = Tester.PowerProvided, Enemy.PowerProvided
	Take(case, Tester, "engineer", PowerPlant, function()
		local held = Tester.PowerProvided
		Take(case, Enemy, "sengineer", PowerPlant, function()
			local passed = held > testers and Tester.PowerProvided == testers and Enemy.PowerProvided > enemys
			Finish(case, passed, "Tester's power was " .. testers .. ", " .. held .. " with the plant and "
				.. Tester.PowerProvided .. " without it; Enemy's went from " .. enemys .. " to " .. Enemy.PowerProvided, onDone)
		end)
	end)
end

-- Hurts each to half of its health and calls onSeen after WatchDelay with how much each has regained, in their order.
WatchMending = function(actors, onSeen)
	local halves, regained = { }, { }
	for i, actor in ipairs(actors) do
		halves[i] = math.floor(actor.MaxHealth / 2)
		actor.Health = halves[i]
	end

	Trigger.AfterDelay(WatchDelay, function()
		for i, actor in ipairs(actors) do
			regained[i] = actor.Health - halves[i]
		end

		onSeen(regained)
	end)
end

-- The buildings mend the one and not the other, wherever he is: both stand by Tester's own base. The second building
-- doubles what the first gives, give or take a pulse at either end of the watch.
RunMending = function(case, buildings, mendedType, otherType, onDone)
	TestMap.Look(buildings[1].Location)
	local mended = Actor.Create(mendedType, true, { Owner = Tester, Location = MendingCell })
	local other = Actor.Create(otherType, true, { Owner = Tester, Location = MendingCell + CVec.New(2, 0) })
	local seen, strays = { }, 0
	local Watch = function(onSeen)
		Trigger.AfterDelay(SettleDelay, function()
			WatchMending({ mended, other }, function(regained)
				seen[#seen + 1] = regained[1]
				strays = strays + regained[2]
				onSeen()
			end)
		end)
	end

	Watch(function()
		Take(case, Tester, "engineer", buildings[1], function()
			Watch(function()
				Take(case, Tester, "engineer", buildings[2], function()
					Watch(function()
						buildings[1].Kill()
						buildings[2].Kill()
						Watch(function()
							local passed = seen[1] == 0 and seen[2] > 0 and seen[3] > 1.5 * seen[2] and seen[4] == 0
							mended.Destroy()
							other.Destroy()
							Finish(case, passed and strays == 0, "the " .. mendedType .. " regained " .. seen[1]
								.. " with no building, " .. seen[2] .. " with one, " .. seen[3] .. " with two and " .. seen[4]
								.. " once they fell; the " .. otherType .. " " .. strays .. " in all", onDone)
						end)
					end)
				end)
			end)
		end)
	end)
end

RunMachineShops = function(onDone)
	RunMending("machine-shops", { MachineShop, SecondShop }, "hurt.tank", "hurt.soldier", onDone)
end

RunHospitals = function(onDone)
	RunMending("hospitals", { Hospital, SecondHospital }, "hurt.soldier", "hurt.tank", onDone)
end

-- Calls onAnswer with whether Tester's queues take each of the two items, once they have built what they took. The
-- queue drops an order it can't build without a word, so the answer shows a tick later.
AskForSecrets = function(case, onAnswer)
	Tester.Build({ "snipe" })
	Tester.Build({ "tnkd" })
	Trigger.AfterDelay(1, function()
		local sniper, destroyer = Tester.IsProducing("snipe"), Tester.IsProducing("tnkd")
		TestMap.WaitFor(case, function() return not Tester.IsProducing("snipe") and not Tester.IsProducing("tnkd") end,
			TestMap.TrainTimeout, function() onAnswer(sniper, destroyer) end, "what the lab gave was never built")
	end)
end

-- What Tester's last lab gives him, for the case after this one.
local lastSecret

RunSecretLabs = function(onDone)
	local case = "secret-labs"
	TestMap.Look(FirstLab.Location)
	Tester.Cash = StartingCash
	AskForSecrets(case, function(sniper, destroyer)
		local before = sniper or destroyer
		Take(case, Tester, "engineer", FirstLab, function()
			AskForSecrets(case, function(firstSniper, firstDestroyer)
				Take(case, Tester, "engineer", SecondLab, function()
					AskForSecrets(case, function(bothSniper, bothDestroyer)
						Take(case, Enemy, "sengineer", FirstLab, function()
							AskForSecrets(case, function(lastSniper, lastDestroyer)
								local one = firstSniper ~= firstDestroyer
								local other = lastSniper == firstDestroyer and lastDestroyer == firstSniper
								lastSecret = lastSniper and "snipe" or "tnkd"
								Finish(case, not before and one and bothSniper and bothDestroyer and other,
									"any before: " .. tostring(before) .. "; one lab, one item: " .. tostring(one)
									.. "; two labs, both: " .. tostring(bothSniper and bothDestroyer)
									.. "; without the first, the second's alone: " .. tostring(other), onDone)
							end)
						end)
					end)
				end)
			end)
		end)
	end)
end

-- Enemy still holds the first lab, and so one of the two items. Of two new labs, one draws the item that fell with
-- Tester's lab, and nothing is left for the other: Tester has the item with one of them and not with the other.
RunLabLost = function(onDone)
	local case = "lab-lost"
	TestMap.Look(SecondLab.Location)
	local cash = Tester.Cash
	Tester.Build({ lastSecret })
	Trigger.AfterDelay(1, function()
		local begun = Tester.IsProducing(lastSecret)
		SecondLab.Kill()
		Trigger.AfterDelay(SettleDelay, function()
			local cancelled = not Tester.IsProducing(lastSecret) and Tester.Cash == cash
			local new = Actor.Create("caslab", true, { Owner = Tester, Location = SparePlace })
			local newer = Actor.Create("caslab", true, { Owner = Tester, Location = SparePlace + CVec.New(8, 0) })
			local AskWith = function(newOwner, newerOwner, onAnswer)
				new.Owner = newOwner
				newer.Owner = newerOwner
				Trigger.AfterDelay(SettleDelay, function()
					AskForSecrets(case, function(sniper, destroyer)
						local wrong = lastSecret == "snipe" and destroyer or lastSecret == "tnkd" and sniper
						onAnswer(sniper or destroyer, wrong)
					end)
				end)
			end

			Trigger.AfterDelay(SettleDelay, function()
				AskWith(Tester, Enemy, function(withNew, wrongNew)
					AskWith(Enemy, Tester, function(withNewer, wrongNewer)
						local one = withNew ~= withNewer and not wrongNew and not wrongNewer
						Finish(case, begun and cancelled and one, "begun: " .. tostring(begun)
							.. "; cancelled and refunded with its lab: " .. tostring(cancelled)
							.. "; of two new labs, one has it and the other nothing: " .. tostring(one), onDone)
					end)
				end)
			end)
		end)
	end)
end

-- The machine shop mends a ship and the hospital a dolphin and a squid. The shop leaves out a tank that a legionnaire
-- holds, and one that has changed hands until its new owner has a shop.
RunMendingEdges = function(onDone)
	local case = "mending-edges"
	TestMap.Look(MendingCell)
	local Place = function(type, owner, column)
		local actor = Actor.Create(type, true, { Owner = owner, Location = MendingCell + CVec.New(column, 0) })
		actor.Stance = "HoldFire"
		return actor
	end

	local PlaceBuilding = function(type, owner, column)
		return Actor.Create(type, true, { Owner = owner, Location = SparePlace + CVec.New(column, 0) })
	end

	local ship, dolphin, squid = Place("dest", Tester, 0), Place("dlph", Tester, 2), Place("sqd", Tester, 4)
	local tank, legionnaire = Place("hurt.tank", Tester, 6), Place("cleg", Enemy, 9)
	local crew = { ship, dolphin, squid, tank }
	local seen = { }
	local Watch = function(name, onSeen)
		Trigger.AfterDelay(SettleDelay, function()
			WatchMending(crew, function(regained)
				seen[name] = regained
				onSeen()
			end)
		end)
	end

	local shop = PlaceBuilding("camach", Tester, 16)
	Watch("shop", function()
		shop.Destroy()
		local hospital = PlaceBuilding("cahosp", Tester, 24)
		Watch("hospital", function()
			hospital.Destroy()
			PlaceBuilding("camach", Tester, 16)
			legionnaire.Attack(tank, true, true)
			Trigger.AfterDelay(SettleDelay, function()
				Watch("held", function()
					legionnaire.Destroy()
					tank.Owner = Enemy
					Watch("taken", function()
						PlaceBuilding("camach", Enemy, 32)
						Watch("enemys", function()
							local Mended = function(name, ofShip, ofBeasts, ofTank)
								local by = seen[name]
								return (by[1] > 0) == ofShip and (by[2] > 0) == ofBeasts and (by[3] > 0) == ofBeasts
									and (by[4] > 0) == ofTank
							end

							local passed = Mended("shop", true, false, true) and Mended("hospital", false, true, false)
								and Mended("held", true, false, false) and Mended("taken", true, false, false)
								and Mended("enemys", true, false, true)
							local told = { }
							for _, name in ipairs({ "shop", "hospital", "held", "taken", "enemys" }) do
								told[#told + 1] = name .. " " .. table.concat(seen[name], "/")
							end

							Finish(case, passed, "ship/dolphin/squid/tank regained: " .. table.concat(told, ", "), function()
								for _, actor in ipairs(crew) do
									actor.Destroy()
								end

								onDone()
							end)
						end)
					end)
				end)
			end)
		end)
	end)
end

RunOutpost = function(onDone)
	local case = "outpost"
	TestMap.Look(Outpost.Location)
	local target = Actor.Create("e2", true, { Owner = Enemy, Location = Outpost.Location + CVec.New(-4, 0) })
	target.Stance = "HoldFire"

	Trigger.AfterDelay(WatchDelay, function()
		if target.IsDead or target.Health < target.MaxHealth then
			TestMap.Report(case, false, "the neutral outpost fired at a soldier")
			return
		end

		Take(case, Tester, "engineer", Outpost, function()
			TestMap.WaitFor(case, function() return target.IsDead end, DateTime.Minutes(1), function()
				TestMap.Report(case, true, "the outpost killed the enemy's soldier once Tester had taken it")
				onDone()
			end, "Tester's outpost never killed the enemy's soldier")
		end)
	end)
end

RunYuriAirport = function(onDone)
	local case = "yuri-airport"
	TestMap.Look(Airport.Location)
	Take(case, Yurian, "yengineer", Airport, function()
		TestMap.WhenPowerReady(Yurian, "YuriParatroopers", case, function()
			TestMap.Look(DropCell)
			Yurian.OrderSupportPower("YuriParatroopers", DropCell)
			local HasLanded = function()
				for _, initiate in ipairs(Yurian.GetActorsByType("init")) do
					local away = initiate.Location - DropCell
					if math.abs(away.X) <= DropSpread and math.abs(away.Y) <= DropSpread then
						return true
					end
				end

				return false
			end

			TestMap.WaitFor(case, HasLanded, DateTime.Minutes(1), function()
				TestMap.Report(case, true, "Yurian's initiates dropped where he said")
				onDone()
			end, "no initiate ever dropped near the cell")
		end)
	end)
end

WorldLoaded = function()
	TestMap.Start("tech-buildings", {
		"derrick-idles",
		"derrick-pays",
		"derrick-changes",
		"power-plant",
		"machine-shops",
		"hospitals",
		"mending-edges",
		"secret-labs",
		"lab-lost",
		"outpost",
		"yuri-airport"
	})

	TestMap.RunInTurn({
		RunDerrickIdles,
		RunDerrickPays,
		RunDerrickChanges,
		RunPowerPlant,
		RunMachineShops,
		RunHospitals,
		RunMendingEdges,
		RunSecretLabs,
		RunLabLost,
		RunOutpost,
		RunYuriAirport
	})
end
