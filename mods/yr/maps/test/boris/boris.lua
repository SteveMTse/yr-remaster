--[[
   Regression test for Boris's air strike (boris and his bpln jets): ordered to attack a building, he marks it with
   a designator beam that does no damage, and the mark calls a team of jets in at the map's edge; they fly at the
   building, fire their missiles at it until they have none left, then fly off the map and are gone. The team belongs
   to Boris's owner and keeps that owner whatever happens to him afterwards; he can call one team and must wait out a
   recharge before the next, one and the same for every rank he holds; a plane shot down does not stop the others,
   planes whose target is destroyed leave with the missiles they still hold, so do planes whose target, an enemy's
   when it was marked, is captured by their own side before they strike, and a mark forced on a building that isn't an
   enemy's brings a strike just the same. An elite Boris calls the team of an elite strike, which the strike maps'
   rules make bigger so the two can be told apart. Like Tanya, Boris can't be mind-controlled.

   It plays itself. Run
     tools/testmaps/run_test_map.py boris
   which starts the game on this map and prints the "TEST boris" lines of the lua log. The helpers it shares with
   boris-fog, which plays the cases only fog can show, are in yr|scripts/airstrike-test.lua.
   Each case places its own Boris, Tester's, and each strike case its own power plant for him to mark; every one is
   Enemy's save the forced-neutral case's, which is Neutral's. The strike maps' rules give every power plant 10000 hit
   points, far more than a strike takes, so none falls unless a case destroys it:
     mind-control-immune   a Yuri of Enemy's ordered to take Boris can't, while a second, as far from a GI of
                           Tester's, takes it: Boris stays Tester's;
     arms-ifv              Boris aboard an IFV of Tester's arms it with the hero's weapon, as Tanya does: the IFV
                           leaves an enemy tank alone, and its first hit on an enemy engineer is the hero's, not the
                           sniper's;
     calls-team            an attack order on a power plant eight cells away marks it and a team of three jets sets
                           out from beyond the map's edge, all of them Tester's; one of their missiles damages the
                           building;
     one-team-per-recharge the same order left standing for a minute afterwards: no second team comes before the
                           recharge has run out;
     boris-killed          Boris killed once his team has set out: the team still strikes the building, and every
                           plane alive is still Tester's;
     boris-handed-over     Boris handed to Enemy, as a mission's script may hand him over: the team already called
                           keeps its owner;
     plane-shot-down       one of the planes shot down as they set out: the others still strike the building;
     target-destroyed      the power plant destroyed as the team sets out, before any plane can have fired at it: the
                           planes leave the map with their missiles;
     target-captured       Boris marks an enemy's power plant without force, and it is handed to Tester as the team
                           sets out, as an engineer's capture would hand it over: the planes spare it and leave. In
                           the open the engine ends their attack on a captured building whatever the strike's rule
                           says, so boris-fog's captured-under-fog is the case that checks the rule;
     forced-neutral        Boris forced to mark a Neutral building: the team strikes it and leaves as any forced
                           attack would;
     promoted-recharge     Boris made elite once his rookie team has set out: no elite team comes before the recharge
                           he started on as a rookie has run out;
     near-edge             a power plant on the map's last rows, where the team comes in: the team is in range of it
                           before it is on the map, where no plane may fire, and the jets fly on over it, fire on it
                           and leave. Planes that hovered would stop where they came in range and stay there;
     elite-team            an elite Boris: his team has five planes.
   No case inherits another's recharge, and every case after the recharge watch starts only once the sky is clear
   again, so Planes() never mixes two teams. Each strike case's Boris is stopped, killed or left without a target once
   his team has set out: a forced order left standing brings a new team each time his recharge runs out, in a later
   case. The camera looks at calls-team's power plant, so a run can also be watched.
]]

-- Where each case places its Boris and what he marks: eight cells apart along a row of x, the pairs ten rows down
-- from one another. A cell is on this isometric map only where its x is well above its y and the two add up to well
-- under the map's height, so the lowest pair stands ten cells east of the column above it and one pair starts a third
-- column; every cell below is on the map. Every case has its own pair, so no building
-- overlaps, no Boris stands on another's target and no case inherits another's recharge.
CallsTeamBorisCell = CPos.New(60, 20)
CallsTeamBuildingCell = CPos.New(68, 20)
KilledBorisCell = CPos.New(60, 30)
KilledBuildingCell = CPos.New(68, 30)
HandedOverBorisCell = CPos.New(60, 40)
HandedOverBuildingCell = CPos.New(68, 40)
ForcedBorisCell = CPos.New(60, 50)
ForcedBuildingCell = CPos.New(68, 50)
ShotDownBorisCell = CPos.New(90, 20)
ShotDownBuildingCell = CPos.New(98, 20)
DestroyedTargetBorisCell = CPos.New(90, 30)
DestroyedTargetBuildingCell = CPos.New(98, 30)
CapturedBorisCell = CPos.New(110, 20)
CapturedBuildingCell = CPos.New(118, 20)
EliteBorisCell = CPos.New(90, 40)
EliteBuildingCell = CPos.New(98, 40)
PromotedBorisCell = CPos.New(70, 60)
PromotedBuildingCell = CPos.New(78, 60)
-- Outside that layout, on purpose: this power plant's far cells are on the map's last row, on the +y side its team
-- comes in from.
NearEdgeBorisCell = CPos.New(108, 26)
NearEdgeBuildingCell = CPos.New(116, 26)
-- Where mind-control-immune places Boris, the GI and the Yuri ordered to take each: apart from the strike cases'
-- pairs, each Yuri three cells east of its target.
ImmuneBorisCell = CPos.New(80, 50)
ImmuneBorisYuriCell = CPos.New(83, 50)
ImmuneGICell = CPos.New(80, 54)
ImmuneGIYuriCell = CPos.New(83, 54)

-- The planes an elite Boris calls: the elite strike's SquadSize in yr|rules/test-airstrike.yaml, bigger than a
-- rookie's so that the two can be told apart.
EliteTeamSize = 5

-- Half of the two-minute recharge in the strike maps' rules: long enough to see the first team fire and leave, and
-- short enough that the recharge can't run out while it is watched.
RechargeWatch = DateTime.Seconds(60)

-- How long mind-control-immune waits for its GI to be taken: if it never is, the case shows nothing, and fails.
MindControlTimeout = DateTime.Seconds(20)

-- How long mind-control-immune then waits before it looks at Boris: the first Yuri would have taken him by then.
TakeoverWatch = DateTime.Seconds(2)

-- Where arms-ifv places its IFV, the enemy tank three cells east of it and the enemy engineer three cells south, apart
-- from every other case's units.
IFVCell = CPos.New(100, 34)
IFVTankCell = CPos.New(103, 34)
IFVEngineerCell = CPos.New(100, 37)

-- How long arms-ifv leaves its IFV with the tank, and then waits for the engineer to die: an IFV firing its own
-- missiles hits the tank well within it, and the hero's weapon kills the engineer well within it.
IFVWatch = DateTime.Seconds(5)

-- What one hit of the hero's weapon deals an engineer under this map's weapons. The sniper's, which also hits only
-- infantry, deals another amount, so the IFV's first hit tells arms-ifv which of the two it took.
HeroHit = 30

-- Watches for a second team through RechargeWatch while Boris goes on marking. It counts the planes every second and
-- keeps the fewest it has seen: planes leaving lower that count and only a new team can raise it again, so any rise
-- fails the case with failure. At the end of the watch Boris's order is stopped and the case passes with success.
WatchRecharge = function(case, boris, failure, success, onDone)
	local lowest = nil
	local rose = false
	local waited = 0

	local function Check()
		local count = #Planes()

		if lowest == nil or count < lowest then
			lowest = count
		elseif count > lowest then
			rose = true
		end

		if rose then
			TestMap.Report(case, false, failure)
			return
		end

		if waited >= RechargeWatch then
			boris.Stop()
			TestMap.Report(case, true, success)
			onDone()
			return
		end

		waited = waited + DateTime.Seconds(1)
		Trigger.AfterDelay(DateTime.Seconds(1), Check)
	end

	Check()
end

-- Like Tanya, Boris can't be mind-controlled: his rules give him no target type that a Yuri's weapon fires at. Two
-- Yuris of Enemy's are ordered at once to take him and a GI of Tester's placed as he is, and the one that takes the GI
-- shows that such an order works here, so a Boris still Tester's is immune, and not missed. A poll on every tick kills
-- the GI on the tick after it changes hands, before the stance it takes with Enemy can have it fire on Boris. Two
-- seconds later, by when the first Yuri would have taken Boris too, the case reports, and all three die, so nothing of
-- it is left for the strike cases.
RunMindControlImmune = function(onDone)
	local boris = CreateBoris(ImmuneBorisCell)
	local gi = Actor.Create("e1", true, { Owner = Tester, Location = ImmuneGICell })
	local borisYuri = Actor.Create("yuri", true, { Owner = Enemy, Location = ImmuneBorisYuriCell })
	local giYuri = Actor.Create("yuri", true, { Owner = Enemy, Location = ImmuneGIYuriCell })

	-- CreateBoris holds Boris's fire; the GI's and the Yuris' are held too, so that only the two orders act.
	gi.Stance = "HoldFire"
	borisYuri.Stance = "HoldFire"
	giYuri.Stance = "HoldFire"

	Trigger.AfterDelay(SettleDelay, function()
		borisYuri.Attack(boris, true, true)
		giYuri.Attack(gi, true, true)

		TestMap.Poll(1, MindControlTimeout, function() return gi.Owner == Enemy end, function()
			gi.Kill()

			Trigger.AfterDelay(TakeoverWatch, function()
				if boris.Owner ~= Tester then
					TestMap.Report("mind-control-immune", false, "a Yuri took Boris")
					return
				end

				TestMap.Report("mind-control-immune", true, "a Yuri took the GI but not Boris")
				borisYuri.Kill()
				giYuri.Kill()
				boris.Kill()
				onDone()
			end)
		end, function()
			TestMap.Report("mind-control-immune", false, "the second Yuri never took the GI, so the case shows nothing")
		end)
	end)
end

-- Boris arms an IFV with the hero's weapon, as Tanya does. The IFV leaves an enemy tank alone, which its own missiles
-- would hit, and kills an enemy engineer brought in afterwards, which the hero's weapon is for; its first hit tells the
-- hero's weapon from the sniper's, which also spares vehicles. The tank holds its fire, and the case removes the IFV,
-- Boris and the tank once it passes, so nothing of it is left for the strike cases.
RunArmsIFV = function(onDone)
	local case = "arms-ifv"
	local ifv = Actor.Create("fv", true, { Owner = Tester, Location = IFVCell, Facing = Angle.East })
	ifv.LoadPassenger(Actor.Create("boris", false, { Owner = Tester }))
	local tank = Actor.Create("htnk", true, { Owner = Enemy, Location = IFVTankCell, Facing = Angle.West })
	tank.Stance = "HoldFire"

	Trigger.AfterDelay(IFVWatch, function()
		if tank.Health < tank.MaxHealth then
			TestMap.Report(case, false, "the IFV fired at the tank")
			return
		end

		local engineer = Actor.Create("engineer", true, { Owner = Enemy, Location = IFVEngineerCell })
		local firstHit
		Trigger.OnDamaged(engineer, function(_, attacker, damage)
			if firstHit == nil and attacker == ifv then
				firstHit = damage
			end
		end)

		TestMap.WaitFor(case, function() return engineer.IsDead end, IFVWatch, function()
			if firstHit ~= HeroHit then
				local hit = firstHit == nil and "no hit of the IFV's" or "a hit of " .. firstHit
				TestMap.Report(case, false, "the engineer died of " .. hit .. ", not the hero's " .. HeroHit)
				return
			end

			TestMap.Report(case, true, "the IFV left the tank alone and killed the engineer with the hero's weapon")
			ifv.Destroy()
			tank.Destroy()
			onDone()
		end, "the IFV never killed the engineer")
	end)
end

-- An attack order marks the building and calls a team of TeamSize jets in from the map's edge; they are Boris's
-- owner's and they fire on it. The order is left standing for the recharge watch, which goes on with the same pair.
RunCallsTeam = function(onDone)
	local boris = CreateBoris(CallsTeamBorisCell)
	local building = CreateBuilding(CallsTeamBuildingCell)

	Trigger.AfterDelay(SettleDelay, function()
		local strikes = RecordStrikes(building)
		boris.Attack(building, true, true)

		WhenTeamSetsOut("calls-team", TeamSize, function(planes)
			if #planes ~= TeamSize then
				TestMap.Report("calls-team", false, "the team has " .. #planes .. " planes, not " .. TeamSize)
				return
			end

			if ForeignPlane(planes) then
				TestMap.Report("calls-team", false, "a bpln of the team is not Tester's")
				return
			end

			TestMap.WaitFor("calls-team", function() return Struck(strikes) end, StrikeTimeout, function()
				TestMap.Report("calls-team", true, "a team of " .. TeamSize .. " struck the building")
				onDone(boris)
			end, "the team set out and never fired on the building")
		end)
	end)
end

-- One team per recharge: Boris is still ordered to mark the building, so he keeps firing his beam at it, and only
-- the recharge keeps a second team away. His order is stopped once the watch is over.
RunOneTeamPerRecharge = function(boris, onDone)
	WatchRecharge("one-team-per-recharge", boris, "a second team came before the recharge",
		"no second team within the recharge", onDone)
end

-- The team belongs to Boris's owner rather than to him, so killing him once the planes have set out does not recall
-- them: they strike the building, and every plane still alive is Tester's.
RunBorisKilled = function(onDone)
	local boris = CreateBoris(KilledBorisCell)
	local building = CreateBuilding(KilledBuildingCell)

	Trigger.AfterDelay(SettleDelay, function()
		local strikes = RecordStrikes(building)
		boris.Attack(building, true, true)

		WhenTeamSetsOut("boris-killed", TeamSize, function()
			boris.Kill()

			TestMap.WaitFor("boris-killed", function() return Struck(strikes) end, StrikeTimeout, function()
				if ForeignPlane(Planes()) then
					TestMap.Report("boris-killed", false, "a bpln of the team changed hands with Boris dead")
					return
				end

				TestMap.Report("boris-killed", true, "the team struck after Boris died")
				onDone()
			end, "the team never struck the building after Boris died")
		end)
	end)
end

-- The same, but Boris is handed to Enemy instead of killed, as a mission's script may hand him over: the planes
-- already called keep the owner they were raised under, and only a plane that changes hands would say otherwise. The
-- handover takes effect at the end of the tick and gives him the stance Enemy's units start with, which attacks
-- anything in range, so a tick later he is held and stopped: he neither marks the building, now his own side's, again
-- nor hunts the next cases' Borises.
RunBorisHandedOver = function(onDone)
	local boris = CreateBoris(HandedOverBorisCell)
	local building = CreateBuilding(HandedOverBuildingCell)

	Trigger.AfterDelay(SettleDelay, function()
		local strikes = RecordStrikes(building)
		boris.Attack(building, true, true)

		WhenTeamSetsOut("boris-handed-over", TeamSize, function()
			boris.Owner = Enemy
			Trigger.AfterDelay(1, function()
				boris.Stance = "HoldFire"
				boris.Stop()
			end)

			TestMap.WaitFor("boris-handed-over", function() return Struck(strikes) end, StrikeTimeout, function()
				if ForeignPlane(Planes()) then
					TestMap.Report("boris-handed-over", false, "a bpln changed hands with Boris under Enemy")
					return
				end

				TestMap.Report("boris-handed-over", true, "the team kept its owner")
				onDone()
			end, "the team never struck the building once Boris was Enemy's")
		end)
	end)
end

-- A plane shot down as the team sets out does not stop the others, which still strike the building. Strikes are
-- recorded only from the kill on, so the strike counted is the rest of the team's. Boris is stopped once his team has
-- set out: the strike is the team's, and his order would bring another later in the run.
RunPlaneShotDown = function(onDone)
	local boris = CreateBoris(ShotDownBorisCell)
	local building = CreateBuilding(ShotDownBuildingCell)

	Trigger.AfterDelay(SettleDelay, function()
		boris.Attack(building, true, true)

		WhenTeamSetsOut("plane-shot-down", TeamSize, function(planes)
			planes[1].Kill()
			boris.Stop()

			local strikes = RecordStrikes(building)

			TestMap.WaitFor("plane-shot-down", function() return Struck(strikes) end, StrikeTimeout, function()
				TestMap.Report("plane-shot-down", true, "the rest of the team struck")
				onDone()
			end, "the rest of the team never fired on the building")
		end)
	end)
end

-- Planes whose target is destroyed have nothing left to fire at, so they leave with the missiles they still hold;
-- planes that stayed would keep the sky from clearing. A plane also leaves once its missiles are spent, so the
-- building is destroyed as the team sets out from beyond the map's edge, before any plane can have fired: only then is
-- the target the reason they leave.
RunTargetDestroyed = function(onDone)
	local boris = CreateBoris(DestroyedTargetBorisCell)
	local building = CreateBuilding(DestroyedTargetBuildingCell)

	Trigger.AfterDelay(SettleDelay, function()
		local strikes = RecordStrikes(building)
		boris.Attack(building, true, true)

		WhenTeamSetsOut("target-destroyed", TeamSize, function()
			if Struck(strikes) then
				TestMap.Report("target-destroyed", false, "a plane fired before the building fell")
				return
			end

			building.Kill()

			WhenSkyClear("target-destroyed", function()
				TestMap.Report("target-destroyed", true, "the planes left with their missiles once their target fell")
				onDone()
			end)
		end)
	end)
end

-- A strike called on an enemy's building because it was an enemy's must not fall on it once it is Tester's own. Boris
-- marks it without force, and it changes hands as the team sets out from beyond the map's edge, before any plane can
-- have fired; his order is stopped then, so he marks nothing more. In the open the change of hands voids the planes'
-- target whatever the strike's rule says, so this case shows only that they leave: boris-fog's captured-under-fog is
-- the one that fails if the rule does.
RunTargetCaptured = function(onDone)
	local boris = CreateBoris(CapturedBorisCell)
	local building = CreateBuilding(CapturedBuildingCell)

	Trigger.AfterDelay(SettleDelay, function()
		local strikes = RecordStrikes(building)
		boris.Attack(building, true, false)

		WhenTeamSetsOut("target-captured", TeamSize, function()
			if Struck(strikes) then
				TestMap.Report("target-captured", false, "a plane fired before the building changed hands")
				return
			end

			building.Owner = Tester
			boris.Stop()

			WhenSkyClear("target-captured", function()
				ReportSpared("target-captured", strikes, "the planes spared a building their side captured")
				onDone()
			end)
		end)
	end)
end

-- Boris forced to mark a building that isn't an enemy's: his team strikes it, as any forced attack would, and leaves.
-- Held to their own rules, the planes could never fire at it and would circle it forever. His order is stopped once
-- the team has struck, so he calls no other team later in the run.
RunForcedNeutral = function(onDone)
	local boris = CreateBoris(ForcedBorisCell)
	local building = CreateBuilding(ForcedBuildingCell, Neutral)

	Trigger.AfterDelay(SettleDelay, function()
		local strikes = RecordStrikes(building)
		boris.Attack(building, true, true)

		WhenTeamSetsOut("forced-neutral", TeamSize, function()
			TestMap.WaitFor("forced-neutral", function() return Struck(strikes) end, StrikeTimeout, function()
				boris.Stop()

				WhenSkyClear("forced-neutral", function()
					TestMap.Report("forced-neutral", true, "the team struck a Neutral building and left")
					onDone()
				end)
			end, "the team never fired on a building that isn't an enemy's")
		end)
	end)
end

-- Boris has one air strike per rank, and they share one recharge. Made elite while the recharge he started as a
-- rookie runs, he goes on marking the building with his elite designator, and no team may come before that recharge
-- has run out.
RunPromotedRecharge = function(onDone)
	local boris = CreateBoris(PromotedBorisCell)
	local building = CreateBuilding(PromotedBuildingCell)

	Trigger.AfterDelay(SettleDelay, function()
		boris.Attack(building, true, true)

		WhenTeamSetsOut("promoted-recharge", TeamSize, function()
			boris.GiveLevels(2, true)

			WatchRecharge("promoted-recharge", boris, "an elite team came within his rookie recharge",
				"promoted during the recharge, he waited it out", onDone)
		end)
	end)
end

-- The team enters the map across the edge behind the building and is in range of it before it is on the map, where no
-- plane may fire. Jets fly on over the building and fire on it from inside the map; Boris is stopped once his team has
-- set out, so that his team is the only one.
RunNearEdge = function(onDone)
	local boris = CreateBoris(NearEdgeBorisCell)
	local building = CreateBuilding(NearEdgeBuildingCell)

	Trigger.AfterDelay(SettleDelay, function()
		local strikes = RecordStrikes(building)
		boris.Attack(building, true, true)

		WhenTeamSetsOut("near-edge", TeamSize, function()
			boris.Stop()

			TestMap.WaitFor("near-edge", function() return Struck(strikes) end, StrikeTimeout, function()
				WhenSkyClear("near-edge", function()
					TestMap.Report("near-edge", true, "the team struck a building on the map's edge and left")
					onDone()
				end)
			end, "the team never fired on a building on the map's edge")
		end)
	end)
end

-- An elite Boris calls the team of an elite strike, which the strike maps' rules make bigger than a rookie's so the
-- two can be told apart. A rookie's team never reaches that size, so it fails the case when SetOutTimeout runs out.
-- The last case, so no sky need be clear after it.
RunEliteTeam = function()
	local boris = CreateBoris(EliteBorisCell)
	local building = CreateBuilding(EliteBuildingCell)

	Trigger.AfterDelay(SettleDelay, function()
		-- Veteran, then elite: the top rank.
		boris.GiveLevels(2, true)
		boris.Attack(building, true, true)

		WhenTeamSetsOut("elite-team", EliteTeamSize, function(planes)
			TestMap.Report("elite-team", #planes == EliteTeamSize,
				"the team that came has " .. #planes .. " planes, an elite team " .. EliteTeamSize)
		end)
	end)
end

-- The strike cases, one after another: every one after the recharge watch starts once the sky is clear again.
local function RunStrikeCases()
	RunCallsTeam(function(boris)
		RunOneTeamPerRecharge(boris, function()
			AfterSkyClears("boris-killed", RunBorisKilled, function()
				AfterSkyClears("boris-handed-over", RunBorisHandedOver, function()
					AfterSkyClears("plane-shot-down", RunPlaneShotDown, function()
						AfterSkyClears("target-destroyed", RunTargetDestroyed, function()
							AfterSkyClears("target-captured", RunTargetCaptured, function()
								AfterSkyClears("forced-neutral", RunForcedNeutral, function()
									AfterSkyClears("promoted-recharge", RunPromotedRecharge, function()
										AfterSkyClears("near-edge", RunNearEdge, function()
											AfterSkyClears("elite-team", RunEliteTeam)
										end)
									end)
								end)
							end)
						end)
					end)
				end)
			end)
		end)
	end)
end

WorldLoaded = function()
	TestMap.Start("boris", { "mind-control-immune", "arms-ifv", "calls-team", "one-team-per-recharge", "boris-killed",
		"boris-handed-over", "plane-shot-down", "target-destroyed", "target-captured", "forced-neutral",
		"promoted-recharge", "near-edge", "elite-team" })

	TestMap.Look(CallsTeamBuildingCell)

	RunMindControlImmune(function()
		RunArmsIFV(RunStrikeCases)
	end)
end
