--[[
   Regression test for what a mission's houses do by themselves, and for what triggers do to them
   (docs/design/mission-player.md, "Houses").

   It plays itself. Run
     tools/testmaps/run_test_map.py mission-houses
   which starts the game on this map and prints the "TEST mission-houses" lines of the lua log.
   triggers.yaml holds the houses' plans, their AI triggers and teams, and the triggers that this script springs. The
   cases all run at once, each house at a place of its own:
     waits-for-production      a house whose production hasn't begun builds nothing for its teams;
     builds-for-team           once it has, it builds the two soldiers that a team lacks and pays for just those,
                               although the player can't build them and a team before that one waits for a type that
                               nobody can;
     keeps-harvesting          the miner of a house that guards its area goes on harvesting;
     replaces-miner            a house that replaces its miners builds one for the one that it lost,
     leaves-miner-lost         and another house doesn't;
     builds-in-order           a house puts up its plan's first building first, where a soldier of its own stood;
     builds-nearby             it puts up the second near its place, where another's building stands,
     builds-all                then the third, and pays for just these three;
     rebuilds                  it puts up again what it lost;
     builds-off-edge           a house puts up a building that its plan has past the map's edge near its place, on
                               the map,
     gives-up-off-map          but none that its plan has far beyond the edge, and pays for just the others;
     builds-unlisted           a house puts up what its plan lists though no queue lists it or nobody is to build it,
                               and pays for just those;
     waits-for-money           one that has no money for such a building waits,
     refunds-unlisted          and has back the ore and the cash that it paid once it loses its yard on the way;
     slows-unlisted            in low power such a building takes about three times as long;
     builds-walls              a house puts up its plan's walls in their places and pays for just those, although one
                               before them has no place: a soldier of its own is there and won't step aside, or a
                               building;
     rebuilds-wall             it puts up again one that it lost, and the first once the soldier is gone;
     repairs                   a house that repairs does so, also with a building that isn't to be sold;
     sells-unrepaired          it sells one that is nearly lost and that it isn't to repair;
     sells-lost                a house that only sells does so with a building that is nearly lost,
     spares                    but not with one that isn't to be sold, that a trigger waits for or that is sound,
                               nor with its yard;
     draws-when-told           a house makes teams of its own once a trigger has it begin;
     keeps-few-defenders       of those that defend its base it has as many as the rules say,
     waits-for-condition       another kind comes once the enemy owns what its AI trigger asks for,
     keeps-to-most             and then the house has as many as it may;
     leaves-others-triggers    it draws none that is for another house, side or difficulty, or for more technology;
     stops-drawing             told to stop, it makes no team for those that it lost,
     draws-again               until it is told to begin again;
     gives-up-unfilled         a team that lacks somebody whom the house can't get lets the others go after a while;
     gives-teams-away          one that its script gives to another house no longer counts among those that the first
                               may have at once,
     learns-from-given         and the success that it has there makes the first house draw the same trigger again,
     counts-given-to-limit     but it still counts among those of its type, of which there may be no more;
     fires-at-target           a superweapon that a trigger charges is fired at once, where a trigger has it aim;
     fires-at-dearest          with neither, it is fired as soon as the time is over that a trigger gave it, at the
                               dearest of the enemy's buildings;
     goes-on-uncurtained       a team doesn't wait for an iron curtain that is far from charged;
     waits-for-curtain         it does for one that is nearly charged, and then no shot harms it;
     leaves-persons-power      the player's own is left to them, however charged: a team of theirs goes on without;
     shifts-team               a chronosphere puts a whole team beside the nearest of the enemy's factories, before the
                               team goes on with its script;
     sells-out                 a house whose base a trigger sells is paid for it,
     crews-hunt                and all its units, those too who come out of the buildings, attack the enemy;
     drops-ground              a tank that fires at the ground leaves that when all are to hunt, however often they are
                               told;
     makes-enemies             two friends whom a trigger makes enemies shoot at each other,
     captures-from-former      and one can capture the other's building;
     creates-building          a trigger puts up a building where another's tank stands, which is moved aside;
     restores-buildings        the buildings that the map gave a house are whole and there again, but for the one that
                               another house took;
     changes-hands             all that a house has becomes another's;
     frees-captives            if a controller is among it, whom he controls goes back to its first house;
     destroys-ships            a trigger destroys a house's ships only,
     destroys-land-units       its infantry and vehicles only,
     destroys-buildings        its buildings only,
     destroys-everything       or all;
     loses-member              a team one of whose members becomes another house's goes on without it.
]]

-- The actors that the map places: see each case.
-- luacheck: read globals DiggersMine Loiterer Squatter Sentry MendedPlant UnmendedPlant UnsoldPlant LostPlant
-- luacheck: read globals KeptPlant RefundersYard
-- luacheck: read globals TaggedPlant SoundPlant SellersYard CheapPlant DearWorks Silo QuittersPlant QuittersHand
-- luacheck: read globals WaitingSoldier QuittersTank
-- luacheck: read globals HuntedPlant QuarryPlant ShootersPlant FriendsTank FriendsEngineer FellowsSoldier FellowsPlant
-- luacheck: read globals AnchorsWorks Jailer Captive
-- luacheck: globals TakenPlant
-- luacheck: read globals WornPlant FelledPlant ShutInTank DoomedPlant DoomedTank DoomedSoldier DoomedShip

-- The longest of the scenes takes half of this.
SceneTimeout = DateTime.Minutes(3)

-- Long enough for several looks of a house's, and for what it would begin then to be seen.
SettleDelay = DateTime.Seconds(6)

-- A member counts as having come within two cells, as the map's rules say, and stops soon after that.
NearEnough = 3

-- How near an attacker comes to a building, counted from its corner.
AttackRange = 9

OwnedBy = function(house, type)
	return Player.GetPlayer(house).GetActorsByType(type)
end

Funds = function(house)
	local player = Player.GetPlayer(house)
	return player.Cash + player.Resources
end

CostOf = function(...)
	local sum = 0
	for _, type in ipairs({ ... }) do
		sum = sum + Actor.Cost(type)
	end

	return sum
end

-- Leaves an actor a tenth of its health, with which a building counts as nearly lost.
HurtBadly = function(actor)
	actor.Health = math.floor(actor.MaxHealth / 10)
end

IsAlive = function(actor)
	return not actor.IsDead
end

IsStanding = function(building)
	return not building.IsDead and building.IsInWorld
end

-- The first building of a type that a house has at a cell, or nil.
BuildingAt = function(house, type, cell)
	return Utils.Where(OwnedBy(house, type), function(b) return IsStanding(b) and b.Location == cell end)[1]
end

-- Calls onTrue once check holds, looking every tick; fails the case if it doesn't in time.
Await = function(case, check, onTrue, failure)
	TestMap.Poll(1, SceneTimeout, check, onTrue, function() TestMap.Report(case, false, failure) end)
end

-- The same for a team's script that sets a variable.
WhenSet = function(case, variable, onSet)
	Await(case, function() return Mission.Local(variable) end, onSet, "the script never came to variable " .. variable)
end

-- The cases follow, in the order of the list above.

BuildsForTeam = function()
	local funds = Funds("Maker")
	Mission.Force("cannot-be-built")
	Mission.Force("two-soldiers")
	Trigger.AfterDelay(SettleDelay, function()
		TestMap.Report("waits-for-production", #OwnedBy("Maker", "e2") == 0 and Funds("Maker") == funds,
			#OwnedBy("Maker", "e2") .. " soldiers, " .. funds - Funds("Maker") .. " credits spent")

		Mission.Force("maker-builds")
		WhenSet("builds-for-team", 10, function()
			Trigger.AfterDelay(SettleDelay, function()
				local spent = funds - Funds("Maker")
				TestMap.Report("builds-for-team", #OwnedBy("Maker", "e2") == 2 and spent == CostOf("e2", "e2")
					and #OwnedBy("Maker", "shk") == 0, #OwnedBy("Maker", "e2") .. " soldiers for " .. spent .. " credits")
			end)
		end)
	end)
end

MinersOf = function(house)
	return Utils.Where(OwnedBy(house, "harv"), function(m) return m.IsInWorld end)
end

ReplacesMiner = function()
	local funds, miner = Funds("Digger"), MinersOf("Digger")[1]

	-- The place that a unit guards is where it first has nothing to do. The ore lies out of its reach from there.
	miner.Stop()
	Trigger.AfterDelay(SettleDelay, function() miner.FindResources() end)
	Await("keeps-harvesting", function() return Funds("Digger") > funds end, function()
		TestMap.Report("keeps-harvesting", #MinersOf("Digger") == 1, #MinersOf("Digger") .. " miner brought something home")
		MinersOf("Digger")[1].Kill()
		MinersOf("Pauper")[1].Kill()
		Await("replaces-miner", function() return #MinersOf("Digger") > 0 end, function()
			Trigger.AfterDelay(SettleDelay, function()
				TestMap.Report("replaces-miner", #MinersOf("Digger") == 1, #MinersOf("Digger") .. " miners")
				TestMap.Report("leaves-miner-lost", #MinersOf("Pauper") == 0, #MinersOf("Pauper") .. " miners")
			end)
		end, "no miner came")
	end, "the miner brought nothing home")
end

BuildsWalls = function()
	local funds = Funds("Waller")
	local first, last = CPos.New(170, -59), CPos.New(174, -59)

	-- Who is busy isn't asked to step aside.
	Sentry.Wait(DateTime.Minutes(10))
	Await("builds-walls", function() return BuildingAt("Waller", "nawall", last) ~= nil end, function()
		local spent = funds - Funds("Waller")
		TestMap.Report("builds-walls", #OwnedBy("Waller", "nawall") == 2 and BuildingAt("Waller", "nawall", first) == nil
			and spent == CostOf("nawall", "nawall"), #OwnedBy("Waller", "nawall") .. " walls for " .. spent .. " credits")

		BuildingAt("Waller", "nawall", last).Kill()
		Sentry.Stop()
		Sentry.Move(first + CVec.New(0, 6))
		Trigger.AfterDelay(1, function()
			Await("rebuilds-wall", function()
				return BuildingAt("Waller", "nawall", last) ~= nil and BuildingAt("Waller", "nawall", first) ~= nil
			end, function()
				TestMap.Report("rebuilds-wall", #OwnedBy("Waller", "nawall") == 3, "both in their places")
			end, "one of the two was never put up")
		end)
	end, "the last was never put up")
end

-- Edger's plan has its first plant past the map's bottom edge, its second far beyond it and its third on the map.
BuildsOffEdge = function()
	local funds = Funds("Edger")
	local pastEdge, onMap = CPos.New(124, 24), CPos.New(112, 14)
	Await("builds-off-edge", function() return #OwnedBy("Edger", "napowr") > 0 end, function()
		local distance = (OwnedBy("Edger", "napowr")[1].Location - pastEdge).Length
		TestMap.Report("builds-off-edge", distance > 0 and distance <= 10, distance .. " cells from its place")

		Await("gives-up-off-map", function() return BuildingAt("Edger", "napowr", onMap) ~= nil end, function()
			Trigger.AfterDelay(SettleDelay, function()
				local spent = funds - Funds("Edger")
				local isPaid = spent == CostOf("napowr", "napowr")
				TestMap.Report("gives-up-off-map", #OwnedBy("Edger", "napowr") == 2 and isPaid,
					spent .. " credits spent")
			end)
		end, "the plant on the map was never put up")
	end, "the plant past the edge was never put up")
end

BuildsBase = function()
	local funds = Funds("Builder")
	local first, second, third = CPos.New(70, -52), CPos.New(78, -52), CPos.New(70, -46)
	Await("builds-in-order", function() return #OwnedBy("Builder", "napowr") > 0 end, function()
		local isAside = Loiterer.IsInWorld and (Loiterer.Location.X < 70 or Loiterer.Location.X > 72
			or Loiterer.Location.Y < -52 or Loiterer.Location.Y > -51)
		TestMap.Report("builds-in-order", BuildingAt("Builder", "napowr", first) ~= nil and isAside
			and #OwnedBy("Builder", "nahand") == 0, "in its place, and the soldier stepped aside: " .. tostring(isAside))

		Await("builds-nearby", function() return #OwnedBy("Builder", "nahand") > 0 end, function()
			local hand = OwnedBy("Builder", "nahand")[1]
			local distance = (hand.Location - second).Length
			TestMap.Report("builds-nearby", distance > 0 and distance <= 10 and IsStanding(Squatter)
				and #OwnedBy("Builder", "napowr") == 1, distance .. " cells from its place")

			Await("builds-all", function() return BuildingAt("Builder", "napowr", third) ~= nil end, function()
				Trigger.AfterDelay(SettleDelay, function()
					local spent = funds - Funds("Builder")
					TestMap.Report("builds-all", spent == CostOf("napowr", "nahand", "napowr"), spent .. " credits spent")

					BuildingAt("Builder", "napowr", first).Kill()
					Trigger.AfterDelay(1, function()
						Await("rebuilds", function() return BuildingAt("Builder", "napowr", first) ~= nil end, function()
							TestMap.Report("rebuilds", #OwnedBy("Builder", "napowr") == 2, "in its place")
						end, "the lost plant was never put up again")
					end)
				end)
			end, "the third was never put up")
		end, "the second was never put up")
	end, "the first was never put up")
end

BuildsUnlisted = function()
	local funds = Funds("Unlister")
	Await("builds-unlisted", function()
		return BuildingAt("Unlister", "unlisted-hut", CPos.New(66, -38)) ~= nil
			and BuildingAt("Unlister", "withheld-plant", CPos.New(66, -34)) ~= nil
	end, function()
		Trigger.AfterDelay(SettleDelay, function()
			local spent = funds - Funds("Unlister")
			TestMap.Report("builds-unlisted", spent == CostOf("unlisted-hut", "withheld-plant"), spent .. " credits spent")
		end)
	end, "one of the two was never put up")

	Trigger.AfterDelay(SettleDelay, RefundsUnlisted)
end

RefundsUnlisted = function()
	local refunder = Player.GetPlayer("Refunder")
	TestMap.Report("waits-for-money", Funds("Refunder") == 0 and #OwnedBy("Refunder", "dear-hut") == 0,
		Funds("Refunder") .. " credits left")

	local cash, ore = 1900, 500
	refunder.Cash = cash
	refunder.Resources = ore
	Await("refunds-unlisted", function() return Funds("Refunder") < cash end, function()
		RefundersYard.Kill()
		Trigger.AfterDelay(SettleDelay, function()
			TestMap.Report("refunds-unlisted", refunder.Cash == cash and refunder.Resources == ore
				and #OwnedBy("Refunder", "dear-hut") == 0, refunder.Cash .. " in cash, " .. refunder.Resources .. " in ore")
		end)
	end, "it never began to pay")
end

-- Both houses begin at once. The map's rules have low power make it three times as long.
SlowsUnlisted = function()
	local times = { }
	Utils.Do({ "Brisk", "Sluggish" }, function(house)
		Await("slows-unlisted", function() return #OwnedBy(house, "slow-hut") > 0 end, function()
			times[house] = DateTime.GameTime
			if times.Brisk and times.Sluggish then
				TestMap.Report("slows-unlisted", times.Sluggish >= 2 * times.Brisk and times.Sluggish <= 4 * times.Brisk,
					times.Brisk .. " and " .. times.Sluggish .. " ticks")
			end
		end, house .. "'s was never put up")
	end)
end

Mends = function()
	Utils.Do({ MendedPlant, UnmendedPlant, UnsoldPlant }, HurtBadly)
	Await("sells-unrepaired", function() return not IsStanding(UnmendedPlant) end, function()
		TestMap.Report("sells-unrepaired", Player.GetPlayer("Mender").BuildingsLost == 0, "nobody destroyed it")
	end, "it still stands")

	Await("repairs", function() return not TestMap.IsHurt(MendedPlant) and not TestMap.IsHurt(UnsoldPlant) end, function()
		TestMap.Report("repairs", true, "both are whole")
	end, "one is still hurt")
end

Sells = function()
	Utils.Do({ LostPlant, KeptPlant, TaggedPlant, SellersYard }, HurtBadly)
	Await("sells-lost", function() return not IsStanding(LostPlant) end, function()
		TestMap.Report("sells-lost", Player.GetPlayer("Seller").BuildingsLost == 0, "it is gone, and nobody destroyed it")
		Trigger.AfterDelay(SettleDelay, function()
			local spared = Utils.Where({ KeptPlant, TaggedPlant, SoundPlant, SellersYard }, IsStanding)
			TestMap.Report("spares", #spared == 4 and Utils.All({ KeptPlant, TaggedPlant, SellersYard }, TestMap.IsHurt),
				#spared .. " of four still stand")
		end)
	end, "it still stands")
end

DrawsTeams = function()
	local soldiers, places = OwnedBy("Drawer", "e2"), {}
	for i, soldier in ipairs(soldiers) do
		places[i] = soldier.Location
	end

	-- Whom a team took has set out for its waypoint, and lives.
	local function CountTaken()
		local count = 0
		for i, soldier in ipairs(soldiers) do
			if not soldier.IsDead and soldier.Location ~= places[i] then
				count = count + 1
			end
		end

		return count
	end

	local function StopsDrawing()
		Mission.Force("drawer-stops")
		for i, soldier in ipairs(soldiers) do
			if soldier.Location ~= places[i] then
				soldier.Kill()
			end
		end

		Trigger.AfterDelay(SettleDelay, function()
			TestMap.Report("stops-drawing", CountTaken() == 0, CountTaken() .. " teams")
			Mission.Force("drawer-begins")
			Await("draws-again", function() return CountTaken() == 2 end, function()
				TestMap.Report("draws-again", true, "both of those left were taken")
			end, CountTaken() .. " teams")
		end)
	end

	Trigger.AfterDelay(SettleDelay, function()
		local early = CountTaken()
		Mission.Force("drawer-begins")
		WhenSet("draws-when-told", 31, function()
			TestMap.Report("draws-when-told", early == 0, early .. " teams before")
			Trigger.AfterDelay(SettleDelay, function()
				TestMap.Report("keeps-few-defenders", CountTaken() == 2 and not Mission.Local(32), CountTaken() .. " teams")
				Actor.Create("gapile", true, { Owner = Player.GetPlayer("Foil"), Location = Mission.Waypoint(33) })
				WhenSet("waits-for-condition", 32, function()
					TestMap.Report("waits-for-condition", true, "a team of the other kind came")
					Trigger.AfterDelay(SettleDelay, function()
						TestMap.Report("keeps-to-most", CountTaken() == 3, CountTaken() .. " teams")
						local others = Utils.Where({ 33, 34, 35, 36 }, Mission.Local)
						TestMap.Report("leaves-others-triggers", #others == 0, #others .. " of others' kinds")
						StopsDrawing()
					end)
				end)
			end)
		end)
	end)
end

-- The team that takes the soldier over is asked for while the one that never gets full still has him.
GivesUpUnfilled = function()
	local case = "gives-up-unfilled"
	Mission.Force("waiter-begins")
	Trigger.AfterDelay(DateTime.Seconds(2), function()
		Mission.Force("waiter-stops")
		Mission.Force("takes-freed")
		Trigger.AfterDelay(DateTime.Seconds(2), function()
			local wasKept = WaitingSoldier.IsIdle
			WhenSet(case, 41, function()
				TestMap.Report(case, wasKept, "the first team had him at first: " .. tostring(wasKept))
			end)
		end)
	end)
end

-- Each team takes one of the four, and the house may have two of the kind, three in all and four of the type. Once it
-- has a dog as well, keeps holds too, which is by far the likelier trigger as long as no team has had a success.
GivesTeamsAway = function()
	local giver = Player.GetPlayer("Giver")
	Mission.Force("giver-begins")
	Await("gives-teams-away", function() return #OwnedBy("Giver", "e2") == 0 end, function()
		local given = OwnedBy("Bystander", "e2")
		TestMap.Report("gives-teams-away", #given == 4, "all of its soldiers are the other house's")

		-- With its only member, the team is over.
		given[1].Kill()
		Trigger.AfterDelay(DateTime.Seconds(1), function()
			Actor.Create("adog", true, { Owner = giver, Location = CPos.New(156, -41) })
			local last = Actor.Create("e2", true, { Owner = giver, Location = CPos.New(160, -41) })
			Await("learns-from-given", function() return last.Owner ~= giver or Mission.Local(43) end, function()
				TestMap.Report("learns-from-given", not Mission.Local(43),
					"the team that keeps its soldier came first: " .. tostring(Mission.Local(43)))

				-- Four teams of the type are there again, all the other house's, so gives-away can't make a fifth, though
				-- its success has made it the likelier trigger.
				local kept = Actor.Create("e2", true, { Owner = giver, Location = CPos.New(160, -41) })
				Await("counts-given-to-limit", function() return kept.Owner ~= giver or Mission.Local(43) end, function()
					TestMap.Report("counts-given-to-limit", kept.Owner == giver, "the soldier was given away")
				end, "no team has taken the soldier")
			end, "no team has taken the last soldier")
		end)
	end, "it has kept some of its soldiers")
end

FiresSuperweapon = function()
	Mission.Force("aim")
	Mission.Force("charge")
	Await("fires-at-target", function() return TestMap.IsHurt(CheapPlant) end, function()
		TestMap.Report("fires-at-target", not TestMap.IsHurt(DearWorks), "the dearest building is whole: " ..
			tostring(not TestMap.IsHurt(DearWorks)))

		local health = CheapPlant.Health
		Mission.Force("aim-no-more")
		Mission.Force("recharge")
		Await("fires-at-dearest", function() return TestMap.IsHurt(DearWorks) end, function()
			TestMap.Report("fires-at-dearest", CheapPlant.Health == health, "the other plant was left alone: " ..
				tostring(CheapPlant.Health == health))
			Silo.Destroy()
		end, "nothing hit the dearest building")
	end, "nothing hit the target")
end

-- A rifle stands beside each of the two teams, and fires at it all the while.
CurtainsTeam = function()
	Mission.Force("curtain-slow")
	Mission.Force("unshielded")
	Await("goes-on-uncurtained", function() return #OwnedBy("Curtain", "amcv") == 1 end, function()
		local unshielded = OwnedBy("Curtain", "amcv")[1]
		Trigger.AfterDelay(SettleDelay, function()
			TestMap.Report("goes-on-uncurtained", Mission.Local(80) and TestMap.IsHurt(unshielded), "it went on: " ..
				tostring(Mission.Local(80)) .. ", it is hurt: " .. tostring(TestMap.IsHurt(unshielded)))

			Mission.Force("curtain-nearly")
			Mission.Force("shielded")
			Trigger.AfterDelay(DateTime.Seconds(3), function()
				local waited = not Mission.Local(81)
				WhenSet("waits-for-curtain", 81, function()
					local shielded = Utils.Where(OwnedBy("Curtain", "amcv"), function(a) return a ~= unshielded end)[1]
					Trigger.AfterDelay(5, function()
						local health, others = shielded.Health, unshielded.Health
						Trigger.AfterDelay(SettleDelay, function()
							TestMap.Report("waits-for-curtain", waited and shielded.Health == health and
								unshielded.Health < others, "it waited: " .. tostring(waited) .. ", it lost " ..
								health - shielded.Health .. " and the other one " .. others - unshielded.Health)
						end)
					end)
				end)
			end)
		end)
	end, "no team came")
end

LeavesPersonsPower = function()
	local case = "leaves-persons-power"
	Mission.Force("persons")
	WhenSet(case, 84, function()
		local member = OwnedBy("Tester", "amcv")[1]
		Trigger.AfterDelay(SettleDelay, function()
			TestMap.Report(case, TestMap.IsHurt(member), "the rifle beside it hurt it: " .. tostring(TestMap.IsHurt(member)))
		end)
	end)
end

-- By road it would take them several times as long as this.
ShiftsTeam = function()
	local began = DateTime.GameTime
	Mission.Force("sphere-ready")
	Mission.Force("shifted")
	WhenSet("shifts-team", 82, function()
		Trigger.AfterDelay(5, function()
			local far = 0
			for _, unit in ipairs(OwnedBy("Shifter", "amcv")) do
				far = math.max(far, (unit.Location - AnchorsWorks.Location).Length)
			end

			local took = DateTime.GameTime - began
			TestMap.Report("shifts-team", #OwnedBy("Shifter", "amcv") == 5 and far <= AttackRange and took <= SettleDelay,
				#OwnedBy("Shifter", "amcv") .. " vehicles, at most " .. far .. " cells from the factory, after " .. took ..
				" ticks")
		end)
	end)
end

SellsOut = function()
	local funds = Funds("Quitter")
	Mission.Force("quit")
	Await("sells-out", function() return not IsStanding(QuittersPlant) and not IsStanding(QuittersHand) end, function()
		Trigger.AfterDelay(1, function()
			local crews = OwnedBy("Quitter", "e2")
			TestMap.Report("sells-out", Funds("Quitter") > funds and #crews > 0, #crews .. " soldiers came out, and it got " ..
				Funds("Quitter") - funds .. " credits")

			local function IsAtPlant(unit)
				return (unit.Location - HuntedPlant.Location).Length <= AttackRange
			end

			Await("crews-hunt", function()
				return IsAtPlant(QuittersTank) and Utils.All(crews, IsAtPlant) and TestMap.IsHurt(HuntedPlant)
			end, function()
				TestMap.Report("crews-hunt", true, "all are there")
			end, #Utils.Where(crews, IsAtPlant) .. " of " .. #crews .. " soldiers came")
		end)
	end, "the buildings still stand")
end

-- Its team comes facing away from the ground that it is sent for, so that its turret has a while to turn. A plant of
-- its own stands there, which its shot would hurt.
DropsGround = function()
	Mission.Force("shoots-at-ground")
	WhenSet("drops-ground", 50, function()
		Trigger.AfterDelay(3, function()
			local tank = OwnedBy("Shooter", "mtnk")[1]
			local wasBusy = not tank.IsIdle
			-- A hunt that is called off before it has begun must not come back.
			for tick = 0, 9 do
				Trigger.AfterDelay(tick, function() Mission.Force("shooter-hunts") end)
			end

			Await("drops-ground", function() return TestMap.IsHurt(QuarryPlant) end, function()
				TestMap.Report("drops-ground", wasBusy and not TestMap.IsHurt(ShootersPlant),
					"it was about to fire at the ground: " .. tostring(wasBusy) .. ", and did: " ..
						tostring(TestMap.IsHurt(ShootersPlant)))
			end, "it never attacked the plant")
		end)
	end)
end

MakesEnemies = function()
	local friend, fellow = Player.GetPlayer("Friend"), Player.GetPlayer("Fellow")
	Trigger.AfterDelay(SettleDelay, function()
		local wereFriends = friend.IsAlliedWith(fellow) and not TestMap.IsHurt(FellowsSoldier)
		Mission.Force("fall-out")
		Await("makes-enemies", function() return FellowsSoldier.IsDead end, function()
			TestMap.Report("makes-enemies", wereFriends and not friend.IsAlliedWith(fellow) and not fellow.IsAlliedWith(friend),
				"they were friends before: " .. tostring(wereFriends))

			FriendsTank.Stop()
			FriendsEngineer.Capture(FellowsPlant)
			Await("captures-from-former", function() return FellowsPlant.Owner == friend end, function()
				TestMap.Report("captures-from-former", IsStanding(FellowsPlant), "the plant is the other's")
			end, "the plant is still its house's")
		end, "nobody shot the soldier")
	end)
end

GivesAndTakes = function()
	local owner, taker, heir = Player.GetPlayer("Owner"), Player.GetPlayer("Taker"), Player.GetPlayer("Heir")
	local place, felledAt = Mission.Waypoint(60), FelledPlant.Location
	Mission.Force("give-plant")
	Trigger.AfterDelay(2, function()
		local tank = ShutInTank.Location
		local isAside = ShutInTank.IsInWorld and (tank.X < place.X or tank.X > place.X + 2 or tank.Y < place.Y
			or tank.Y > place.Y + 1)
		TestMap.Report("creates-building", BuildingAt("Owner", "napowr", place) ~= nil and isAside,
			"the tank was moved aside: " .. tostring(isAside))

		HurtBadly(WornPlant)
		FelledPlant.Kill()
		TakenPlant.Owner = taker
		Trigger.AfterDelay(2, function()
			HurtBadly(TakenPlant)
			Mission.Force("restore")
			Trigger.AfterDelay(2, function()
				local isBack = BuildingAt("Owner", "gapowr", felledAt) ~= nil
				TestMap.Report("restores-buildings", not TestMap.IsHurt(WornPlant) and isBack and TakenPlant.Owner == taker
					and TestMap.IsHurt(TakenPlant), "the lost one is back: " .. tostring(isBack))

				local types = { "gapowr", "napowr", "e2" }
				local had = #owner.GetActorsByTypes(types)
				Mission.Force("hand-over")
				Trigger.AfterDelay(2, function()
					TestMap.Report("changes-hands", #owner.GetActorsByTypes(types) == 0 and #heir.GetActorsByTypes(types) == had
						and TakenPlant.Owner == taker, #heir.GetActorsByTypes(types) .. " of " .. had .. " became the heir's")
				end)
			end)
		end)
	end)
end

FreesCaptives = function()
	local case, warden = "frees-captives", Player.GetPlayer("Warden")
	Jailer.Attack(Captive, true, true)
	Await(case, function() return Captive.Owner == warden end, function()
		Mission.Force("warden-gives-all")
		Trigger.AfterDelay(2, function()
			TestMap.Report(case, Jailer.Owner == Player.GetPlayer("Heir") and Captive.Owner == Player.GetPlayer("Prey"),
				"the controller is " .. Jailer.Owner.InternalName .. "'s, and the tank " .. Captive.Owner.InternalName .. "'s")
		end)
	end, "the controller didn't take the tank")
end

Destroys = function()
	-- Springs a trigger and looks who is left a moment later.
	local function CheckLeft(case, trigger, left, onDone)
		Mission.Force(trigger)
		Trigger.AfterDelay(2, function()
			local living = Utils.Where({ DoomedShip, DoomedTank, DoomedSoldier, DoomedPlant }, IsAlive)
			TestMap.Report(case, #living == #left and Utils.All(left, IsAlive),
				#living .. " of four are left")
			onDone()
		end)
	end

	CheckLeft("destroys-ships", "destroy-ships", { DoomedTank, DoomedSoldier, DoomedPlant }, function()
		CheckLeft("destroys-land-units", "destroy-land-units", { DoomedPlant }, function()
			CheckLeft("destroys-buildings", "destroy-buildings", { }, function()
				local doomed = Player.GetPlayer("Doomed")
				local types = { "gapowr", "mtnk", "e2", "dest" }
				local places = { CPos.New(66, 14), CPos.New(70, 14), CPos.New(72, 14), CPos.New(80, 16) }
				for i, type in ipairs(types) do
					Actor.Create(type, true, { Owner = doomed, Location = places[i] })
				end

				Trigger.AfterDelay(2, function()
					local had = #doomed.GetActorsByTypes(types)
					Mission.Force("destroy-all")
					Trigger.AfterDelay(2, function()
						TestMap.Report("destroys-everything", had == 4 and #doomed.GetActorsByTypes(types) == 0,
							#doomed.GetActorsByTypes(types) .. " of " .. had .. " are left")
					end)
				end)
			end)
		end)
	end)
end

LosesMember = function()
	Mission.Force("loses-one")
	WhenSet("loses-member", 70, function()
		local stays, leaves = OwnedBy("Loser", "e2")[1], OwnedBy("Loser", "e2")[2]
		leaves.Owner = Player.GetPlayer("Finder")
		WhenSet("loses-member", 71, function()
			local distance = (stays.Location - Mission.Waypoint(71)).Length
			TestMap.Report("loses-member", distance <= NearEnough and #OwnedBy("Loser", "e2") == 1
				and (leaves.Location - Mission.Waypoint(71)).Length > NearEnough, "the other came within " .. distance .. " cells")
		end)
	end)
end

WorldLoaded = function()
	TestMap.Start("mission-houses", {
		"waits-for-production", "builds-for-team", "keeps-harvesting", "replaces-miner", "leaves-miner-lost",
		"builds-in-order", "builds-nearby", "builds-all", "rebuilds", "builds-off-edge", "gives-up-off-map",
		"builds-unlisted", "waits-for-money", "refunds-unlisted", "slows-unlisted", "builds-walls", "rebuilds-wall",
		"repairs", "sells-unrepaired", "sells-lost", "spares", "draws-when-told", "keeps-few-defenders",
		"waits-for-condition", "keeps-to-most", "leaves-others-triggers", "stops-drawing", "draws-again",
		"gives-up-unfilled", "gives-teams-away", "learns-from-given", "counts-given-to-limit", "fires-at-target",
		"fires-at-dearest", "goes-on-uncurtained", "waits-for-curtain", "shifts-team", "sells-out", "crews-hunt",
		"drops-ground", "makes-enemies", "captures-from-former", "creates-building", "restores-buildings",
		"changes-hands", "frees-captives", "destroys-ships", "destroys-land-units", "destroys-buildings",
		"destroys-everything", "loses-member", "leaves-persons-power"
	})

	TestMap.Look(CPos.New(100, -28))

	-- The mission begins in the tick after the one that loads the script.
	Trigger.AfterDelay(1, function()
		Utils.Do({
			BuildsForTeam, ReplacesMiner, BuildsBase, BuildsOffEdge, BuildsUnlisted, SlowsUnlisted, BuildsWalls, Mends,
			Sells, DrawsTeams, GivesUpUnfilled, GivesTeamsAway, FiresSuperweapon, CurtainsTeam, ShiftsTeam, SellsOut,
			DropsGround, MakesEnemies, GivesAndTakes, FreesCaptives, Destroys, LosesMember, LeavesPersonsPower
		}, function(scene) scene() end)
	end)
end
