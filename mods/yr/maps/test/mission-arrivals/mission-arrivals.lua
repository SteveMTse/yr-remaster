--[[
   Regression test for how a mission's teams come, dig in and go (docs/design/mission-player.md).

   It plays itself. Run
     tools/testmaps/run_test_map.py mission-arrivals
   which starts the game on this map and prints the "TEST mission-arrivals" lines of the lua log.
   triggers.yaml holds the teams, as the importer writes a mission's: each has a trigger and a script of its name, and
   this script springs the trigger. A team's script says how far it came by setting the mission's variables. The cases
   all run at once, each at a place of its own:
     digs-in                   of three tanks two drive into the two tank bunkers, one into each, and the third stays;
     drives-out                told to turn, those inside stay; told to go somewhere, all three do;
     finds-bunker-taken        one whose bunker another tank takes before it gets there goes on with its script;
     jumps                     a dozen soldiers come in two planes, over the waypoint that their type names from beyond
                               the map's edge, all land around their place, and the script begins only then;
     planes-leave              both planes are gone after that, and everybody lives;
     jumps-from-edge           a house's plane comes from its side of the map without such a waypoint, and engineers,
                               snipers and viruses jump too;
     jumps-into-nothing        over a lake nobody jumps: the plane comes back a few times and takes its soldier home;
     loses-plane               when a plane is shot down after two have jumped, the script begins with those two;
     returns-empty             a carrier that has put its soldiers down drives off the map and is no loss, no other team
                               takes it, and its soldiers go on;
     stays-shut-in             one that no way leads out stays where it is;
     recruits-controlled       whom a member takes over by mind control goes along with the team,
     sets-free                 and is its old owner's again once the controller dies;
     grinds-controlled         or goes into the grinder, once it has packed up if it was deployed,
     burns-controlled          or into the bio reactor, just so if it was still deploying,
     lets-controlled-loose     or attacks its old owner's plant,
     keeps-controlled          or stays, where there is no grinder to go to.
]]

-- The actors that the map places: see each case.
-- luacheck: read globals FirstBunker SecondBunker ContestedBunker QuickTank CalledSoldier GristSoldier FuelSoldier
-- luacheck: read globals QuarrySoldier KeptSoldier Mill Furnace QuarryPlant

-- The longest of the scenes takes half of this.
SceneTimeout = DateTime.Minutes(3)

-- Long enough for a unit that would go on to have set out.
SettleDelay = DateTime.Seconds(3)

-- A member counts as having come within two cells, as the map's rules say, and stops soon after that.
NearEnough = 3

-- Who jumps does so within four cells of the place, and one who finds others there steps aside.
DropRange = 6

CellsFrom = function(actor, waypoint)
	return (actor.Location - Mission.Waypoint(waypoint)).Length
end

AreWithin = function(actors, range, waypoint)
	return Utils.All(actors, function(a) return a.IsInWorld and CellsFrom(a, waypoint) <= range end)
end

IsOnGround = function(actor)
	return actor.IsInWorld and actor.CenterPosition.Z <= Map.CenterOfCell(actor.Location).Z
end

OwnedBy = function(house, type)
	return Player.GetPlayer(house).GetActorsByType(type)
end

-- Springs the trigger that brings a team in, and calls onArrived once its members, or the planes with them, are there:
-- an actor joins the world at the end of the tick that creates it.
Bring = function(team, onArrived)
	Mission.Force(team)
	Trigger.AfterDelay(1, onArrived)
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

DigsIn = function()
	Bring("dig-in", function()
		local tanks = OwnedBy("Red", "mtnk")
		local function CountInside()
			return #Utils.Where(tanks, function(t) return t.Bunker ~= nil end)
		end

		WhenSet("digs-in", 10, function()
			local first, second = FirstBunker.Occupant, SecondBunker.Occupant
			TestMap.Report("digs-in", #tanks == 3 and first ~= nil and second ~= nil and first ~= second, CountInside() ..
				" of " .. #tanks .. " tanks are inside")

			-- The step after the next lasts for six seconds.
			Trigger.AfterDelay(SettleDelay, function()
				local stayed = CountInside() == 2
				local still = Utils.All(tanks, function(t) return t.Bunker == nil or (t.IsIdle and t.Facing == Angle.South) end)
				WhenSet("drives-out", 11, function()
					TestMap.Report("drives-out", stayed and still and CountInside() == 0 and AreWithin(tanks, NearEnough, 11),
						"both stayed inside at first: " .. tostring(stayed) .. ", and didn't turn: " .. tostring(still) ..
						", and later " .. CountInside() .. " are inside")
				end)
			end)
		end)
	end)
end

FindsBunkerTaken = function()
	Bring("too-late", function()
		local late = Utils.Where(OwnedBy("Green", "mtnk"), function(t) return t ~= QuickTank end)[1]
		local setOut = not late.IsIdle
		QuickTank.EnterBunker(ContestedBunker)
		WhenSet("finds-bunker-taken", 12, function()
			TestMap.Report("finds-bunker-taken", setOut and ContestedBunker.Occupant == QuickTank and late.Bunker == nil,
				"it set out: " .. tostring(setOut) .. ", the other tank is inside: " ..
				tostring(ContestedBunker.Occupant == QuickTank))
		end)
	end)
end

-- The waypoint that they fly over lies left of the place, as the player sees the map.
Jumps = function()
	Bring("jump", function()
		local planes = OwnedBy("Red", "pdplane")
		local place = Map.CenterOfCell(Mission.Waypoint(20))
		local comeRight = Utils.All(planes, function(p)
			return p.CenterPosition.X < Map.TopLeft.X and p.CenterPosition.Y == place.Y and p.Facing == Angle.East
		end)

		WhenSet("jumps", 20, function()
			local soldiers = OwnedBy("Red", "e1")
			local down = Utils.All(soldiers, IsOnGround)
			TestMap.Report("jumps", #planes == 2 and comeRight and #soldiers == 12 and down
				and AreWithin(soldiers, DropRange, 20), #planes .. " planes came the right way: " .. tostring(comeRight) ..
				"; " .. #soldiers .. " soldiers, all of them down as the script began: " .. tostring(down))

			Await("planes-leave", function() return #OwnedBy("Red", "pdplane") == 0 end, function()
				TestMap.Report("planes-leave", #OwnedBy("Red", "e1") == 12, #OwnedBy("Red", "e1") .. " soldiers live")
			end, "the planes are still there")
		end)
	end)
end

JumpsFromEdge = function()
	Bring("jump-from-edge", function()
		local planes = OwnedBy("Blue", "pdplane")
		local place = Map.CenterOfCell(Mission.Waypoint(30))
		local fromEast = #planes == 1 and planes[1].Facing == Angle.West and planes[1].CenterPosition.X > Map.BottomRight.X
			and planes[1].CenterPosition.Y == place.Y
		WhenSet("jumps-from-edge", 30, function()
			local down = 0
			for _, type in ipairs({ "engineer", "snipe", "virus" }) do
				down = down + #Utils.Where(OwnedBy("Blue", type), IsOnGround)
			end

			TestMap.Report("jumps-from-edge", fromEast and down == 3, "the plane came from the east: " .. tostring(fromEast) ..
				"; " .. down .. " of three landed")
		end)
	end)
end

JumpsIntoNothing = function()
	Bring("jump-into-lake", function()
		local plane = OwnedBy("Drowned", "pdplane")[1]
		local place = Mission.Waypoint(40)
		local passes, wasNear, sawSoldier = 0, false, false
		Await("jumps-into-nothing", function()
			if not plane.IsInWorld then
				return true
			end

			local isNear = (plane.Location - place).Length <= 2
			if isNear and not wasNear then
				passes = passes + 1
			end

			wasNear = isNear
			sawSoldier = sawSoldier or #Utils.Where(OwnedBy("Drowned", "e1"), function(a) return a.IsInWorld end) > 0
			return false
		end, function()
			Trigger.AfterDelay(SettleDelay, function()
				TestMap.Report("jumps-into-nothing", passes > 2 and not sawSoldier and #OwnedBy("Drowned", "e1") == 0
					and not Mission.Local(40), "the plane passed " .. passes .. " times, and somebody jumped: " ..
					tostring(sawSoldier))
			end)
		end, "the plane is still there")
	end)
end

LosesPlane = function()
	local function Jumped()
		return Utils.Where(OwnedBy("Downed", "e1"), function(a) return a.IsInWorld end)
	end

	Bring("shot-down", function()
		local plane = OwnedBy("Downed", "pdplane")[1]
		Await("loses-plane", function() return #Jumped() == 2 end, function()
			local begunInTheAir = Mission.Local(50)
			plane.Kill()
			WhenSet("loses-plane", 50, function()
				local down = Utils.All(Jumped(), IsOnGround)
				TestMap.Report("loses-plane", not begunInTheAir and #Jumped() == 2 and #OwnedBy("Downed", "e1") == 2 and down,
					#OwnedBy("Downed", "e1") .. " soldiers live, on the ground as the script began: " .. tostring(down))
			end)
		end, "no two soldiers jumped")
	end)
end

-- Another team of its house's asks for a carrier while it is on its way.
ReturnsEmpty = function()
	Bring("there-and-back", function()
		local carrier = OwnedBy("Ferry", "htk")[1]
		local wasKilled = false
		Trigger.OnKilled(carrier, function() wasKilled = true end)
		WhenSet("returns-empty", 60, function()
			Mission.Force("wants-carrier")
			WhenSet("returns-empty", 61, function()
				local soldiers = OwnedBy("Ferry", "e2")
				local goOn = #soldiers == 2 and AreWithin(soldiers, NearEnough, 61)
				Await("returns-empty", function() return not carrier.IsInWorld end, function()
					TestMap.Report("returns-empty", goOn and not wasKilled and not Mission.Local(62), "the soldiers went on: " ..
						tostring(goOn) .. "; the carrier was killed: " .. tostring(wasKilled) .. ", taken: " ..
						tostring(Mission.Local(62)))
				end, "the carrier never left")
			end)
		end)
	end)
end

StaysShutIn = function()
	Bring("shut-in", function()
		local carrier = OwnedBy("Islander", "htk")[1]
		WhenSet("stays-shut-in", 63, function()
			Trigger.AfterDelay(SettleDelay, function()
				local stays = carrier.IsInWorld and carrier.IsIdle and carrier.PassengerCount == 0
				TestMap.Report("stays-shut-in", stays and CellsFrom(carrier, 63) <= NearEnough,
					"it stands there empty: " .. tostring(stays))
			end)
		end)
	end)
end

RecruitsControlled = function()
	local caller = Player.GetPlayer("Caller")
	Bring("recruits", function()
		local controller = OwnedBy("Caller", "yuri")[1]
		WhenSet("recruits-controlled", 71, function()
			TestMap.Report("recruits-controlled", CalledSoldier.Owner == caller and CellsFrom(CalledSoldier, 71) <= NearEnough,
				"the soldier is the team's: " .. tostring(CalledSoldier.Owner == caller) .. ", " .. CellsFrom(CalledSoldier, 71) ..
				" cells from where the team went")

			controller.Kill()
			Await("sets-free", function() return CalledSoldier.Owner == Player.GetPlayer("Called") end, function()
				TestMap.Report("sets-free", not CalledSoldier.IsDead, "it is its old owner's again")
			end, "it is still the team's")
		end)
	end)
end

-- A deployed soldier refuses to move: by that a script can tell.
IsDeployed = function(soldier)
	return not soldier.AcceptsOrder("Move")
end

GrindsControlled = function()
	local case = "grinds-controlled"
	local miller = Player.GetPlayer("Miller")
	local cash = miller.Cash
	GristSoldier.OrderDeploy()
	Await(case, function() return IsDeployed(GristSoldier) end, function()
		Bring("grinds", function()
			local wasDeployed = false
			Await(case, function() return GristSoldier.Owner == miller end, function()
				wasDeployed = IsDeployed(GristSoldier)
			end, "nobody took the soldier over")
			Await(case, function() return not GristSoldier.IsInWorld end, function()
				Trigger.AfterDelay(SettleDelay, function()
					TestMap.Report(case, wasDeployed and miller.Cash > cash and not Mill.IsDead, "it was deployed: " ..
						tostring(wasDeployed) .. ", the house was paid: " .. tostring(miller.Cash > cash))
				end)
			end, "the soldier never went in")
		end)
	end, "the soldier never deployed")
end

-- So many ticks before the controller comes the soldier begins to deploy, and is taken over before it has done so.
DeployLead = 3
BurnsControlled = function()
	local case = "burns-controlled"
	local ordered, taken, stood = DateTime.GameTime, 0, false
	FuelSoldier.OrderDeploy()
	Trigger.AfterDelay(DeployLead, function()
		Mission.Force("burns")
		Await(case, function() return FuelSoldier.Owner == Player.GetPlayer("Stoker") end, function()
			taken = DateTime.GameTime - ordered
			local before = IsDeployed(FuelSoldier)
			TestMap.Poll(1, SettleDelay, function() return IsDeployed(FuelSoldier) end, function() stood = not before end,
				function() end)
		end, "nobody took the soldier over")
		Await(case, function() return Furnace.PassengerCount == 1 end, function()
			TestMap.Report(case, stood and not FuelSoldier.IsDead, "taken over " .. taken ..
				" ticks after the order, before it had deployed: " .. tostring(stood))
		end, "the soldier never went in")
	end)
end

LetsControlledLoose = function()
	Bring("lets-loose", function()
		Await("lets-controlled-loose", function() return QuarryPlant.Health < QuarryPlant.MaxHealth end, function()
			TestMap.Report("lets-controlled-loose", QuarrySoldier.Owner == Player.GetPlayer("Master"), "the plant was hit")
		end, "nobody hit the plant")
	end)
end

KeepsControlled = function()
	local place = KeptSoldier.Location
	Bring("has-no-grinder", function()
		WhenSet("keeps-controlled", 78, function()
			Trigger.AfterDelay(SettleDelay, function()
				local stays = KeptSoldier.IsInWorld and KeptSoldier.Owner == Player.GetPlayer("Keeper")
				TestMap.Report("keeps-controlled", stays and (KeptSoldier.Location - place).Length <= 1,
					"it is the controller's and still there: " .. tostring(stays))
			end)
		end)
	end)
end

WorldLoaded = function()
	TestMap.Start("mission-arrivals", {
		"digs-in", "drives-out", "finds-bunker-taken", "jumps", "planes-leave", "jumps-from-edge", "jumps-into-nothing",
		"loses-plane", "returns-empty", "stays-shut-in", "recruits-controlled", "sets-free", "grinds-controlled",
		"burns-controlled", "lets-controlled-loose", "keeps-controlled"
	})

	TestMap.Look(CPos.New(100, -36))

	-- The mission begins in the tick after the one that loads the script.
	Trigger.AfterDelay(1, function()
		Utils.Do({
			DigsIn, FindsBunkerTaken, Jumps, JumpsFromEdge, JumpsIntoNothing, LosesPlane, ReturnsEmpty, StaysShutIn,
			RecruitsControlled, GrindsControlled, BurnsControlled, LetsControlledLoose, KeepsControlled
		}, function(scene) scene() end)
	end)
end
