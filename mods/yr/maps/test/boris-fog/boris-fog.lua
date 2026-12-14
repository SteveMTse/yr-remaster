--[[
   Regression test for Boris's air strike under fog (boris and his bpln jets). His designator beam, which does no
   damage, marks a building and calls a team of jets in at the map's edge; they fly at it, fire their missiles at it and
   leave. A strike called on an enemy's building, forced or not, may strike it only while it is an enemy's: if it
   passes to Boris's side before the planes fire, they must spare it and leave.

   The boris map plays that case in the open, where it cannot fail. There the planes' target is the building as it
   stood when Boris was ordered to mark it, and a change of hands voids a target taken before it, so the planes give it
   up whatever the strike's rule allows. Under fog their target is the building as Tester last saw it, which a change
   of hands leaves standing. Once the building is his own he sees it again, their target becomes the building itself,
   and only the strike's rule stops them from firing on it. So here Boris marks each building under fog. This map's
   rules turn fog on. A spotter of Tester's first shows him the building and is removed: only a building he has seen
   can be held as last seen. Then Boris, beyond his own sight of it, is ordered to attack it with force: without
   force, he would walk up until he saw it.

   It plays itself. Run
     tools/testmaps/run_test_map.py boris-fog
   which starts the game on this map and prints the "TEST boris-fog" lines of the lua log. The helpers it shares with
   boris are in yr|scripts/airstrike-test.lua. Each case places its own Boris and spotter, both Tester's, and its own
   power plant for him to mark, Enemy's until the case hands it to Tester:
     struck-under-fog          Boris marks the power plant under fog, and soon after his team sets out a second
                               spotter shows it to Tester: the planes strike it;
     captured-under-fog        the same, except that the power plant is handed to Tester instead of shown to him: the
                               planes spare it and leave, where planes that ignored the rule would fire on their own
                               side's building.
   The camera looks at the first case's power plant, so a run can also be watched.
]]

-- Where each case places its Boris, its spotter and the building he marks. Each building stands near the middle of the
-- map, so the team, which sets out from beyond the map's edge, is still far out when Tester sees the building again;
-- the two buildings stand far enough apart that nothing near one can see the other; each Boris stands eight cells from
-- his building along x, beyond his sight (four cells, by this map's rules) and within his beam's reach of ten
-- (yr|weapons/test-airstrike.yaml, which this map's map.yaml lists in its Weapons); each spotter stands on the cell
-- next to its building on Boris's side. Every cell is on the map.
StruckCells = { Boris = CPos.New(92, -28), Spotter = CPos.New(99, -28), Building = CPos.New(100, -28) }
CapturedCells = { Boris = CPos.New(106, -14), Spotter = CPos.New(113, -14), Building = CPos.New(114, -14) }

-- A removed spotter takes Tester's sight of the building at the end of its tick, and the building is shown as last seen
-- from the next; a second is far more than that.
FogDelay = DateTime.Seconds(1)

-- How long after the team sets out each case lets Tester see the building again: by a second spotter in
-- struck-under-fog, by handing it to him in captured-under-fog. The team is still far out by then. In
-- captured-under-fog nothing of Tester's may see the building any sooner: seen before it changed hands, it would be
-- the planes' target as itself, a target the change of hands voids as it does in the open. Boris has carried out or
-- dropped the order that shows whether Tester sees it well inside this.
ShowDelay = DateTime.Seconds(1)

-- A GI of Tester's on HoldFire, which shows Tester the building beside it until it is removed. Only a building Tester
-- has seen can be held as last seen, and one a script creates out of his sight he has not.
CreateSpotter = function(cell)
	local spotter = Actor.Create("e1", true, { Owner = Tester, Location = cell })
	spotter.Stance = "HoldFire"

	return spotter
end

-- One case's strike on a building Boris marks under fog. The spotter shows Tester the building; once SettleDelay has
-- passed, the strikes on it are recorded and the spotter is removed. FogDelay later, with the building under fog, Boris
-- is ordered to attack it with force, and marks it as last seen. Once his team has set out he is stopped, so he
-- marks nothing more, and is ordered to attack it again, without force and without moving: an order he can carry out
-- only on a building in view. Unless he has dropped it ShowDelay later, the case fails: dropped, it shows that Tester
-- still sees no more of the building than his last sight of it. No plane may have fired by then either; show then
-- gets the building and the strikes recorded on it.
MarkUnderFog = function(case, cells, show)
	local boris = CreateBoris(cells.Boris)
	local building = CreateBuilding(cells.Building)
	local spotter = CreateSpotter(cells.Spotter)

	Trigger.AfterDelay(SettleDelay, function()
		local strikes = RecordStrikes(building)
		spotter.Destroy()

		Trigger.AfterDelay(FogDelay, function()
			boris.Attack(building, true, true)

			WhenTeamSetsOut(case, TeamSize, function()
				boris.Stop()
				boris.Attack(building, false, false)

				Trigger.AfterDelay(ShowDelay, function()
					if not boris.IsIdle then
						TestMap.Report(case, false, "Tester could see the building before the case let him")
					elseif Struck(strikes) then
						TestMap.Report(case, false, "a plane fired before the case let Tester see the building")
					else
						show(building, strikes)
					end
				end)
			end)
		end)
	end)
end

-- The control for the case below, played alike except that where that case hands Tester the building, a second spotter
-- shows it to him. Either way the planes' target becomes the building itself, and here they must strike it: so the
-- sparing in captured-under-fog is the strike's rule at work, and not planes that give up a building once it comes into
-- view.
RunStruckUnderFog = function(onDone)
	MarkUnderFog("struck-under-fog", StruckCells, function(_, strikes)
		CreateSpotter(StruckCells.Spotter)

		TestMap.WaitFor("struck-under-fog", function() return Struck(strikes) end, StrikeTimeout, function()
			TestMap.Report("struck-under-fog", true, "the team struck a building Boris marked under fog, once in view")
			onDone()
		end, "the team never struck the building Boris marked under fog")
	end)
end

-- A strike called on an enemy's building because it was an enemy's must not fall on it once it is Tester's own. The
-- power plant is handed to Tester, a change of hands nothing of his sees happen; he then sees it as his own, the
-- planes' target becomes the building itself, and they must spare it. Planes that ignored the rule would strike their
-- own side's building. The last case, so no sky need be clear after it.
RunCapturedUnderFog = function()
	MarkUnderFog("captured-under-fog", CapturedCells, function(building, strikes)
		building.Owner = Tester

		WhenSkyClear("captured-under-fog", function()
			ReportSpared("captured-under-fog", strikes,
				"the planes spared a building their side captured after Boris marked it under fog")
		end)
	end)
end

WorldLoaded = function()
	TestMap.Start("boris-fog", { "struck-under-fog", "captured-under-fog" })

	TestMap.Look(StruckCells.Building)

	RunStruckUnderFog(function()
		AfterSkyClears("captured-under-fog", RunCapturedUnderFog)
	end)
end
