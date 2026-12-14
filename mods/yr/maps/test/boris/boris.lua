--[[
   Regression test for Boris's air strike (boris and his bpln jets): ordered to attack a building, he marks it with
   a designator beam that does no damage, and the mark calls a team of jets in at the map's edge; they fly at the
   building, fire their missiles at it until they have none left, then fly off the map and are gone. The team belongs
   to Boris's owner and keeps that owner whatever happens to him afterwards; he can call one team and must wait out a
   recharge before the next, one and the same for every rank he holds; a plane shot down does not stop the others,
   planes whose target is destroyed leave with the missiles they still hold, so do planes whose target, an enemy's
   when it was marked, is captured by their own side before they strike, and a mark forced on a building that isn't an
   enemy's brings a strike just the same. An elite Boris calls the team of an elite strike, which the strike
   maps' rules make bigger so the two can be told apart.

   It plays itself. Run
     tools/testmaps/run_test_map.py boris
   which starts the game on this map and prints the "TEST boris" lines of the lua log. The helpers it shares with
   boris-fog, which plays the cases only fog can show, are in yr|scripts/airstrike-test.lua.
   Each case places its own Boris, Tester's, and its own power plant for him to mark; every one is Enemy's save the
   forced-neutral case's, which is Neutral's. The strike maps' rules give every power plant 10000 hit points, far more
   than a strike takes, so none falls unless a case destroys it:
     calls-team            an attack order on a power plant eight cells away marks it and a team of three jets sets
                           out from beyond the map's edge, all of them Tester's; one of their missiles damages the
                           building;
     one-team-per-recharge the same order left standing for a minute afterwards: no second team comes before the
                           recharge has run out;
     boris-killed          Boris killed once his team has set out: the team still strikes the building, and every
                           plane alive is still Tester's;
     boris-controlled      Boris handed to Enemy, as a mind controller would hand him over: the team already called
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
   again, so Planes() never mixes two teams. Each case's Boris is stopped, killed or left without a target once his
   team has set out: a forced order left standing brings a new team each time his recharge runs out, in a later case.
   The camera looks at the first case's power plant, so a run can also be watched.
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
ControlledBorisCell = CPos.New(60, 40)
ControlledBuildingCell = CPos.New(68, 40)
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

-- The planes an elite Boris calls: the elite strike's SquadSize in yr|rules/test-airstrike.yaml, bigger than a
-- rookie's so that the two can be told apart.
EliteTeamSize = 5

-- Half of the two-minute recharge in the strike maps' rules: long enough to see the first team fire and leave, and
-- short enough that the recharge can't run out while it is watched.
RechargeWatch = DateTime.Seconds(60)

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

-- The same, but a mind controller takes Boris instead of killing him: the planes already called keep the owner they
-- were raised under, and only a plane that changes hands would say otherwise. The handover takes effect at the end of
-- the tick and gives him the stance Enemy's units start with, which attacks anything in range, so a tick later he is
-- held and stopped: he neither marks the building, now his own side's, again nor hunts the next cases' Borises.
RunBorisControlled = function(onDone)
	local boris = CreateBoris(ControlledBorisCell)
	local building = CreateBuilding(ControlledBuildingCell)

	Trigger.AfterDelay(SettleDelay, function()
		local strikes = RecordStrikes(building)
		boris.Attack(building, true, true)

		WhenTeamSetsOut("boris-controlled", TeamSize, function()
			boris.Owner = Enemy
			Trigger.AfterDelay(1, function()
				boris.Stance = "HoldFire"
				boris.Stop()
			end)

			TestMap.WaitFor("boris-controlled", function() return Struck(strikes) end, StrikeTimeout, function()
				if ForeignPlane(Planes()) then
					TestMap.Report("boris-controlled", false, "a bpln changed hands with Boris under Enemy")
					return
				end

				TestMap.Report("boris-controlled", true, "the team kept its owner")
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

WorldLoaded = function()
	TestMap.Start("boris", { "calls-team", "one-team-per-recharge", "boris-killed", "boris-controlled",
		"plane-shot-down", "target-destroyed", "target-captured", "forced-neutral", "promoted-recharge", "near-edge",
		"elite-team" })

	TestMap.Look(CallsTeamBuildingCell)

	RunCallsTeam(function(boris)
		RunOneTeamPerRecharge(boris, function()
			AfterSkyClears("boris-killed", RunBorisKilled, function()
				AfterSkyClears("boris-controlled", RunBorisControlled, function()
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
