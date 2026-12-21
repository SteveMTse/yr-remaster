--[[
   Regression test for the gattlings: the gattling tank, the gattling cannon, and a gattling of the map's own whose four
   stages fire weapons that tell them apart. A gattling's rate rises in each tick in which it aims at a target in reach
   and falls in each tick in which it doesn't, and each stage it reaches fires a weapon of its own.

   It plays itself. Run
     tools/testmaps/run_test_map.py gattling
   which starts the game on this map and prints the "TEST gattling" lines of the lua log.
   Tester owns the gattlings and Enemy their targets; each case places its own actors in a lane of its own, but for the
   cannon, its power plant and the war factory, which the map places, as a building a script creates plays its build-up
   first. Every unit holds its fire, so a case's units fire only when it orders them to. The cases:
     tank-trained            the Yuri war factory trains a gattling tank;
     tank-spins-up           a gattling tank firing at a tank reaches its second stage, and its first again once the
                             tank is gone;
     tank-fires-at-aircraft  it fires at an airship too;
     spins-up                the map's gattling, firing at a tank, reaches each stage fifteen ticks after the last;
     fires-faster            its first hit is its first stage's, and at the top every hit is the top stage's, five
                             ticks after the last;
     spins-down              the tank gone, its stage falls one at a time, ten ticks apart;
     switches-targets        sent at an airship in its third stage, it never falls below the third and reaches the top;
     fires-at-aircraft       one firing only at an airship spins up as one firing at a tank does;
     out-of-range            sent at its top stage at a tank twelve cells off, it is back in its first stage before it
                             is in reach, and its first hit there is its first stage's;
     promoted-mid-fire       promoted to elite as it reaches its second stage, it is at once in its third, and at the
                             top within a few ticks;
     controlled-mid-fire     taken by an enemy's controller at the top, it is still at the top when taken, stops
                             firing, and falls to its first stage;
     held-keeps-rate         held by a chrono legionnaire's beam at the top, it doesn't fire and stays at the top for
                             the whole hold, and fires its top stage's weapon again once let go;
     spins-down-aboard       gone aboard a transport at the top, its target still in reach of the place, it falls to its
                             first stage;
     cannon-fires-at-both    the cannon, firing at a tank, reaches its second stage, and fires at an airship too;
     cannon-low-power        its power plant destroyed, it stops firing and falls back to its first stage.
   Each case runs after the last and its verdict starts the next, so a failed case stops the later ones. The camera
   looks at each case's lane as it starts, so a run can also be watched.

   The map's rules fix every number a case counts on: the map's gattling's stages, rates and weapons, the gattling
   tank's and the cannon's stages and rates, every target's strength, the power here, the room aboard the transport, and
   the reach and reload of the legionnaire's beam and of the controller's weapon.
]]

-- The cannon, its power plant and the war factory, which the map places: see above.
-- luacheck: read globals CannonPlant Factory
-- The script sets the cannon's stance.
-- luacheck: globals Cannon

Tester = Player.GetPlayer("Tester")
Enemy = Player.GetPlayer("Enemy")

-- What one case leaves for the next: the gattling tank tank-spins-up creates and tank-fires-at-aircraft fires; the
-- gattling spins-up creates, its target and the hits it lands there, which fires-faster and spins-down go on with, and
-- the tick it reached its top stage; and the cannon's target and hits, which cannon-low-power fires on again.
GattlingTank = nil
SpinGattling = nil
SpinTarget = nil
SpinHits = nil
SpinTopTick = nil
CannonTarget = nil
CannonHits = nil

-- Where each case's gattling stands. A cell is on this isometric map only where its x is above its y. Every lane is
-- two dozen cells from the next, beyond the reach of every weapon here.
SpinLane = CPos.New(16, 6)              -- spins-up, fires-faster and spins-down share this gattling and its target
SwitchLane = CPos.New(40, 6)
AircraftLane = CPos.New(64, 6)
PromotedLane = CPos.New(88, 6)
ControlledLane = CPos.New(112, 6)
OutOfRangeLane = CPos.New(30, 24)
HeldLane = CPos.New(60, 24)
AboardLane = CPos.New(40, -18)
TankLane = CPos.New(84, 24)             -- tank-spins-up and tank-fires-at-aircraft share this tank

-- Where a gattling's targets and foes stand, from its lane. The map's gattling's ground weapons reach five cells and
-- its air weapons eight; reach counts across the ground, whatever the height.
TargetOffset = CVec.New(4, 0)           -- a tank in reach of the ground weapons
AirshipOffset = CVec.New(5, 3)          -- an airship beyond them, in reach of the air weapons
FarOffset = CVec.New(12, 0)             -- out-of-range's far tank: beyond every weapon
ControllerOffset = CVec.New(0, 4)       -- inside the five cells of the controller's weapon
LegionnaireOffset = CVec.New(-4, 0)     -- west, facing east at the gattling: inside the six cells of its beam
TransportOffset = CVec.New(2, 2)        -- spins-down-aboard's: beside it the tank at TargetOffset is still in reach

-- The gattling tank's and the cannon's targets, well inside their weapons' reach, whatever the rules import gives them.
TankTargetOffset = CVec.New(3, 0)
TankAirshipOffset = CVec.New(0, 4)
CannonTargetOffset = CVec.New(4, 0)
CannonAirshipOffset = CVec.New(2, -4)

-- The map's gattling's stages end at 30, 60, 90 and 120, and its rate rises by 2 in a tick of aim: a stage every
-- fifteen ticks. It falls by 3 in a tick without: from the top, it drops below 90 eleven ticks after its aim ends, and
-- a stage further every ten ticks after that.
TopStage = 4

-- switches-targets turns its gattling on an airship in its third stage, one short of the top.
SwitchStage = 3
StageTicks = 15
FallTicks = 10

-- Polls look every tick, and an order takes hold a tick after the script gives it, so a count of ticks may be one off.
TickSlack = 1

-- switches-targets switches five ticks into its gattling's third stage, its rate then ten above the stage's end, so
-- that the tick or two its new order takes to hold can't take it below.
SwitchDelay = 5

-- Each stage's weapons deal as much as the stage's number, so a hit names the stage that fired it; the top stage's
-- weapons fire every five ticks. fires-faster looks at this many of the top stage's hits.
FirstDamage = 1
TopDamage = 4
TopReload = 5
TopHits = 6

-- Elite, the map's gattling's stages end at 15, 30, 45 and 60: promoted as its rate reaches 30, it is at once in its
-- third stage, and its rate reaches 45 within eight ticks of aim.
PromotedStage = 3
PromotedTopTicks = 10

-- The gattling tank's and the cannon's second stage, which their rates reach after ten ticks of aim here and leave
-- seven ticks after their aim ends.
SecondStage = 2

-- Actors a script creates join the world only at the end of the tick, so a case gives its first order a second after
-- it places them.
SettleDelay = DateTime.Seconds(1)

-- The map's gattling reaches its top in 45 ticks of aim, and falls from it to its first stage in 31 ticks without; a
-- gattling tank or the cannon reaches its second stage in 10 ticks. Polls that look every tick count these in ticks.
RiseTimeout = DateTime.Seconds(5)
FallTimeout = DateTime.Seconds(5)

-- How long a case waits for a hit it is sure to see: a weapon in reach fires within a second of its order.
HitTimeout = DateTime.Seconds(10)

-- out-of-range's gattling drives the seven cells into reach of its far target at 40 a tick, in about 180 ticks.
DriveTimeout = DateTime.Seconds(30)

-- The controller's weapon, four cells from the gattling, takes it within a few seconds of its order.
TakeTimeout = DateTime.Seconds(10)

-- spins-down-aboard's gattling is a cell from its transport's side, and aboard within a few seconds.
BoardTimeout = DateTime.Seconds(15)

-- A legionnaire four cells from its target, facing it, fires within a second of its order, and holds it while it goes
-- on firing. held-keeps-rate watches the held gattling for the next three seconds, and looks for its next hit for two
-- once the legionnaire is gone.
OrderDelay = DateTime.Seconds(1)
HoldWatch = DateTime.Seconds(3)
ReleaseWatch = DateTime.Seconds(2)

-- The cannon's power falls low within a tick or two of its plant's death, and a hit already on its way may still land.
-- cannon-low-power then watches for three seconds that no hit lands.
LowPowerGrace = DateTime.Seconds(1)
LowPowerWatch = DateTime.Seconds(3)

-- Enough for tank-trained's tank, whatever the rules import makes it cost.
StartingCash = 50000

-- The gattling's stage changes, from the stage it is in when called, each { Tick = <game tick>, Stage = <stage> } in
-- the order they came. Calls onDone with them once isDone(stage) holds, looking every tick; once limit ticks have gone
-- by without that, it calls onLimit with them instead.
WatchStages = function(gattling, limit, isDone, onDone, onLimit)
	local changes = { { Tick = DateTime.GameTime, Stage = gattling.GattlingStage } }
	TestMap.Poll(1, limit, function()
		local stage = gattling.GattlingStage
		if stage ~= changes[#changes].Stage then
			changes[#changes + 1] = { Tick = DateTime.GameTime, Stage = stage }
		end

		return isDone(stage)
	end, function() onDone(changes) end, function() onLimit(changes) end)
end

-- The stage changes as text for a verdict: each stage with the tick it began on, counted from the first.
DescribeStages = function(changes)
	local parts = { }
	for i, change in ipairs(changes) do
		parts[i] = change.Stage .. "@" .. (change.Tick - changes[1].Tick)
	end

	return table.concat(parts, " ")
end

-- Calls onReached with the stage changes once the gattling is in the stage, and fails the case if it isn't within
-- limit ticks.
WhenStage = function(case, gattling, stage, limit, onReached)
	WatchStages(gattling, limit, function(current) return current == stage end, onReached, function(changes)
		TestMap.Report(case, false, "it never reached stage " .. stage .. ": " .. DescribeStages(changes))
	end)
end

-- Why the stage changes don't go one stage at a time to the stage last, each gap ticks after the one before, or nil if
-- they do. The first change is left out of the timing, as it hangs on when the gattling began or stopped aiming.
StepProblem = function(changes, last, gap)
	if changes[#changes].Stage ~= last then
		return "it ended in stage " .. changes[#changes].Stage .. ": " .. DescribeStages(changes)
	end

	local step = 1
	if last < changes[1].Stage then
		step = -1
	end

	for i = 2, #changes do
		if changes[i].Stage ~= changes[i - 1].Stage + step then
			return "it skipped a stage: " .. DescribeStages(changes)
		end

		if i > 2 and math.abs(changes[i].Tick - changes[i - 1].Tick - gap) > TickSlack then
			return "its stages were not " .. gap .. " ticks apart: " .. DescribeStages(changes)
		end
	end

	return nil
end

-- The hits as text for a verdict: each hit's damage with the tick it landed on, counted from since.
DescribeHits = function(hits, since)
	local parts = { }
	for i, hit in ipairs(hits) do
		parts[i] = hit.Damage .. "@" .. (hit.Tick - since)
	end

	return table.concat(parts, " ")
end

-- Why the last count hits don't each deal damage, gap ticks after the one before, or nil if they do.
HitRunProblem = function(hits, count, damage, gap)
	if #hits < count then
		return "only " .. #hits .. " hits landed"
	end

	for i = #hits - count + 1, #hits do
		if hits[i].Damage ~= damage then
			return "a hit dealt " .. hits[i].Damage .. ", not " .. damage
		end

		if i > #hits - count + 1 and math.abs(hits[i].Tick - hits[i - 1].Tick - gap) > TickSlack then
			return "hits came " .. (hits[i].Tick - hits[i - 1].Tick) .. " ticks apart, not " .. gap
		end
	end

	return nil
end

-- The number of hits that dealt damage.
CountDealing = function(hits, damage)
	local count = 0
	for _, hit in ipairs(hits) do
		if hit.Damage == damage then
			count = count + 1
		end
	end

	return count
end

-- An airship of Enemy's hovering at its cruising height over the cell, holding its fire.
CreateAirship = function(cell)
	local above = Map.CenterOfCell(cell) + WVec.New(0, 0, Actor.CruiseAltitude("zep"))
	local airship = Actor.Create("zep", true, { Owner = Enemy, CenterPosition = above, Facing = Angle.West })
	airship.Stance = "HoldFire"

	return airship
end

-- The Yuri side's war factory trains a gattling tank.
RunTankTrained = function(onDone)
	local case = "tank-trained"
	TestMap.Look(Factory.Location)
	TestMap.Train(Tester, "ytnk", case, function(tank)
		tank.Destroy()
		TestMap.Report(case, true, "the Yuri war factory trained one")
		onDone()
	end)
end

-- A gattling tank firing at a vehicle reaches its second stage, and falls back to its first once the vehicle dies.
RunTankSpinsUp = function(onDone)
	local case = "tank-spins-up"
	TestMap.Look(TankLane)
	GattlingTank = CreateHoldingFire("ytnk", Tester, TankLane)
	local target = CreateHoldingFire("htnk", Enemy, TankLane + TankTargetOffset)
	local hits = RecordHits(target, GattlingTank)
	Trigger.AfterDelay(SettleDelay, function()
		GattlingTank.Attack(target, false, true)
		WhenStage(case, GattlingTank, SecondStage, RiseTimeout, function(rising)
			target.Kill()
			WhenStage(case, GattlingTank, 1, FallTimeout, function(falling)
				if #hits == 0 then
					TestMap.Report(case, false, "it reached its second stage without a hit")
					return
				end

				TestMap.Report(case, true, "rising " .. DescribeStages(rising) ..
					", falling " .. DescribeStages(falling))
				onDone()
			end)
		end)
	end)
end

-- A gattling tank hits an airship.
RunTankFiresAtAircraft = function(onDone)
	local case = "tank-fires-at-aircraft"
	TestMap.Look(TankLane)
	local airship = CreateAirship(TankLane + TankAirshipOffset)
	local hits = RecordHits(airship, GattlingTank)
	Trigger.AfterDelay(SettleDelay, function()
		GattlingTank.Attack(airship, false, true)
		TestMap.WaitFor(case, function()
			return #hits > 0
		end, HitTimeout, function()
			airship.Destroy()
			GattlingTank.Destroy()
			-- The tank's weapons are the import's, so the verdict doesn't print their damage.
			TestMap.Report(case, true, "it hit the airship")
			onDone()
		end, "it never hit the airship")
	end)
end

-- A gattling firing at a vehicle steps up one stage at a time, StageTicks apart, to its top stage.
RunSpinsUp = function(onDone)
	local case = "spins-up"
	TestMap.Look(SpinLane)
	SpinGattling = CreateHoldingFire("gattest", Tester, SpinLane)
	SpinTarget = CreateHoldingFire("htnk", Enemy, SpinLane + TargetOffset)
	SpinHits = RecordHits(SpinTarget, SpinGattling)
	Trigger.AfterDelay(SettleDelay, function()
		SpinGattling.Attack(SpinTarget, false, true)
		WhenStage(case, SpinGattling, TopStage, RiseTimeout, function(changes)
			local problem = StepProblem(changes, TopStage, StageTicks)
			if problem then
				TestMap.Report(case, false, problem)
				return
			end

			SpinTopTick = changes[#changes].Tick
			TestMap.Report(case, true, "stages " .. DescribeStages(changes))
			onDone()
		end)
	end)
end

-- The gattling's first hit is its first stage's, and at its top stage it fires the top stage's weapon, TopReload
-- ticks apart.
RunFiresFaster = function(onDone)
	local case = "fires-faster"
	TestMap.Look(SpinLane)
	TestMap.WaitFor(case, function()
		local count = 0
		for _, hit in ipairs(SpinHits) do
			if hit.Tick > SpinTopTick + TopReload then
				count = count + 1
			end
		end
		return count >= TopHits
	end, HitTimeout, function()
		if SpinHits[1].Damage ~= FirstDamage then
			TestMap.Report(case, false, "its first hit dealt " .. SpinHits[1].Damage)
			return
		end

		local problem = HitRunProblem(SpinHits, TopHits, TopDamage, TopReload)
		if problem then
			TestMap.Report(case, false, problem .. ": " .. DescribeHits(SpinHits, SpinHits[1].Tick))
			return
		end

		TestMap.Report(case, true, "hits " .. DescribeHits(SpinHits, SpinHits[1].Tick))
		onDone()
	end, "its top stage landed too few hits")
end

-- Once its target dies, the gattling steps down one stage at a time, FallTicks apart, to its first.
RunSpinsDown = function(onDone)
	local case = "spins-down"
	TestMap.Look(SpinLane)
	SpinTarget.Kill()
	WhenStage(case, SpinGattling, 1, FallTimeout, function(changes)
		local problem = StepProblem(changes, 1, FallTicks)

		if problem then
			TestMap.Report(case, false, problem)
			return
		end

		TestMap.Report(case, true, "stages " .. DescribeStages(changes))
		onDone()
	end)
end

-- A gattling switched from a vehicle to an airship in its third stage goes on rising, to its top stage's weapon.
RunSwitchesTargets = function(onDone)
	local case = "switches-targets"
	TestMap.Look(SwitchLane)
	local gattling = CreateHoldingFire("gattest", Tester, SwitchLane)
	local tank = CreateHoldingFire("htnk", Enemy, SwitchLane + TargetOffset)
	local airship = CreateAirship(SwitchLane + AirshipOffset)
	local airHits = RecordHits(airship, gattling)

	Trigger.AfterDelay(SettleDelay, function()
		gattling.Attack(tank, false, true)
		WhenStage(case, gattling, SwitchStage, RiseTimeout, function()
			Trigger.AfterDelay(SwitchDelay, function()
				gattling.Stop()
				gattling.Attack(airship, false, true)
				WatchStages(gattling, RiseTimeout, function(stage)
					return stage < SwitchStage or CountDealing(airHits, TopDamage) > 0
				end, function(changes)
					if changes[#changes].Stage < SwitchStage then
						TestMap.Report(case, false, "it fell from its third stage as it switched: "
							.. DescribeStages(changes))
						return
					end

					airship.Destroy()
					TestMap.Report(case, true, "it went on to the top on the airship: " .. DescribeStages(changes))
					onDone()
				end, function(changes)
					TestMap.Report(case, false, "its top stage never hit the airship: " .. DescribeStages(changes))
				end)
			end)
		end)
	end)
end

-- A gattling firing at an airship steps up to its top stage, its first hit its first stage's and later ones its
-- top stage's.
RunFiresAtAircraft = function(onDone)
	local case = "fires-at-aircraft"
	TestMap.Look(AircraftLane)
	local gattling = CreateHoldingFire("gattest", Tester, AircraftLane)
	local airship = CreateAirship(AircraftLane + AirshipOffset)
	local hits = RecordHits(airship, gattling)

	Trigger.AfterDelay(SettleDelay, function()
		gattling.Attack(airship, false, true)
		WhenStage(case, gattling, TopStage, RiseTimeout, function(changes)
			local problem = StepProblem(changes, TopStage, StageTicks)

			if problem then
				TestMap.Report(case, false, problem)
				return
			end

			TestMap.WaitFor(case, function()
				return CountDealing(hits, TopDamage) > 0
			end, HitTimeout, function()
				if hits[1].Damage ~= FirstDamage then
					TestMap.Report(case, false, "its first hit dealt " .. hits[1].Damage)
					return
				end

				airship.Destroy()
				TestMap.Report(case, true, "stages " .. DescribeStages(changes) .. ", hits "
					.. DescribeHits(hits, hits[1].Tick))
				onDone()
			end, "its top stage never hit the airship")
		end)
	end)
end

-- A gattling sent after a tank beyond its range falls to its first stage on the way, and hits with its first
-- stage's weapon.
RunOutOfRange = function(onDone)
	local case = "out-of-range"
	TestMap.Look(OutOfRangeLane)
	local gattling = CreateHoldingFire("gattest", Tester, OutOfRangeLane)
	local near = CreateHoldingFire("htnk", Enemy, OutOfRangeLane + TargetOffset)
	local far = CreateHoldingFire("htnk", Enemy, OutOfRangeLane + FarOffset)
	local farHits = RecordHits(far, gattling)

	Trigger.AfterDelay(SettleDelay, function()
		gattling.Attack(near, false, true)
		WhenStage(case, gattling, TopStage, RiseTimeout, function()
			near.Kill()
			gattling.Stop()
			gattling.Attack(far, true, true)
			local lowest = TopStage

			TestMap.Poll(1, DriveTimeout, function()
				lowest = math.min(lowest, gattling.GattlingStage)
				return #farHits > 0
			end, function()
				if lowest ~= 1 then
					TestMap.Report(case, false, "on its way it fell no lower than stage " .. lowest)
					return
				end

				if farHits[1].Damage ~= FirstDamage then
					TestMap.Report(case, false, "its first hit on the far tank dealt " .. farHits[1].Damage)
					return
				end

				TestMap.Report(case, true, "it fell to its first stage on its way, and its first hit dealt "
					.. FirstDamage)
				onDone()
			end, function()
				TestMap.Report(case, false, "it never hit the far tank")
			end)
		end)
	end)
end

-- A gattling promoted to elite as it reaches its second stage keeps its rate and takes the elite stage ends at once.
RunPromotedMidFire = function(onDone)
	local case = "promoted-mid-fire"
	TestMap.Look(PromotedLane)

	local gattling = CreateHoldingFire("gattest", Tester, PromotedLane)
	local tank = CreateHoldingFire("htnk", Enemy, PromotedLane + TargetOffset)

	Trigger.AfterDelay(SettleDelay, function()
		gattling.Attack(tank, false, true)
		WhenStage(case, gattling, 2, RiseTimeout, function()
			gattling.GiveLevels(2, true)
			local promoted = gattling.GattlingStage
			if promoted ~= PromotedStage then
				TestMap.Report(case, false, "promoted, it went to stage " .. promoted)
				return
			end

			WatchStages(gattling, PromotedTopTicks, function(stage)
				return stage == TopStage
			end, function(changes)
				TestMap.Report(case, true, "promoted in its second stage, it went on: " .. DescribeStages(changes))
				onDone()
			end, function(changes)
				TestMap.Report(case, false, "promoted, it was slow to reach the top: " .. DescribeStages(changes))
			end)
		end)
	end)
end

-- A gattling an enemy's controller takes at the top keeps its rate when taken, then stops firing and falls.
RunControlledMidFire = function(onDone)
	local case = "controlled-mid-fire"
	TestMap.Look(ControlledLane)

	local gattling = CreateHoldingFire("gattest", Tester, ControlledLane)
	local tank = CreateHoldingFire("htnk", Enemy, ControlledLane + TargetOffset)
	local controller = CreateHoldingFire("gattling.controller", Enemy, ControlledLane + ControllerOffset)
	local hits = RecordHits(tank, gattling)

	Trigger.AfterDelay(SettleDelay, function()
		gattling.Attack(tank, false, false)
		WhenStage(case, gattling, TopStage, RiseTimeout, function()
			controller.Attack(gattling, true, true)
			TestMap.Poll(1, TakeTimeout, function()
				return gattling.Owner == Enemy
			end, function()
				local taken = gattling.GattlingStage
				local takenHits = #hits
				if taken ~= TopStage then
					TestMap.Report(case, false, "taken, it was in stage " .. taken)
					return
				end

				WhenStage(case, gattling, 1, FallTimeout, function(changes)
					if #hits > takenHits then
						TestMap.Report(case, false, "it went on firing at the tank once taken")
						return
					end

					TestMap.Report(case, true, "taken at the top, it stopped firing and fell: "
						.. DescribeStages(changes))
					onDone()
				end)
			end, function()
				TestMap.Report(case, false, "the controller never took it")
			end)
		end)
	end)
end

-- A gattling held by an enemy beam neither fires nor falls, and fires its top stage's weapon once let go.
RunHeldKeepsRate = function(onDone)
	local case = "held-keeps-rate"
	TestMap.Look(HeldLane)

	local gattling = CreateHoldingFire("gattest", Tester, HeldLane)
	local tank = CreateHoldingFire("htnk", Enemy, HeldLane + TargetOffset)
	local legionnaire = CreateHoldingFire("cleg", Enemy, HeldLane + LegionnaireOffset)
	local hits = RecordHits(tank, gattling)

	Trigger.AfterDelay(SettleDelay, function()
		gattling.Attack(tank, false, true)
		WhenStage(case, gattling, TopStage, RiseTimeout, function()
			legionnaire.Attack(gattling, true, true)
			Trigger.AfterDelay(OrderDelay, function()
				local heldHits = #hits
				WatchStages(gattling, HoldWatch, function(stage)
					return stage ~= TopStage or #hits > heldHits
				end, function(changes)
					if #hits > heldHits then
						TestMap.Report(case, false, "it fired while held")
						return
					end

					TestMap.Report(case, false, "held, its stage fell: " .. DescribeStages(changes))
				end, function()
					legionnaire.Kill()
					local releasedHits = #hits
					TestMap.Poll(1, ReleaseWatch, function()
						return #hits > releasedHits
					end, function()
						if hits[#hits].Damage ~= TopDamage then
							TestMap.Report(case, false, "let go, its first hit dealt " .. hits[#hits].Damage)
							return
						end

						TestMap.Report(case, true,
							"held, it neither fired nor fell, and once let go it fired its top stage's weapon")
						onDone()
					end, function()
						TestMap.Report(case, false, "it never fired once let go")
					end)
				end)
			end)
		end)
	end)
end

-- A gattling that goes on aiming at its tank all the way to its transport is at the top as it goes aboard, and there it
-- falls to its first stage, though the tank is still in reach of where it left the field.
RunSpinsDownAboard = function(onDone)
	local case = "spins-down-aboard"
	TestMap.Look(AboardLane)

	local gattling = CreateHoldingFire("gattest", Tester, AboardLane)
	local tank = CreateHoldingFire("htnk", Enemy, AboardLane + TargetOffset)
	local transport = Actor.Create("lcrf", true, { Owner = Tester, Location = AboardLane + TransportOffset })

	Trigger.AfterDelay(SettleDelay, function()
		gattling.Attack(tank, false, true)
		WhenStage(case, gattling, TopStage, RiseTimeout, function()
			local order = gattling.ClickOn(transport)
			if order ~= "EnterTransport" then
				TestMap.Report(case, false, "a click on the transport gave " .. tostring(order))
				return
			end

			TestMap.Poll(1, BoardTimeout, function() return not gattling.IsInWorld end, function()
				if gattling.GattlingStage ~= TopStage then
					TestMap.Report(case, false, "it fell on its way to the transport, which shows nothing")
					return
				end

				WhenStage(case, gattling, 1, FallTimeout, function(changes)
					TestMap.Report(case, true, "aboard a transport it fell: " .. DescribeStages(changes))
					onDone()
				end)
			end, function() TestMap.Report(case, false, "it never went aboard the transport") end)
		end)
	end)
end

-- The gattling cannon reaches its second stage firing at a vehicle, and hits an airship.
RunCannonFiresAtBoth = function(onDone)
	local case = "cannon-fires-at-both"
	TestMap.Look(Cannon.Location)
	CannonTarget = CreateHoldingFire("htnk", Enemy, Cannon.Location + CannonTargetOffset)
	CannonHits = RecordHits(CannonTarget, Cannon)
	local airship = CreateAirship(Cannon.Location + CannonAirshipOffset)
	local airHits = RecordHits(airship, Cannon)

	Trigger.AfterDelay(SettleDelay, function()
		Cannon.Attack(CannonTarget, false, true)
		WhenStage(case, Cannon, SecondStage, RiseTimeout, function(changes)
			if #CannonHits == 0 then
				TestMap.Report(case, false, "it reached its second stage without a hit")
				return
			end

			Cannon.Stop()
			Cannon.Attack(airship, false, true)
			TestMap.WaitFor(case, function()
				return #airHits > 0
			end, HitTimeout, function()
				airship.Destroy()
				TestMap.Report(case, true, "stages " .. DescribeStages(changes) .. ", and it hit the airship")
				onDone()
			end, "it never hit the airship")
		end)
	end)
end

-- A gattling cannon whose plant is destroyed stops firing, and its rate falls back to its first stage.
RunCannonLowPower = function(onDone)
	local case = "cannon-low-power"
	TestMap.Look(Cannon.Location)
	Cannon.Stop()
	Cannon.Attack(CannonTarget, false, true)
	WhenStage(case, Cannon, SecondStage, RiseTimeout, function()
		CannonPlant.Kill()
		WhenStage(case, Cannon, 1, FallTimeout, function(changes)
			Trigger.AfterDelay(LowPowerGrace, function()
				local graceHits = #CannonHits
				Trigger.AfterDelay(LowPowerWatch, function()
					if #CannonHits > graceHits then
						TestMap.Report(case, false, "it went on firing without power")
						return
					end

					TestMap.Report(case, true, "without power it fell: " .. DescribeStages(changes)
						.. ", and fired no more")
					onDone()
				end)
			end)
		end)
	end)
end

WorldLoaded = function()
	Tester.Cash = StartingCash
	Cannon.Stance = "HoldFire"

	TestMap.Start("gattling", { "tank-trained", "tank-spins-up", "tank-fires-at-aircraft", "spins-up",
		"fires-faster", "spins-down", "switches-targets", "fires-at-aircraft", "out-of-range", "promoted-mid-fire",
		"controlled-mid-fire", "held-keeps-rate", "spins-down-aboard", "cannon-fires-at-both", "cannon-low-power" })
	TestMap.RunInTurn({ RunTankTrained, RunTankSpinsUp, RunTankFiresAtAircraft, RunSpinsUp, RunFiresFaster,
		RunSpinsDown, RunSwitchesTargets, RunFiresAtAircraft, RunOutOfRange, RunPromotedMidFire, RunControlledMidFire,
		RunHeldKeepsRate, RunSpinsDownAboard, RunCannonFiresAtBoth, RunCannonLowPower })
end
