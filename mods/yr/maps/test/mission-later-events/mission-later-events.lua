--[[
   Regression test for the events of triggers that only the later campaigns have (docs/design/mission-player.md);
   mission-later-triggers has their other triggers.

   It plays itself. Run
     tools/testmaps/run_test_map.py mission-later-events
   which starts the game on this map and prints the "TEST mission-later-events" lines of the lua log.
   triggers.yaml holds the triggers. This script springs those that have no events and counts how often the others
   spring. The map is black but for what the player's scout, soldier and transport see, and an ally's plant. The cases
   all run at once, each at a place of its own and with houses of their own:
     trains-soldier        a house's trigger that waits for one type of soldier springs once the house's barracks has
                           trained one, but not for another type, nor for one that the script puts on the map, nor for
                           the copy that the house's cloning vat makes of each, nor for one that another house's
                           barracks trains;
     builds-vehicle        one that waits for one type of vehicle springs once the house's war factory has made one,
                           but not for another type, nor for one that another house's war factory makes;
     builds-aircraft       one that waits for an aircraft springs once the house's airforce command has made one;
     half-health           a car that an enemy's shot leaves with less than half of its health springs the trigger that
                           waits for that in combat; health that the script takes, or a trigger's blast, springs only
                           the one that waits for a quarter by whatever it was; an enemy's shot below a quarter springs
                           both that wait in combat;
     counts-friendly-fire  a friend's shot counts as well;
     discovers-house       a trigger that waits until the player has seen something of a house's springs once the scout
                           has come up to the house's plant, and not while the scout stood far off. One for the player's
                           ally springs at once, as the player sees its plant far off; one for the house that a soldier
                           of the player's goes over to, once he has. One for a house of which the player sees only a
                           lamp never springs, nor one for the house of a soldier in the player's transport. One for
                           the house of a car beside the plant, which a trigger enables once the car is gone and the
                           scout has left, springs at once.
]]

-- The actors that the map places by name; the script sets the health of the first two and the owner of the third.
-- luacheck: globals HalfStruck FriendStruck Turncoat
-- luacheck: read globals TrainerBarracks OtherTrainerBarracks MakerFactory OtherMakerFactory FlyerAirfield
-- luacheck: read globals RedShooter RedSecondShooter FriendsShooter HiddenPlant EarlyCar Scout Ferry

Trainer = Player.GetPlayer("Trainer")
OtherTrainer = Player.GetPlayer("OtherTrainer")
Maker = Player.GetPlayer("Maker")
OtherMaker = Player.GetPlayer("OtherMaker")
Flyer = Player.GetPlayer("Flyer")
Turned = Player.GetPlayer("Turned")
Rider = Player.GetPlayer("Rider")

-- Beside the plant and the car, so close that the scout sees them from there and nowhere farther off on its way.
Lookout = CPos.New(64, 40)

-- Where the rider seems to stand while he sits in the transport: in the scout's sight as it stands at its post.
RiderPlace = CPos.New(102, 30)

-- The cases follow, in the order of the list above.

Watch("trained-conscript")
TrainsSoldier = function()
	PlaySteps("trains-soldier", {
		{
			After = "the house's barracks had trained a flak trooper, whom the vat copied",
			Act = function() TrainerBarracks.Produce("flakt") end,
			Until = function() return #Trainer.GetActorsByType("flakt") == 2 end,
			Sprang = { ["trained-conscript"] = 0 }
		},
		{
			After = "the script had put a conscript of the house's on the map",
			Act = function() Actor.Create("e2", true, { Owner = Trainer, Location = CPos.New(26, -6) }) end,
			Until = function() return #Trainer.GetActorsByType("e2") == 1 end,
			Sprang = { ["trained-conscript"] = 0 }
		},
		{
			After = "the barracks had trained a conscript, whom the vat copied",
			Act = function() TrainerBarracks.Produce("e2") end,
			Until = function() return #Trainer.GetActorsByType("e2") == 3 end,
			Sprang = { ["trained-conscript"] = 1 }
		},
		{
			After = "another house's barracks had trained one",
			Act = function() OtherTrainerBarracks.Produce("e2") end,
			Until = function() return #OtherTrainer.GetActorsByType("e2") == 1 end,
			Sprang = { ["trained-conscript"] = 1 }
		}
	})
end

Watch("made-rhino")
BuildsVehicle = function()
	PlaySteps("builds-vehicle", {
		{
			After = "the house's war factory had made a flak track",
			Act = function() MakerFactory.Produce("htk") end,
			Until = function() return #Maker.GetActorsByType("htk") == 1 end,
			Sprang = { ["made-rhino"] = 0 }
		},
		{
			After = "it had made a rhino tank",
			Act = function() MakerFactory.Produce("htnk") end,
			Until = function() return #Maker.GetActorsByType("htnk") == 1 end,
			Sprang = { ["made-rhino"] = 1 }
		},
		{
			After = "another house's war factory had made one",
			Act = function() OtherMakerFactory.Produce("htnk") end,
			Until = function() return #OtherMaker.GetActorsByType("htnk") == 1 end,
			Sprang = { ["made-rhino"] = 1 }
		}
	})
end

Watch("made-harrier")
BuildsAircraft = function()
	PlaySteps("builds-aircraft", {
		{
			After = "the house's airforce command had made a harrier",
			Act = function() FlyerAirfield.Produce("orca") end,
			Until = function() return #Flyer.GetActorsByType("orca") == 1 end,
			Sprang = { ["made-harrier"] = 1 }
		}
	})
end

Watch("half-in-combat", "quarter-in-combat", "quarter-at-all")
HalfHealth = function()
	local whole = HalfStruck.MaxHealth
	PlaySteps("half-health", {
		{
			After = "the script had left the car a little more than half of its health",
			Act = function() HalfStruck.Health = whole / 2 + whole / 20 end,
			Sprang = { ["half-in-combat"] = 0, ["quarter-in-combat"] = 0, ["quarter-at-all"] = 0 }
		},
		{
			After = "an enemy's shot had left it less than a half",
			Act = function() RedShooter.Attack(HalfStruck, false, true) end,
			Until = function() return HalfStruck.Health < whole / 2 end,
			Sprang = { ["half-in-combat"] = 1, ["quarter-in-combat"] = 0, ["quarter-at-all"] = 0 }
		},
		{
			After = "the script had left it a little less than a quarter",
			Act = function() HalfStruck.Health = whole / 4 - whole / 40 end,
			Sprang = { ["half-in-combat"] = 1, ["quarter-in-combat"] = 0, ["quarter-at-all"] = 1 }
		},
		{
			After = "a trigger's blast had hit it",
			Act = function() Mission.Force("blasts") end,
			Until = function() return HalfStruck.Health < whole / 4 - whole / 40 end,
			Sprang = { ["half-in-combat"] = 1, ["quarter-in-combat"] = 0, ["quarter-at-all"] = 2 }
		},
		{
			After = "another enemy's shot had hit it",
			Act = function() RedSecondShooter.Attack(HalfStruck, false, true) end,
			Until = function() return HalfStruck.Health < whole / 8 end,
			Sprang = { ["half-in-combat"] = 2, ["quarter-in-combat"] = 1, ["quarter-at-all"] = 3 }
		}
	})
end

Watch("friend-half-in-combat")
CountsFriendlyFire = function()
	local whole = FriendStruck.MaxHealth
	PlaySteps("counts-friendly-fire", {
		{
			After = "the script had left the car a little more than half of its health",
			Act = function() FriendStruck.Health = whole / 2 + whole / 20 end,
			Sprang = { ["friend-half-in-combat"] = 0 }
		},
		{
			After = "a friend's shot had left it less than a half",
			Act = function() FriendsShooter.Attack(FriendStruck, false, true) end,
			Until = function() return FriendStruck.Health < whole / 2 end,
			Sprang = { ["friend-half-in-combat"] = 1 }
		}
	})
end

-- What the triggers that wait for a house should have sprung by then. Never the one for the house of which the player
-- sees only a lamp, nor the one for the rider's house.
local function Seen(hidden, partner, turned, early)
	return {
		["hidden-seen"] = hidden, ["partner-seen"] = partner, ["turned-seen"] = turned, ["early-seen-late"] = early,
		["unseen-seen"] = 0, ["rider-seen"] = 0
	}
end

Watch("hidden-seen", "partner-seen", "turned-seen", "early-seen-late", "unseen-seen", "rider-seen")
DiscoversHouse = function()
	Ferry.LoadPassenger(Actor.Create("e1", false, { Owner = Rider, Location = RiderPlace }))

	local post = Scout.Location
	local since
	PlaySteps("discovers-house", {
		{
			After = "the scout had stood far off for a while",
			Until = function() return DateTime.GameTime > DateTime.Seconds(4) end,
			Sprang = Seen(0, 1, 0, 0)
		},
		{
			After = "a soldier of the player's had gone over to another house",
			Act = function()
				Turncoat.Owner = Turned
				since = DateTime.GameTime
			end,
			Until = function() return DateTime.GameTime > since + DateTime.Seconds(1) end,
			Sprang = Seen(0, 1, 1, 0)
		},
		{
			After = "the scout had come up to the plant and the car",
			Act = function() Scout.Move(Lookout) end,
			Until = function() return Scout.Location == Lookout end
		},
		{
			-- A building shows itself to the player in the ticks after the scout's sight reaches it.
			After = "the scout had stood there for a moment",
			Act = function() since = DateTime.GameTime end,
			Until = function() return DateTime.GameTime > since + DateTime.Seconds(1) end,
			Sprang = Seen(1, 1, 1, 0)
		},
		{
			After = "the plant and the car were destroyed and the scout had gone back",
			Act = function()
				HiddenPlant.Kill()
				EarlyCar.Kill()
				Scout.Move(post)
			end,
			Until = function() return Scout.Location == post end,
			Sprang = Seen(1, 1, 1, 0)
		},
		{
			After = "a trigger had enabled one that waits for the car's house",
			Act = function() Mission.Force("enables-late") end,
			Sprang = Seen(1, 1, 1, 1)
		}
	})
end

WorldLoaded = function()
	TestMap.Start("mission-later-events", {
		"trains-soldier", "builds-vehicle", "builds-aircraft", "half-health", "counts-friendly-fire", "discovers-house"
	})

	TestMap.Look(Mission.Waypoint(10))

	-- The mission begins in the tick after the one that loads the script.
	Trigger.AfterDelay(1, function()
		Utils.Do({ TrainsSoldier, BuildsVehicle, BuildsAircraft, HalfHealth, CountsFriendlyFire, DiscoversHouse },
			function(case) case() end)
	end)
end
