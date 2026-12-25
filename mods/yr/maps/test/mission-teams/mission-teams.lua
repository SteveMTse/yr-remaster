--[[
   Regression test for a mission's teams and their scripts (docs/design/mission-player.md): how a team comes to be, what
   each step of a script has it do, and when the team goes on to the next.

   It plays itself. Run
     tools/testmaps/run_test_map.py mission-teams
   which starts the game on this map and prints the "TEST mission-teams" lines of the lua log.
   triggers.yaml holds the teams, as the importer writes a mission's: each scene has a trigger, a team type and a script
   of one name, and this script springs the trigger. A team's script says how far it came by setting the mission's
   variable that has the number of the waypoint it has just come to. The cases all run at once, each at a place of its
   own:
     arrives-whole             a team comes whole around its waypoint, as experienced as its type says, each member in a
                               place of its own;
     comes-by-chronosphere     so does one that comes by chronosphere;
     moves-near                a team that has come goes to a waypoint, each of the two at its own pace, and on as soon
                               as both are near, and then as near as it can to one in a pond;
     deploys-and-packs-up      a soldier told to deploy twice stays deployed, is not turned meanwhile, and packs up to
                               move on at once;
     fires-deployed            a deployed one fires from where it stands at what it reaches, and packs up for the rest;
     skips-unreachable         a tank leaves alone a building that water keeps out of its range;
     one-salvo                 told to attack bare ground, each of two tanks fires one salvo at it;
     gives-up-fenced-in        one that walls shut in gives up a building, and then a kind of target, after a while, and
                               doesn't fire at it later as it passes;
     passes-over               a team that goes for buildings takes the nearest first, leaves the one it can't reach and
                               the one that became its own, and is done after the last;
     spares-disguised-hidden   one that goes for infantry leaves a spy in disguise alone and a soldier that is harmless,
                               and one that goes for vehicles a tank that cloaks, at once;
     attacks-deployed          a deployed soldier that goes for infantry fires from where it stands at what it reaches,
                               and packs up for the next;
     captures-buildings        engineers capture the building they are sent to and then an enemy's next, and leave
                               nobody's alone;
     unloads-keeping-all       a transport puts its passengers down, and the team keeps all its members,
     unloads-keeping-transport   only the transport,
     unloads-keeping-passengers  only the passengers,
     unloads-keeping-none      or none of them, with which it is over;
     unloads-once-free         a transport goes all the way before it unloads, waits as long as others hem it in, and
                               begins again when it was stopped;
     lands                     a hovercraft on a lake puts its tanks down ashore;
     rides                     a transport takes those aboard that fit in, who ride with it while the last one, who
                               never set out for it, walks;
     loses-transport           a team whose transport is destroyed on the way is over;
     recruits-nearest          a house makes a team of its units that are nearest to the team's waypoint, and of none
                               that may not be taken or belong to a group;
     recruits-by-group         a team takes who is of its group, and one that takes any group the nearest;
     recruits-by-priority      one of higher priority takes a unit from a team that lets its members go, and no other;
     replaces-losses           one that replaces its losses on the way takes another unit for a dead one, which sets out
                               after it;
     tag-goes-with-team        a member carries its team's tag while it is in the team, and no longer;
     click-takes-out           a click by which a person sends a member off takes it out of its team, which goes on and
                               further without it;
     guards-area               a sentry that guards its area follows an enemy a little, and goes home, also from where
                               an enemy vanishes;
     hunts-until-recalled      a deployed soldier that is to hunt packs up and kills one enemy after the other until
                               another team takes it, and no more after that;
     enters-reactor            those of three soldiers for whom it has room go into their house's bio reactor;
     mans-bunker               a soldier goes into its house's battle bunker, past a vehicle that carries soldiers too
                               and a house of theirs in the street, and a vehicle doesn't;
     garrisons-houses          three soldiers go into neutral houses that take them, past a bunker of their own, the
                               third into the next one when the first is full, and their side has both without
                               their counting among its buildings; an engineer stays outside;
     enters-grinder            a soldier and a vehicle go into its grinder, which pays the house;
     goes-round                a script that jumps back to its first line has the team go round;
     changes-house             a team becomes another house's, whoever rides with it too, and goes on as that one's:
                               its members stand and carry its tag as before, and a loss is made good from the new
                               house's units;
     settles-and-vanishes      a construction vehicle deploys into its yard, which is then the member that vanishes;
     breaks-up                 a team that is broken up as it comes stands where it came;
     goes-on-off-map           a waypoint off the map keeps nobody;
     chooses-building          a team destroys, of one type's buildings, the nearest, the farthest, the one with the
                               most and the one with the fewest enemies about it;
     faces-scatters-panics     two members turn, stand a while, leave their cells, and the soldier runs once more;
     visits-bases              a soldier gathers short of the enemy's base, and goes to its own and to a building there;
     regroups-elsewhere        once a trigger has moved the middle of its house's base, a soldier goes there;
     visits-enemy              a vehicle goes to the enemy's building of a type, past its own house's;
     fights-back               a soldier on its way passes a sleeping enemy, fights one that hits it, and goes on;
     ignores-attacks           one whose team ignores attacks goes on under fire;
     attacks-on-its-way        one whose team is aggressive attacks a sleeping enemy on its way;
     patrols                   one that is to patrol does so too, though its type isn't aggressive;
     flies-on-spent            a plane that nothing will arm again leaves its target standing, looks for no other,
                               and goes on with its script;
     asks-each-of-a-type       of two tanks one is cut off on an island, and the other gets the enemy's vehicle;
     takes-persons-own         a team of the player's house takes the nearest of its house's as any other's does: whom
                               the player has sent somewhere, trained or taken over, and whom an enemy had taken over
                               for a while, but not one who has stood farther off from the start. Whom they train
                               isn't meant for the team of another group that lacks one;
     takes-persons-yard        and a construction vehicle that they have deployed and packed up again;
     breaches                  a team that goes for buildings that soldiers can hold destroys the enemy's bunker, and
                               leaves a vehicle alone that is nearer and can carry some;
     escorts-spent             a plane that nothing will arm again flies along with a tank that goes for a soldier;
     has-rank                  a soldier has the rank from the start that the map gives it;
     refuses-unknown-stance    a stance button pressed by a name no stance has is the script's error, and a name
                               is read in any case;
     takes-again-from-hunt     once a trigger has sent the whole house hunting, one of them can still be taken;
     keeps-stance              who was told to hold fire does so again after the next order, and once his team is over.

   The map's rules and weapons fix the numbers that the cases count on: how far each weapon reaches and what it does to
   the armour it meets here, and how strong, fast and heavy the units are.
]]

-- The actors that the map places: see each case.
-- luacheck: read globals NearTarget FarTarget CutOffTarget Witness WalledOffTarget FirstSleeper FirstSniper
-- luacheck: read globals SecondSniper SecondSleeper IslandQuarry CapturedQuarry LastQuarry DisguisedSpy PlainSoldier
-- luacheck: read globals CloakedTank PlainTank FarRecruit SecondRecruit FirstRecruit NeverRecruited StickyRecruit
-- luacheck: read globals FifthGroup NinthGroup ContestedRecruit FirstOfSeven SecondOfSeven SpareOfSeven PostedSentry
-- luacheck: read globals PassingRunner Reactor BattleBunker EmptyBunker VisitedPlant
-- luacheck: read globals NearHouse FarHouse BurntHouse RedHouse
-- luacheck: read globals Grinder NearestBarracks ThreateningBarracks SparedBarracks
-- luacheck: read globals QuietBarracks FarthestBarracks NearFox FarFox LastFox ScoutBarracks FortPlant Wall8
-- luacheck: read globals HarmlessSoldier FirstPrize NobodysPlant SecondPrize NearSleeper FarSleeper OrderedSoldier
-- luacheck: read globals SpareSoldier OwnBarracks OwnYuri TakenSoldier Fortress StandingYard MainlandPrey ThirdSleeper
-- luacheck: read globals FreedSoldier EnemyYuri OwnMover SpareMover NearFortress FarBunker EscortsPrey
-- luacheck: read globals RedsOwn HavensOwn

Neutral = Player.GetPlayer("Neutral")
Red = Player.GetPlayer("Red")
Blue = Player.GetPlayer("Blue")
Green = Player.GetPlayer("Green")
Haven = Player.GetPlayer("Haven")
Hunter = Player.GetPlayer("Hunter")
Stalker = Player.GetPlayer("Stalker")
Runner = Player.GetPlayer("Runner")
Raider = Player.GetPlayer("Raider")

-- A team stands around its waypoint as it comes: a vehicle's cell and the next ones.
ArrivalRange = WDist.FromCells(2)

-- A member counts as having come within two cells, as the map's rules say, and stops soon after that.
NearEnough = 3

-- The longest of the scenes takes half of this.
SceneTimeout = DateTime.Minutes(2)

-- Long enough for a shell in flight to land, and for a unit that would go on to have set out.
SettleDelay = DateTime.Seconds(3)

-- Who has got nowhere for this long gives up: a look comes once a second, and twenty in a row that find it where it
-- was are enough.
Patience = DateTime.Seconds(20)

-- How many cells an actor is from a waypoint, or from a cell.
CellsFrom = function(actor, cell)
	return (actor.Location - cell).Length
end

IsNear = function(actor, waypoint)
	return not actor.IsDead and actor.IsInWorld and CellsFrom(actor, Mission.Waypoint(waypoint)) <= NearEnough
end

AreNear = function(actors, waypoint)
	return Utils.All(actors, function(a) return IsNear(a, waypoint) end)
end

OfType = function(actors, type)
	return Utils.Where(actors, function(a) return a.Type == type end)
end

-- The units that stand around a waypoint.
UnitsAt = function(waypoint)
	local center = Map.CenterOfCell(Mission.Waypoint(waypoint))
	return Map.ActorsInCircle(center, ArrivalRange, function(a) return a.HasProperty("Move") end)
end

-- Springs the trigger that brings a team in and calls onArrived with who then stands around its waypoint, in the next
-- tick: an actor joins the world at the end of the tick that creates it. The team has begun its script by then.
Bring = function(team, waypoint, onArrived)
	Mission.Force(team)
	Trigger.AfterDelay(1, function() onArrived(UnitsAt(waypoint)) end)
end

-- Calls onSet once a team's script has set the variable, looking every tick; fails the case if it doesn't in time.
WhenSet = function(case, variable, onSet)
	TestMap.Poll(1, SceneTimeout, function() return Mission.Local(variable) end, onSet, function()
		TestMap.Report(case, false, "the script never came to variable " .. variable)
	end)
end

-- The share of its health that an actor still has, in percent: none if it is dead.
HealthOf = function(actor)
	if actor.IsDead then
		return 0
	end

	return math.floor(100 * actor.Health / actor.MaxHealth)
end

-- Whether no two of the actors stand in one place: soldiers share a cell.
AreApart = function(actors)
	for i = 1, #actors do
		for j = i + 1, #actors do
			if actors[i].CenterPosition == actors[j].CenterPosition then
				return false
			end
		end
	end

	return true
end

-- How many of the actors have something to do.
CountBusy = function(actors)
	return #Utils.Where(actors, function(a) return not a.IsIdle end)
end

-- Where each of the actors stands, to tell later who was taken.
Places = function(actors)
	local places = { }
	for i, actor in ipairs(actors) do
		places[i] = actor.Location
	end

	return places
end

-- Who walks past may push an idle soldier a cell aside.
StayedAt = function(actors, places)
	for i, actor in ipairs(actors) do
		if CellsFrom(actor, places[i]) > 1 then
			return false
		end
	end

	return true
end

-- The cases follow, in the order of the list above.

ArrivesWhole = function()
	Bring("arrive", 10, function(team)
		Bring("veterans", 11, function(veterans)
			Bring("elite", 12, function(elite)
				local whole = #team == 4 and #OfType(team, "e1") == 3 and #OfType(team, "htnk") == 1 and AreApart(team)
				local levels = Utils.All(team, function(a) return a.Level == 0 end)
					and #veterans == 2 and veterans[1].Level == 1 and veterans[2].Level == 1
					and #elite == 1 and elite[1].Level == 2
				TestMap.Report("arrives-whole", whole and levels, #team .. " came of four, each in a place of its own: " ..
					tostring(AreApart(team)) .. ", " .. #veterans .. " veterans of two and " .. #elite ..
					" elite of one; levels right: " .. tostring(levels))
			end)
		end)
	end)
end

ComesByChronosphere = function()
	Bring("flash-in", 280, function(team)
		local own = Utils.Where(team, function(actor) return actor.Owner == Red end)
		TestMap.Report("comes-by-chronosphere", #team == 2 and #own == 2,
			#team .. " came of two, and " .. #own .. " are their type's house's, not the trigger's")
	end)
end

-- Its trigger waits for the variable, as a mission's do, and springs in the next tick. The team goes on while the
-- slower one is still under way, and no way leads to the second waypoint.
MovesNear = function()
	Mission.SetLocal(20, true)
	Trigger.AfterDelay(2, function()
		local team = UnitsAt(20)
		WhenSet("moves-near", 21, function()
			local came = #team == 2 and AreNear(team, 21)
			local waited = CountBusy(team) == 0
			WhenSet("moves-near", 22, function()
				TestMap.Report("moves-near", came and not waited and AreNear(team, 22), "both near the first waypoint: " ..
					tostring(came) .. ", until both stood: " .. tostring(waited) .. ", both near the pond's middle: " ..
					tostring(AreNear(team, 22)))
			end)
		end)
	end)
end

-- A deployed soldier refuses to move: by that a script can tell.
IsDeployed = function(soldier)
	return not soldier.AcceptsOrder("Move")
end

-- The step that would turn the soldier is over at once, and the one after it lasts six seconds.
DeploysAndPacksUp = function()
	local case = "deploys-and-packs-up"
	Bring("deploy", 30, function(team)
		local soldier = team[1]
		local post = soldier.Location

		-- Nothing is to keep it between packing up and setting out.
		local function GoesOn(stood)
			local wasted = 0
			TestMap.Poll(1, SceneTimeout, function()
				wasted = wasted + (soldier.IsIdle and 1 or 0)
				return Mission.Local(32)
			end, function()
				local hasGone = not IsDeployed(soldier) and IsNear(soldier, 31)
				TestMap.Report(case, stood and hasGone and wasted <= 3, "deployed on its cell for six seconds: " ..
					tostring(stood) .. ", packed up and gone on: " .. tostring(hasGone) .. ", after " .. wasted .. " idle ticks")
			end, function()
				TestMap.Report(case, false, "it never went on")
			end)
		end

		WhenSet(case, 30, function()
			local began = DateTime.GameTime
			WhenSet(case, 31, function()
				GoesOn(IsDeployed(soldier) and soldier.Location == post and DateTime.GameTime - began < DateTime.Seconds(7))
			end)
		end)
	end)
end

FiresDeployed = function()
	Bring("ambush", 35, function(team)
		local soldier = team[1]
		local post = soldier.Location
		WhenSet("fires-deployed", 36, function()
			local stood = NearTarget.IsDead and soldier.Location == post and IsDeployed(soldier)
			WhenSet("fires-deployed", 37, function()
				TestMap.Report("fires-deployed", stood and FarTarget.IsDead and soldier.Location ~= post,
					"the near target fell from its post: " .. tostring(stood) ..
					", the far one too: " .. tostring(FarTarget.IsDead))
			end)
		end)
	end)
end

SkipsUnreachable = function()
	Bring("cutoff", 40, function(team)
		local began = DateTime.GameTime
		local post = team[1].Location
		WhenSet("skips-unreachable", 41, function()
			local took = DateTime.GameTime - began
			TestMap.Report("skips-unreachable", took < SettleDelay and team[1].Location == post and
				HealthOf(CutOffTarget) == 100, "went on after " .. took .. " ticks, the target's health is " ..
				HealthOf(CutOffTarget) .. "%")
		end)
	end)
end

-- The witness stands on the ground that the tanks are to fire at. A salvo of a tank's is two shells, and no other
-- follows it, whether the script of the tanks' team goes on or a trigger breaks the team up meanwhile.
OneSalvo = function()
	local hits = 0
	Trigger.OnDamaged(Witness, function(_, attacker)
		if attacker.Type == "mtnk" then
			hits = hits + 1
		end
	end)

	Bring("salvo", 50, function()
		WhenSet("one-salvo", 51, function()
			Trigger.AfterDelay(SettleDelay, function()
				local first = hits
				Bring("salvo", 50, function()
					Mission.Force("break-up-salvo")
					Trigger.AfterDelay(2 * SettleDelay, function()
						TestMap.Report("one-salvo", first == 4 and hits == 8, first .. " shells of the first team's hit the ground " ..
							"there, and " .. (hits - first) .. " of the second's, where four each were expected")
					end)
				end)
			end)
		end)
	end)
end

-- The tank stands idle once it has given up. A wall falls then, and it drives up to the building. It holds its fire but
-- for what it is told to fire at, which it would still do there if it had only been stopped from driving to it.
GivesUpFencedIn = function()
	local case = "gives-up-fenced-in"
	local besideTarget = CPos.New(124, -22)

	local function DrivesPast(tank, gaveUp, after)
		Trigger.OnRemovedFromWorld(Wall8, function() tank.Move(besideTarget) end)
		Wall8.Destroy()
		TestMap.Poll(1, SceneTimeout, function() return tank.Location == besideTarget end, function()
			Trigger.AfterDelay(SettleDelay, function()
				TestMap.Report(case, gaveUp and HealthOf(WalledOffTarget) == 100, after ..
					"; the target has " .. HealthOf(WalledOffTarget) .. "% of its health with the tank beside it")
			end)
		end, function()
			TestMap.Report(case, false, "it never came out of the walls")
		end)
	end

	local function IsDue(ticks)
		return ticks >= Patience and ticks < 2 * Patience
	end

	Bring("fenced", 60, function(team)
		team[1].Stance = "HoldFire"
		local began = DateTime.GameTime
		WhenSet(case, 61, function()
			local first = DateTime.GameTime - began
			WhenSet(case, 62, function()
				local second = DateTime.GameTime - began - first
				Trigger.AfterDelay(SettleDelay, function()
					DrivesPast(team[1], IsDue(first) and IsDue(second) and team[1].IsIdle, "gave up after " .. first .. " and then " ..
						second .. " ticks, idle after that: " .. tostring(team[1].IsIdle))
				end)
			end)
		end)
	end)
end

-- The map has the farthest of the three first.
PassesOver = function()
	local cameFirst = false
	Trigger.OnDamaged(CapturedQuarry, function(quarry)
		if quarry.Owner ~= Hunter then
			cameFirst = HealthOf(LastQuarry) == 100
			quarry.Owner = Hunter
		end
	end)

	Bring("quarry", 70, function()
		WhenSet("passes-over", 70, function()
			TestMap.Report("passes-over", HealthOf(IslandQuarry) == 100 and cameFirst and HealthOf(CapturedQuarry) > 0 and
				LastQuarry.IsDead, "health of the one out of reach " .. HealthOf(IslandQuarry) .. "%, of the captured one " ..
				HealthOf(CapturedQuarry) .. "%, which was hit first: " .. tostring(cameFirst) .. ", of the last " ..
				HealthOf(LastQuarry) .. "%")
		end)
	end)
end

-- The team doesn't wait before the tank that it can't make out any more until its patience is at an end.
SparesDisguisedAndHidden = function()
	local hiddenSince
	DisguisedSpy.DisguiseAsType("e2", Stalker)
	Trigger.OnDamaged(CloakedTank, function()
		if not hiddenSince and not CloakedTank.IsDead then
			CloakedTank.GrantCondition("hidden")
			hiddenSince = DateTime.GameTime
		end
	end)

	Bring("stealth", 75, function()
		WhenSet("spares-disguised-hidden", 75, function()
			local infantry = HealthOf(DisguisedSpy) == 100 and HealthOf(HarmlessSoldier) == 100 and PlainSoldier.IsDead
			WhenSet("spares-disguised-hidden", 76, function()
				local took = hiddenSince and DateTime.GameTime - hiddenSince or 0
				TestMap.Report("spares-disguised-hidden", infantry and hiddenSince ~= nil and took < Patience and
					HealthOf(CloakedTank) > 0 and PlainTank.IsDead, "of the infantry only the third fell: " .. tostring(infantry) ..
					", health of the tank that cloaked " .. HealthOf(CloakedTank) .. "%, of the other " .. HealthOf(PlainTank) ..
					"%, " .. took .. " ticks later")
			end)
		end)
	end)
end

-- The nearer soldier lies within the range of the weapon that the deployed one fires, the farther one doesn't.
AttacksDeployed = function()
	Bring("dug-in", 350, function(team)
		local soldier = team[1]
		local post = soldier.Location
		local stood = false
		Trigger.OnKilled(NearSleeper, function()
			stood = soldier.Location == post and IsDeployed(soldier)
		end)

		WhenSet("attacks-deployed", 350, function()
			local went = FarSleeper.IsDead and soldier.Location ~= post
			TestMap.Report("attacks-deployed", stood and went, "the near one fell to the deployed one on its post: " ..
				tostring(stood) .. ", the far one after that: " .. tostring(went))
		end)
	end)
end

-- An engineer is gone once it has captured a building, and the second is nearer to nobody's than to the enemy's next.
-- The step that names the first building ends with its capture: the next one would go for that building too.
CapturesBuildings = function()
	Mission.Force("captors")
	WhenSet("captures-buildings", 341, function()
		local first = FirstPrize.Owner
		TestMap.Poll(1, SceneTimeout, function()
			return SecondPrize.Owner == Raider or NobodysPlant.Owner ~= Neutral
		end, function()
			local right = first == Raider and SecondPrize.Owner == Raider and NobodysPlant.Owner == Neutral
			TestMap.Report("captures-buildings", right, "the first was " .. first.InternalName .. "'s after its step, the " ..
				"second is " .. SecondPrize.Owner.InternalName .. "'s, and nobody's " .. NobodysPlant.Owner.InternalName .. "'s")
		end, function()
			TestMap.Report("captures-buildings", false, "the second was never captured")
		end)
	end)
end

-- Whoever is still in the team when the passengers are down vanishes with it.
Unloads = function(case, team, waypoint, keepsTransport, keepsPassengers)
	Bring(team, waypoint, function(arrivals)
		local transport = arrivals[1]
		local passengers = transport.Passengers

		-- A team that keeps nobody is over, and its script comes to nothing more.
		local function IsThrough()
			if keepsTransport or keepsPassengers then
				return Mission.Local(waypoint)
			end

			return not transport.HasPassengers and transport.IsIdle
		end

		TestMap.Poll(1, SceneTimeout, IsThrough, function()
			Trigger.AfterDelay(SettleDelay, function()
				local right = #arrivals == 1 and #passengers == 2 and transport.IsDead == keepsTransport and
					passengers[1].IsDead == keepsPassengers and passengers[2].IsDead == keepsPassengers
				TestMap.Report(case, right, "let go the transport: " .. tostring(not transport.IsDead) ..
					", its passengers: " .. tostring(not passengers[1].IsDead) .. ", " .. tostring(not passengers[2].IsDead))
			end)
		end, function()
			TestMap.Report(case, false, "the passengers never got off")
		end)
	end)
end

UnloadsKeepingAll = function() Unloads("unloads-keeping-all", "unload-all", 80, true, true) end
UnloadsKeepingTransport = function() Unloads("unloads-keeping-transport", "unload-transports", 81, true, false) end
UnloadsKeepingPassengers = function() Unloads("unloads-keeping-passengers", "unload-passengers", 82, false, true) end
UnloadsKeepingNone = function() Unloads("unloads-keeping-none", "unload-none", 83, false, false) end

-- Another house's vehicles make no way for the transport's passengers. They stand on each cell around it for longer
-- than a unit has patience otherwise, and once they have gone it is stopped after the first passenger got off.
UnloadsOnceFree = function()
	local case = "unloads-once-free"
	local place = Mission.Waypoint(331)

	local function HemIn()
		local vehicles = { }
		for x = -1, 1 do
			for y = -1, 1 do
				if x ~= 0 or y ~= 0 then
					vehicles[#vehicles + 1] = Actor.Create("htk", true, { Owner = Green, Location = place + CVec.New(x, y) })
				end
			end
		end

		return vehicles
	end

	Bring("crowded", 330, function(team)
		local transport = team[1]
		WhenSet(case, 331, function()
			local cameAllTheWay = transport.Location == place
			local vehicles = HemIn()
			Trigger.AfterDelay(Patience + SettleDelay, function()
				local waited = transport.PassengerCount == 2 and not Mission.Local(332)
				Utils.Do(vehicles, function(v) v.Destroy() end)
				TestMap.Poll(1, SceneTimeout, function() return transport.PassengerCount < 2 end, function()
					local left = transport.PassengerCount
					transport.PressStop()
					WhenSet(case, 332, function()
						TestMap.Report(case, cameAllTheWay and waited and left == 1 and not transport.HasPassengers,
							"came all the way: " .. tostring(cameAllTheWay) .. ", waited hemmed in: " .. tostring(waited) .. ", with " ..
							left .. " left as it was stopped and " .. transport.PassengerCount .. " in the end")
					end)
				end, function()
					TestMap.Report(case, false, "nobody got off once the others had gone")
				end)
			end)
		end)
	end)
end

Lands = function()
	Bring("landing", 90, function(arrivals)
		local tanks = arrivals[1].Passengers
		WhenSet("lands", 90, function()
			local ashore = Utils.Where(tanks, function(t) return t.IsInWorld and Map.TerrainType(t.Location) ~= "Water" end)
			TestMap.Report("lands", #tanks == 2 and #ashore == 2, #ashore .. " of " .. #tanks .. " tanks are ashore")
		end)
	end)
end

Rides = function()
	Bring("ride", 100, function(team)
		local transport = OfType(team, "htk")[1]
		local setOut = CountBusy(OfType(team, "e2"))
		WhenSet("rides", 100, function()
			local aboard = transport.PassengerCount
			WhenSet("rides", 102, function()
				TestMap.Report("rides", #team == 4 and setOut == 2 and aboard == 2 and not transport.HasPassengers and
					AreNear(team, 101), setOut .. " set out for the transport and " .. aboard .. " rode of three, all came: " ..
					tostring(AreNear(team, 101)))
			end)
		end)
	end)
end

LosesTransport = function()
	Bring("doomed", 270, function(team)
		local passengers = team[1].Passengers
		Trigger.AfterDelay(SettleDelay, function()
			local wasUnderWay = CellsFrom(team[1], Mission.Waypoint(270)) > 0
			team[1].Kill()
			Trigger.AfterDelay(2 * SettleDelay, function()
				local isOver = passengers[1].IsDead and passengers[2].IsDead and not Mission.Local(271)
				TestMap.Report("loses-transport", wasUnderWay and isOver, "it was under way: " .. tostring(wasUnderWay) ..
					", nobody is left to go on: " .. tostring(isOver))
			end)
		end)
	end)
end

RecruitsNearest = function()
	local others = { FarRecruit, NeverRecruited, StickyRecruit }
	local places = Places(others)
	Mission.Force("recruit")
	WhenSet("recruits-nearest", 111, function()
		local taken = AreNear({ FirstRecruit, SecondRecruit }, 111)
		TestMap.Report("recruits-nearest", taken and StayedAt(others, places),
			"the two nearest went: " .. tostring(taken) .. ", the others stayed: " .. tostring(StayedAt(others, places)))
	end)
end

RecruitsByGroup = function()
	Mission.Force("fifth")
	Mission.Force("any-group")
	WhenSet("recruits-by-group", 112, function()
		local fifth = IsNear(FifthGroup, 112)
		WhenSet("recruits-by-group", 114, function()
			TestMap.Report("recruits-by-group", fifth and IsNear(NinthGroup, 114), "the one of the fifth group went: " ..
				tostring(fifth) .. ", the nearest of any group: " .. tostring(IsNear(NinthGroup, 114)))
		end)
	end)
end

-- The teams look for members once a second.
RecruitsByPriority = function()
	Mission.Force("lower")
	WhenSet("recruits-by-priority", 120, function()
		Mission.Force("equal")
		Trigger.AfterDelay(SettleDelay, function()
			local equalTook = Mission.Local(121)
			Mission.Force("higher")
			WhenSet("recruits-by-priority", 123, function()
				Mission.Force("highest")
				Trigger.AfterDelay(SettleDelay, function()
					TestMap.Report("recruits-by-priority", not equalTook and IsNear(ContestedRecruit, 123) and
						not Mission.Local(124), "the team of equal priority took it: " .. tostring(equalTook) ..
						", the highest took it from one that lets nobody go: " .. tostring(Mission.Local(124)))
				end)
			end)
		end)
	end)
end

ReplacesLosses = function()
	Mission.Force("replace")
	WhenSet("replaces-losses", 131, function()
		FirstOfSeven.Kill()
		WhenSet("replaces-losses", 132, function()
			local came = AreNear({ SecondOfSeven, SpareOfSeven }, 132)
			TestMap.Report("replaces-losses", came, "the mate and the spare came: " .. tostring(came))
		end)
	end)
end

TagGoesWithTeam = function()
	Bring("tagged", 140, function(team)
		Mission.Force("poach")
		WhenSet("tag-goes-with-team", 143, function()
			local poached = Utils.Where(team, function(a) return IsNear(a, 142) end)
			local left = Utils.Where(team, function(a) return not IsNear(a, 142) end)
			if #poached ~= 1 or #left ~= 1 then
				TestMap.Report("tag-goes-with-team", false, #poached .. " of " .. #team .. " members were taken")
				return
			end

			poached[1].Kill()
			Trigger.AfterDelay(SettleDelay, function()
				local poachedCounted = Mission.Local(142)
				left[1].Kill()
				Trigger.AfterDelay(SettleDelay, function()
					TestMap.Report("tag-goes-with-team", not poachedCounted and Mission.Local(142),
						"the trigger sprang at the death of the one that left: " .. tostring(poachedCounted) ..
						", of the one that stayed: " .. tostring(Mission.Local(142)))
				end)
			end)
		end)
	end)
end

ClickTakesOut = function()
	Bring("guests", 150, function(team)
		local aside = CPos.New(89, 13)
		local order = team[1].ClickAt(aside)
		WhenSet("click-takes-out", 152, function()
			TestMap.Report("click-takes-out", order == "Move" and CellsFrom(team[1], aside) <= 1 and IsNear(team[2], 152),
				"the one clicked is " .. CellsFrom(team[1], aside) .. " cells from where it was sent, its mate " ..
				CellsFrom(team[2], Mission.Waypoint(152)) .. " from the second waypoint")
		end)
	end)
end

-- The rifle reaches four cells, and a unit that guards its area turns back a cell farther from its post than that. It
-- looks once a second how far it has come. Nothing calls it back from an enemy that is gone: it goes by itself.
GuardsArea = function()
	local case = "guards-area"
	local post = PostedSentry.Location
	local start, goal = PassingRunner.Location, CPos.New(122, 8)
	local farthest = 0

	local function IsHome()
		return PostedSentry.IsIdle and CellsFrom(PostedSentry, post) <= 2
	end

	local function NeverCameHome()
		TestMap.Report(case, false, "it is " .. CellsFrom(PostedSentry, post) .. " cells from its post")
	end

	local function LosesTheNext()
		local runner = Actor.Create("engineer", true, { Owner = Runner, Location = start })
		runner.Move(goal)
		TestMap.Poll(1, SceneTimeout, function() return CellsFrom(PostedSentry, post) >= 3 end, function()
			runner.Stop()
			runner.Destroy()
			TestMap.Poll(1, SceneTimeout, IsHome, function()
				TestMap.Report(case, farthest >= 3 and farthest <= 7, "followed one for " .. farthest ..
					" cells, lost the next, and came home from both")
			end, NeverCameHome)
		end, function()
			TestMap.Report(case, false, "it didn't follow the second enemy")
		end)
	end

	PassingRunner.Move(goal)
	TestMap.Poll(1, SceneTimeout, function()
		farthest = math.max(farthest, CellsFrom(PostedSentry, post))
		return PassingRunner.IsIdle and IsHome()
	end, LosesTheNext, NeverCameHome)
end

-- The nearest of the three is out of reach of the weapon that a deployed soldier fires. The team that takes the hunter
-- only has him stand guard, so nothing but the end of the hunt keeps him from the third.
HuntsUntilRecalled = function()
	Bring("hunt", 170, function(team)
		Trigger.OnAllKilled({ NearFox, FarFox }, function()
			Mission.Force("recall")
		end)

		WhenSet("hunts-until-recalled", 170, function()
			Trigger.AfterDelay(SettleDelay, function()
				TestMap.Report("hunts-until-recalled", team[1].IsIdle and HealthOf(LastFox) == 100, "the hunter is idle: " ..
					tostring(team[1].IsIdle) .. ", health of the last one " .. HealthOf(LastFox) .. "%")
			end)
		end)
	end)
end

-- It has room for two, and the third doesn't set out.
EntersReactor = function()
	Bring("reactor", 180, function(team)
		local left = Utils.Where(team, function(a) return a.IsIdle end)
		local places = Places(left)
		WhenSet("enters-reactor", 180, function()
			local right = #team == 3 and #left == 1 and Reactor.PassengerCount == 2 and StayedAt(left, places)
			TestMap.Report("enters-reactor", right, #team - #left .. " of " .. #team .. " set out, and " ..
				Reactor.PassengerCount .. " are inside")
		end)
	end)
end

MansBunker = function()
	Bring("manning", 370, function(team)
		WhenSet("mans-bunker", 370, function()
			local vehicle = Utils.Where(team, function(a) return a.Type == "htk" end)[1]
			TestMap.Report("mans-bunker", BattleBunker.PassengerCount == 1 and Fortress.PassengerCount == 0 and
				RedHouse.PassengerCount == 0 and vehicle.IsInWorld, BattleBunker.PassengerCount .. " inside, " ..
				Fortress.PassengerCount .. " in the vehicle that carries soldiers, " .. RedHouse.PassengerCount ..
				" in the house, the other one is out: " .. tostring(vehicle.IsInWorld))
		end)
	end)
end

-- The bunker of their own is the nearest, then comes a house that is badly damaged. The next one has room for two.
GarrisonsHouses = function()
	Bring("quartering", 410, function(team)
		WhenSet("garrisons-houses", 410, function()
			local outside = Utils.Where(team, function(a) return a.IsInWorld end)
			local near, far = NearHouse.PassengerCount, FarHouse.PassengerCount
			local elsewhere = BurntHouse.PassengerCount + EmptyBunker.PassengerCount
			local isCounted = Mission.Local(411)
			TestMap.Report("garrisons-houses", near == 2 and far == 1 and elsewhere == 0 and NearHouse.Owner == Red
				and FarHouse.Owner == Red and not isCounted and #outside == 1 and outside[1].Type == "engineer",
				near .. " in the near house, " .. far .. " in the far one, " .. elsewhere .. " elsewhere, " .. #outside ..
				" outside; the houses count as their side's: " .. tostring(isCounted))
		end)
	end)
end

-- With its last member the team is over, so its script comes to nothing more.
EntersGrinder = function()
	local cash = Red.Cash
	Bring("grinder", 185, function(team)
		Trigger.OnAllRemovedFromWorld(team, function()
			Trigger.AfterDelay(SettleDelay, function()
				TestMap.Report("enters-grinder", Red.Cash > cash and not Grinder.IsDead and not Mission.Local(185),
					"the house was paid: " .. tostring(Red.Cash > cash))
			end)
		end)

		Trigger.AfterDelay(SceneTimeout, function()
			TestMap.Report("enters-grinder", false, "not all of them went in")
		end)
	end)
end

GoesRound = function()
	Bring("loop", 190, function(team)
		local ends = { 191, 190, 191, 190 }
		local reached = 0
		TestMap.Poll(1, SceneTimeout, function()
			if IsNear(team[1], ends[reached + 1]) then
				reached = reached + 1
			end

			return reached == #ends
		end, function()
			TestMap.Report("goes-round", true, "it went there and back twice")
		end, function()
			TestMap.Report("goes-round", false, "it came to " .. reached .. " ends of the way")
		end)
	end)
end

-- The car comes with the soldier aboard. The one that Red has of his kind stands nearer to the team than Haven's.
ChangesHouse = function()
	local case = "changes-house"
	Bring("defect", 195, function(team)
		local car = team[1]
		WhenSet(case, 196, function()
			local others = Utils.Where(Haven.GetActorsByType("flakt"), function(a) return a ~= HavensOwn end)
			local changed = #team == 1 and #others == 1 and car.Owner == Haven and IsNear(car, 196)
			local stand = Utils.All({ car, others[1] }, function(a) return a.Stance == "Defend" end)
			local lost = Mission.Local(198)
			Utils.Do(others, function(a) a.Kill() end)
			WhenSet(case, 197, function()
				local came = AreNear({ car, HavensOwn }, 197) and not IsNear(RedsOwn, 197)
				TestMap.Report(case, changed and stand and not lost and Mission.Local(198) and came,
					"both changed sides: " .. tostring(changed) .. ", stand as before: " .. tostring(stand) ..
					", counted as lost by that: " .. tostring(lost) .. ", by his death: " .. tostring(Mission.Local(198)) ..
					", and the new house's soldier came for him: " .. tostring(came))
			end)
		end)
	end)
end

SettlesAndVanishes = function()
	local function Yards()
		return Map.ActorsInCircle(Map.CenterOfCell(Mission.Waypoint(210)), WDist.FromCells(4), function(a)
			return a.Type == "gacnst"
		end)
	end

	-- The yard joins the world at the end of the tick in which the step is over.
	Bring("settle", 210, function()
		WhenSet("settles-and-vanishes", 210, function()
			Trigger.AfterDelay(1, function()
				local built = #Yards()
				TestMap.WaitFor("settles-and-vanishes", function() return #Yards() == 0 end, SceneTimeout, function()
					TestMap.Report("settles-and-vanishes", built == 1, built .. " yard stood there, and is gone")
				end, "the yard didn't go with its team")
			end)
		end)
	end)
end

BreaksUp = function()
	Bring("stillborn", 220, function(team)
		local places = Places(team)
		Trigger.AfterDelay(SettleDelay, function()
			TestMap.Report("breaks-up", #team == 2 and StayedAt(team, places) and not Mission.Local(221),
				"both stand where they came: " .. tostring(StayedAt(team, places)))
		end)
	end)

	Mission.Force("break-up")
end

GoesOnOffMap = function()
	Bring("off-map", 230, function(team)
		WhenSet("goes-on-off-map", 232, function()
			TestMap.Report("goes-on-off-map", team[1].IsInWorld and IsNear(team[1], 230), "it is " ..
				CellsFrom(team[1], Mission.Waypoint(230)) .. " cells from where it came")
		end)
	end)
end

ChoosesBuilding = function()
	local fallen = { }
	local names = { "Nearest", "Farthest", "Threatening", "Quiet", "Spared" }
	for i, barracks in ipairs({ NearestBarracks, FarthestBarracks, ThreateningBarracks, QuietBarracks, SparedBarracks }) do
		Trigger.OnKilled(barracks, function() fallen[#fallen + 1] = names[i] end)
	end

	Bring("assault", 240, function()
		WhenSet("chooses-building", 244, function()
			local order = table.concat(fallen, ", ")
			TestMap.Report("chooses-building", order == "Nearest, Farthest, Threatening, Quiet", "fell in turn: " .. order)
		end)
	end)
end

FacesScattersPanics = function()
	Bring("antics", 250, function(team)
		local soldier = OfType(team, "e2")[1]
		local vehicle = OfType(team, "htk")[1]
		local places = Places({ soldier, vehicle })
		WhenSet("faces-scatters-panics", 250, function()
			local turned = Utils.All(team, function(a) return a.Facing == Angle.South end)
			local began = DateTime.GameTime
			WhenSet("faces-scatters-panics", 252, function()
				local stood = DateTime.GameTime - began >= 90 and StayedAt({ soldier, vehicle }, places)
				WhenSet("faces-scatters-panics", 253, function()
					local scattered = soldier.Location ~= places[1] and vehicle.Location ~= places[2]
					local after = Places({ soldier, vehicle })
					Trigger.AfterDelay(SettleDelay, function()
						local panicked = soldier.Location ~= after[1] and vehicle.Location == after[2]
						TestMap.Report("faces-scatters-panics", turned and stood and scattered and panicked,
							"turned: " .. tostring(turned) .. ", stood: " .. tostring(stood) .. ", scattered: " ..
							tostring(scattered) .. ", only the soldier ran again: " .. tostring(panicked))
					end)
				end)
			end)
		end)
	end)
end

-- A base's middle is that of its buildings, and a team gathers twelve cells from the enemy's.
VisitsBases = function()
	Bring("bases", 260, function(team)
		local soldier = team[1]
		WhenSet("visits-bases", 260, function()
			local away = CellsFrom(soldier, FortPlant.Location)
			WhenSet("visits-bases", 261, function()
				local base = CPos.New(55, -40)
				local home = CellsFrom(soldier, base)
				WhenSet("visits-bases", 262, function()
					local barracks = CellsFrom(soldier, ScoutBarracks.Location)
					TestMap.Report("visits-bases", away >= 9 and away <= 15 and home <= NearEnough + 1 and
						barracks <= NearEnough + 1, away .. " cells from the enemy's base, " .. home ..
						" from the middle of its own, " .. barracks .. " from the building")
					RegroupsElsewhere()
				end)
			end)
		end)
	end)
end

RegroupsElsewhere = function()
	Mission.Force("move-base")
	Bring("regroups", 260, function(team)
		WhenSet("regroups-elsewhere", 265, function()
			TestMap.Report("regroups-elsewhere", IsNear(team[1], 265),
				CellsFrom(team[1], Mission.Waypoint(265)) .. " cells from where the trigger put it")
		end)
	end)
end

VisitsEnemy = function()
	Bring("visiting", 375, function(team)
		WhenSet("visits-enemy", 375, function()
			local distance = CellsFrom(team[1], VisitedPlant.Location)
			TestMap.Report("visits-enemy", distance <= NearEnough + 1, distance .. " cells from the enemy's building")
		end)
	end)
end

FightsBack = function()
	Bring("provoked", 300, function(team)
		WhenSet("fights-back", 301, function()
			TestMap.Report("fights-back", HealthOf(FirstSleeper) == 100 and FirstSniper.IsDead and IsNear(team[1], 301),
				"health of the one that slept " .. HealthOf(FirstSleeper) .. "%, of the one that fired " ..
				HealthOf(FirstSniper) .. "%")
		end)
	end)
end

IgnoresAttacks = function()
	Bring("unmoved", 310, function(team)
		WhenSet("ignores-attacks", 311, function()
			TestMap.Report("ignores-attacks", HealthOf(team[1]) < 100 and HealthOf(SecondSniper) == 100 and
				IsNear(team[1], 311), "it came with " .. HealthOf(team[1]) .. "% of its health, who fired has " ..
				HealthOf(SecondSniper) .. "%")
		end)
	end)
end

AttacksOnItsWay = function()
	Bring("aggressive", 320, function(team)
		WhenSet("attacks-on-its-way", 321, function()
			TestMap.Report("attacks-on-its-way", SecondSleeper.IsDead and IsNear(team[1], 321),
				"health of the one that slept " .. HealthOf(SecondSleeper) .. "%")
		end)
	end)
end

Patrols = function()
	Bring("patrol", 390, function(team)
		WhenSet("patrols", 391, function()
			TestMap.Report("patrols", ThirdSleeper.IsDead and IsNear(team[1], 391),
				"health of the one that slept " .. HealthOf(ThirdSleeper) .. "%")
		end)
	end)
end

FliesOnSpent = function()
	Mission.Force("spent")
	WhenSet("flies-on-spent", 380, function()
		local plane = Red.GetActorsByType("orca")[1]
		local isHit = not StandingYard.IsDead and StandingYard.Health < StandingYard.MaxHealth
		TestMap.Report("flies-on-spent", plane ~= nil and IsNear(plane, 382) and isHit,
			"its target has " .. HealthOf(StandingYard) .. "% of its health")
	end)
end

AsksEachOfAType = function()
	Mission.Force("split")
	WhenSet("asks-each-of-a-type", 385, function()
		TestMap.Report("asks-each-of-a-type", MainlandPrey.IsDead, "the vehicle has " .. HealthOf(MainlandPrey) ..
			"% of its health")
	end)
end

-- Whom the player has sent, built or taken over stand nearer to the team's waypoint than the one that it may take.
TakesPersonsOwn = function()
	TestMap.Report("has-rank", SpareSoldier.Level == 2 and OrderedSoldier.Level == 0, "it is " .. SpareSoldier.Level)
	local spot, wasTold, wasTaken = SpareSoldier.Location, false, false
	local refused, why = pcall(function() OrderedSoldier.PressStance("Nonsense") end)
	local named = string.find(tostring(why), "Unknown stance type", 1, true) ~= nil
	TestMap.Report("refuses-unknown-stance", not refused and named, "pressing an unknown stance: " .. tostring(why))
	OrderedSoldier.PressStance("holdfire")
	OrderedSoldier.ClickAt(CPos.New(98, -67))
	Mission.Force("called-elsewhere")
	OwnBarracks.Produce("e1")
	OwnYuri.ClickOn(TakenSoldier)
	EnemyYuri.ClickOn(FreedSoldier)
	Trigger.AfterDelay(2 * SettleDelay, function()
		wasTold = OrderedSoldier.Stance == "HoldFire"
		wasTaken = FreedSoldier.Owner == EnemyYuri.Owner
		EnemyYuri.Kill()
	end)

	Trigger.AfterDelay(3 * SettleDelay, function()
		Mission.Force("called-up")
		WhenSet("takes-persons-own", 361, function()
			-- Those of another case came to the player far from here.
			local trained = Utils.Where(Player.GetPlayer("Tester").GetActorsByType("e1"), function(a) return IsNear(a, 361) end)
			local come = AreNear({ OrderedSoldier, TakenSoldier, FreedSoldier }, 361)
			TestMap.Report("takes-persons-own", wasTaken and come and #trained == 1 and SpareSoldier.Location == spot,
				"one was an enemy's for a while: " .. tostring(wasTaken) .. ", the three have come: " .. tostring(come) ..
				", and with them " .. #trained .. " of those trained")

			Trigger.AfterDelay(SettleDelay, function()
				TestMap.Report("keeps-stance", wasTold and OrderedSoldier.Stance == "HoldFire", "its stance is " ..
					OrderedSoldier.Stance)
				Mission.Force("send-hunting")
				Trigger.AfterDelay(1, function()
					Mission.Force("called-again")
					WhenSet("takes-again-from-hunt", 362, function()
						local called = Utils.Where({ OrderedSoldier, TakenSoldier, FreedSoldier, SpareSoldier }, function(a)
							return IsNear(a, 360)
						end)
						TestMap.Report("takes-again-from-hunt", #called == 1, #called .. " have come")
					end)
				end)
			end)
		end)
	end)
end

-- The one that has been a yard stands nearer to the team's waypoint.
TakesPersonsYard = function()
	local case = "takes-persons-yard"
	local tester = Player.GetPlayer("Tester")
	OwnMover.ClickOn(OwnMover)
	local yards = function() return tester.GetActorsByType("gacnst") end
	local movers = function() return tester.GetActorsByType("amcv") end
	local never = function() TestMap.Report(case, false, "the player's never changed its form") end
	TestMap.Poll(1, SceneTimeout, function() return #yards() == 1 and #movers() == 1 end, function()
		Trigger.AfterDelay(SettleDelay, function() yards()[1].ClickOn(yards()[1]) end)
		TestMap.Poll(1, SceneTimeout, function() return #yards() == 0 and #movers() == 2 end, function()
			Mission.Force("moving-house")
			WhenSet(case, 396, function()
				local own = Utils.Where(movers(), function(a) return a ~= SpareMover end)[1]
				TestMap.Report(case, IsNear(own, 396) and not IsNear(SpareMover, 396), "the one that was a yard is " ..
					CellsFrom(own, Mission.Waypoint(396)) .. " cells from the waypoint, the other " ..
					CellsFrom(SpareMover, Mission.Waypoint(396)))
			end)
		end, never)
	end, never)
end

Breaches = function()
	Mission.Force("breach")
	WhenSet("breaches", 400, function()
		TestMap.Report("breaches", FarBunker.IsDead and HealthOf(NearFortress) == 100, "the bunker has " ..
			HealthOf(FarBunker) .. "% of its health, the vehicle " .. HealthOf(NearFortress) .. "%")
	end)
end

EscortsSpent = function()
	local case = "escorts-spent"
	Bring("escort", 405, function(team)
		local plane = Utils.Where(team, function(a) return a.Type == "orca" end)[1]
		local prey = EscortsPrey.Location
		WhenSet(case, 405, function()
			Trigger.AfterDelay(SettleDelay, function()
				local isThere = not plane.IsDead and CellsFrom(plane, prey) <= NearEnough
				TestMap.Report(case, EscortsPrey.IsDead and isThere, "the soldier has " .. HealthOf(EscortsPrey) ..
					"% of its health, the plane is " .. CellsFrom(plane, prey) .. " cells from there")
			end)
		end)
	end)
end

WorldLoaded = function()
	TestMap.Start("mission-teams", {
		"arrives-whole", "comes-by-chronosphere", "moves-near", "deploys-and-packs-up", "fires-deployed",
		"skips-unreachable", "one-salvo", "gives-up-fenced-in", "passes-over", "spares-disguised-hidden",
		"attacks-deployed", "captures-buildings", "unloads-keeping-all", "unloads-keeping-transport",
		"unloads-keeping-passengers", "unloads-keeping-none", "unloads-once-free", "lands", "rides", "loses-transport",
		"recruits-nearest", "recruits-by-group", "recruits-by-priority", "replaces-losses", "tag-goes-with-team",
		"click-takes-out", "guards-area", "hunts-until-recalled", "enters-reactor", "mans-bunker", "garrisons-houses",
		"enters-grinder", "goes-round", "changes-house", "settles-and-vanishes", "breaks-up", "goes-on-off-map",
		"chooses-building", "faces-scatters-panics", "visits-bases", "regroups-elsewhere", "visits-enemy", "fights-back",
		"patrols", "flies-on-spent", "asks-each-of-a-type", "takes-again-from-hunt", "has-rank",
		"refuses-unknown-stance",
		"ignores-attacks", "attacks-on-its-way",
		"takes-persons-own", "takes-persons-yard", "breaches", "escorts-spent", "keeps-stance"
	})

	TestMap.Look(CPos.New(72, -4))

	-- The mission begins in the tick after the one that loads the script.
	Trigger.AfterDelay(1, function()
		Utils.Do({
			ArrivesWhole, ComesByChronosphere, MovesNear, DeploysAndPacksUp, FiresDeployed, SkipsUnreachable,
			OneSalvo, GivesUpFencedIn, PassesOver, SparesDisguisedAndHidden, AttacksDeployed, CapturesBuildings,
			UnloadsKeepingAll, UnloadsKeepingTransport, UnloadsKeepingPassengers, UnloadsKeepingNone, UnloadsOnceFree,
			Lands, Rides, LosesTransport, RecruitsNearest, RecruitsByGroup, RecruitsByPriority, ReplacesLosses,
			TagGoesWithTeam, ClickTakesOut, GuardsArea, HuntsUntilRecalled, EntersReactor, MansBunker, GarrisonsHouses,
			EntersGrinder, GoesRound, ChangesHouse, SettlesAndVanishes, BreaksUp, GoesOnOffMap, ChoosesBuilding,
			FacesScattersPanics, VisitsBases, VisitsEnemy, FightsBack, IgnoresAttacks, AttacksOnItsWay, TakesPersonsOwn,
			TakesPersonsYard, Breaches, EscortsSpent, Patrols, FliesOnSpent, AsksEachOfAType
		}, function(scene) scene() end)
	end)
end
