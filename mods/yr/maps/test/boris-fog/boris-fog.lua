--[[
   Regression test for Boris's air strike under fog (boris and his bpln jets). His designator beam, which does no
   damage, marks a building and calls a team of jets in at the map's edge; they fly at it, fire their missiles at it and
   leave. A strike called on an enemy's building, forced or not, may strike it only while it is an enemy's: if it
   passes to Boris's side before the planes fire, they must spare it and leave.

   The boris map plays that case in the open, where it cannot fail: the planes record their target on the tick after
   they enter the map and not again while they fly in, and an order on a building in view loses its target when the
   building changes hands, so they give it up whatever the strike's rule allows. A building under fog is recorded as
   last seen instead, a record that outlasts a change of hands: planes that hold one fly on to it, and only the strike's
   rule stops them from firing on it once it is their own side's. So here Boris marks each building under fog. This
   map's rules turn fog on. A spotter of Tester's first shows him the building and is removed: only a building he has
   seen can be held as last seen. Then Boris, beyond his own sight of it, is ordered to attack it with force, the only
   way a unit fires at a building it cannot see.

   It plays itself. Run
     tools/testmaps/run_test_map.py boris-fog
   which starts the game on this map and prints the "TEST boris-fog" lines of the lua log. The helpers it shares with
   boris are in yr|scripts/airstrike-test.lua. Each case places its own Boris and spotter, both Tester's, and its own
   power plant for him to mark, Enemy's until the case hands it to Tester:
     struck-under-fog          Boris marks the power plant under fog and his team strikes it, which shows that planes
                               do strike a building they hold as last seen;
     captured-under-fog        the same, except that one second after the team enters the map the power plant is
                               handed to Tester, as an engineer's capture would hand it over: the planes spare it
                               and leave.
                               Planes that ignored the rule would fire on their own side's building.
   The camera looks at the first case's power plant, so a run can also be watched.
]]

-- Where each case places its Boris, its spotter and the building he marks. Each building stands near the middle of the
-- map, so the team, which enters at the map's edge, is still far out when the building changes hands; the two buildings
-- stand far enough apart that nothing near one can see the other; each Boris stands eight cells west of his building,
-- beyond his sight (four cells, by this map's rules) and within his beam's reach of ten
-- (yr|weapons/test-airstrike.yaml, which this map's map.yaml lists in its Weapons); each spotter stands on the cell
-- west of its building. Every cell is on the map.
StruckCells = { Boris = CPos.New(92, -28), Spotter = CPos.New(99, -28), Building = CPos.New(100, -28) }
CapturedCells = { Boris = CPos.New(106, -14), Spotter = CPos.New(113, -14), Building = CPos.New(114, -14) }

-- A removed spotter takes Tester's sight of the building at the end of its tick, and the building is shown as last seen
-- from the next; a second is far more than that.
FogDelay = DateTime.Seconds(1)

-- The planes record the building as last seen on their first tick, and a second after entering the map they are still
-- far out: the building changes hands after they have recorded it and before they could fire.
CaptureDelay = DateTime.Seconds(1)

-- A GI of Tester's on HoldFire, which shows Tester the building beside it until it is removed. Only a building Tester
-- has seen can be held as last seen, and one a script creates out of his sight he has not.
CreateSpotter = function(cell)
	local spotter = Actor.Create("e1", true, { Owner = Tester, Location = cell })
	spotter.Stance = "HoldFire"

	return spotter
end

-- One case's strike on a building Boris marks under fog. The spotter shows Tester the building; once SettleDelay has
-- passed, the strikes on it are recorded and the spotter is removed. FogDelay later, with the building under fog, Boris
-- is ordered to attack it with force, and marks it as last seen. Once his team has entered the map he is stopped, so he
-- marks nothing more, and onArrived gets the building and the strikes recorded on it.
MarkUnderFog = function(case, cells, onArrived)
	local boris = CreateBoris(cells.Boris)
	local building = CreateBuilding(cells.Building)
	local spotter = CreateSpotter(cells.Spotter)

	Trigger.AfterDelay(SettleDelay, function()
		local strikes = RecordStrikes(building)
		spotter.Destroy()

		Trigger.AfterDelay(FogDelay, function()
			boris.Attack(building, true, true)

			WhenTeamArrives(case, TeamSize, function()
				boris.Stop()
				onArrived(building, strikes)
			end)
		end)
	end)
end

-- The control for the case below: the team strikes a building Boris marked under fog, which shows that planes do strike
-- a building they hold as last seen, so that the sparing in captured-under-fog is the strike's rule at work.
RunStruckUnderFog = function(onDone)
	MarkUnderFog("struck-under-fog", StruckCells, function(_, strikes)
		TestMap.WaitFor("struck-under-fog", function() return Struck(strikes) end, StrikeTimeout, function()
			TestMap.Report("struck-under-fog", true, "the team struck a building Boris marked under fog")
			onDone()
		end, "the team never struck the building Boris marked under fog")
	end)
end

-- A strike called on an enemy's building because it was an enemy's must not fall on it once it is Tester's own. The
-- planes hold the power plant as last seen, a record its change of hands does not end: CaptureDelay after they enter
-- the map it is handed to Tester, as an engineer's capture would hand it over, and they must spare it. Planes that
-- ignored the rule would strike their own side's building. The last case, so no sky need be clear after it.
RunCapturedUnderFog = function()
	MarkUnderFog("captured-under-fog", CapturedCells, function(building, strikes)
		Trigger.AfterDelay(CaptureDelay, function()
			if Struck(strikes) then
				TestMap.Report("captured-under-fog", false, "a plane fired before the building changed hands")
				return
			end

			building.Owner = Tester

			WhenSkyClear("captured-under-fog", function()
				TestMap.Report("captured-under-fog", not Struck(strikes),
					"the planes spared a building their side captured after Boris marked it under fog")
			end)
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
