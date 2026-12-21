--[[
   Regression test for the tank bunker (natbnk, docs/design/tank-bunker.md): a vehicle with a turret drives into a
   bunker of its side's, one at a time, and fires from it with more damage, more often and farther; inside, it stays
   put but for a player's move or a script's LeaveBunker or Move, and it comes out when the bunker or the vehicle
   changes.
   It plays itself. Run
     tools/testmaps/run_test_map.py tank-bunker
   which starts the game on this map and prints the "TEST tank-bunker" lines of the lua log.
   Tester owns the bunkers the map places but one, and the vehicles that enter them; Enemy owns the rest. Every case
   has a lane of its own around one of the bunkers, but for the six that go on in an earlier case's lane:
     built-at-yard          Tester's yard builds a bunker, and it is placed beside the yard;
     enters                 a click on a bunker takes a Rhino inside, to the bunker's centre;
     full-refused           a click on the full bunker leaves a second tank where it stands;
     vehicle-killed         the Rhino killed inside, the bunker takes the second tank in;
     reaches-farther        from inside, the test tank hits a tank beyond its gun's reach outside;
     fires-harder           each of its hits from inside deals three times the gun's damage;
     fires-faster           its hits from inside come in half the gun's reload;
     holds-on-attack        ordered to attack a tank beyond even its reach inside, it stays and drops the attack;
     leaves-on-move         a click on a cell takes it out and there;
     queued-move-leaves     a click on a cell queued after the click on a bunker takes a tank in and then there;
     script-leaves          the script's order takes a tank in, and LeaveBunker takes it clear of the bunker;
     script-move-leaves     a script's move, which no move wrapper sees, takes a tank out of its bunker and there;
     bunker-destroyed       the bunker destroyed, its tank stays on its cell and drives off when ordered;
     bunker-sold            the bunker sold, its tank drives clear of it, though told to stop at once;
     bunker-taken           the bunker handed to Enemy, Tester's tank drives clear of it, still Tester's;
     vehicle-controlled     taken by Enemy's controller, a tank drives clear of Tester's bunker;
     held-refuses           a bunker a beam holds takes no tank in, and takes one once the beam lets go;
     unfinished-refuses     a bunker still being built takes no tank in, and takes one once it stands;
     gattling-inside        a gattling tank's gattling rises as it fires from inside;
     not-bunkerable         a click on a bunker doesn't order a V3 launcher into it, and the bunker stays empty;
     enemy-refused          a click on Enemy's bunker wouldn't order Tester's tank into it, and the order into it
                            leaves the tank out;
     wide-bunker            a tank drives into a bunker of two cells by two, and out again, without a jump;
     changed-hands-twice    a tank on its way to a bunker that goes to Enemy and comes back drops its order, and a
                            new one takes it in;
     guard-leaves           told to guard a tank beside its bunker, a tank drives clear of it;
     cut-off-cell           a click on a cell that water cuts off takes a tank clear of its bunker all the same;
     stopped-on-its-way     told to stop as it drives out of a bunker, a tank still comes to rest clear of it;
     held-inside            a tank that a beam holds inside keeps its place when told to move, and leaves once the
                            beam lets go;
     hemmed-in              ringed in by tanks that make no way, first its own side's, then Enemy's, a tank told to
                            move fires on from its bunker with its bonuses, and comes out once they have gone;
     friends-make-way       ringed in by idle tanks of its own side, a tank told to move has them make way;
     ringed-in-taken        ringed in while Enemy takes its bunker, a tank waits on its cell until the tanks around
                            it make way;
     held-in-the-ruins      held by a beam while it waits there, with the bunker destroyed and the way free, a tank
                            stays on its cell once the beam lets go;
     walled-in              with another bunker on every side of its own, a tank told to move gives the move up,
                            and a click takes it back in;
     beside-a-cliff         told to go where a cliff rises beside its bunker, a tank drives round it, not up it;
     next-waits             a bunker that a tank is leaving takes the next one only once the first is on its way.
   Each case runs after the last and its verdict starts the next, so a failed case stops the later ones. The camera
   looks at each lane as its case begins, so a run can also be watched.
   The map's rules fix every number a case counts on: the test tank's gun and its three bonuses inside a bunker, the
   tanks' and the bunkers' strength, the gattling tank's stages and its first stage's gun, and the beam's and the
   controller's weapons.
]]

-- The bunkers, one for each lane, and the yard that builds built-at-yard's.
-- luacheck: read globals Yard EntryBunker BonusBunker HoldBunker QueuedBunker ScriptBunker DestroyedBunker SoldBunker
-- luacheck: read globals ControlledBunker HeldBunker GattlingBunker LauncherBunker EnemyBunker WideBunker
-- luacheck: read globals GuardBunker CutOffBunker StoppedBunker FrozenBunker WalledBunker CliffBunker
-- luacheck: read globals SharedBunker
-- bunker-taken hands TakenBunker to Enemy, ringed-in-taken HemmedBunker, which held-in-the-ruins hands back and
-- once more to Enemy, and changed-hands-twice SwappedBunker, which it takes back.
-- luacheck: globals TakenBunker HemmedBunker SwappedBunker

-- Tester owns the bunkers but one and the vehicles that enter them; Enemy owns the tanks they fire at, the
-- legionnaire, the controller and the bunker Tester's tank is refused.
Tester = Player.GetPlayer("Tester")
Enemy = Player.GetPlayer("Enemy")

-- Where built-at-yard places the bunker it builds: east of Tester's yard, close enough for a building to go there.
-- And where unfinished-refuses' bunker comes up, in a lane of its own.
BuiltBunkerCell = CPos.New(66, -40)
UnfinishedBunkerCell = CPos.New(88, 20)

-- Cells west of a bunker's top-left cell, so outside it whatever its size: where each lane's vehicles start and where
-- one that leaves is sent to wait clear of the bunker.
FirstOffset = CVec.New(-4, 0)
SecondOffset = CVec.New(-4, 3)
AwayOffset = CVec.New(-8, 0)

-- The cell beside a bunker's top-left cell, from which a tank is inside long before a bunker that has only just been
-- placed is finished.
BesideOffset = CVec.New(-1, 0)

-- North of a bunker's top-left cell, well inside the six cells the beam reaches from it.
LegionnaireOffset = CVec.New(0, -3)

-- Cells from the one a vehicle inside a bunker stands on. The test gun reaches four cells outside a bunker and eight
-- inside one, so a tank at TargetOffset is in its reach only from inside, and one at FarOffset in neither. The
-- gattling tank's first stage fires the test gun too, and the controller reaches five cells.
TargetOffset = CVec.New(6, 0)
FarOffset = CVec.New(12, 0)
GattlingTargetOffset = CVec.New(3, 0)
ControllerOffset = CVec.New(0, -4)

-- A vehicle counts as clear of its bunker once its centre lies farther than this from the bunker's centre, which is
-- the centre of the bunker's one cell (the map's rules): past the corners of that cell, 724 away, and nearer than the
-- centre of any cell around it, at least 1024 away.
OutsideDistance = 768

-- Nearer than this, half a cell, two tanks stand in one another: a tank on its way out of a bunker is farther than
-- that from the bunker's centre by the time it counts as on the next cell.
OverlapDistance = 512

-- Farther than a vehicle drives in a tick, and nearer than the centre of wide-bunker's bunker, the corner its four
-- cells share, is to the centres of those cells, 724 away: a tank put from the one to the other has jumped.
JumpLimit = 512

-- What each hit of the test gun deals from inside a bunker and the ticks between its hits there: three times the
-- damage in half the ticks.
BunkeredDamage = 30
BunkeredReload = 10

-- How many hits fires-harder and fires-faster look at, how far a count of ticks may be off (a poll looks every tick
-- and an order takes hold a tick after the script gives it), and the gattling stage gattling-inside waits for.
BonusHitCount = 5
TickSlack = 1
RisenStage = 2

-- What Tester builds the bunker with.
StartingCash = 100000

-- Times in ticks. An actor a script creates joins the world only at the end of the tick, and a beam lets go a moment
-- after its legionnaire dies, so both wait a second. Thirty seconds is far more than driving the few cells into or
-- out of a bunker takes, five far more than a vehicle takes to start moving, and sixty far more than the build the
-- map's rules speed up takes.
SettleDelay = DateTime.Seconds(1)
OrderDelay = DateTime.Seconds(1)
MoveTimeout = DateTime.Seconds(30)
StayWatch = DateTime.Seconds(5)
BuildTimeout = DateTime.Seconds(60)

-- More times in ticks: thirty seconds for a hit to land and for a gattling to rise, twenty for the controller, which
-- takes a tank within seconds of its order, and three, long enough for the beam to hold a bunker and far shorter than
-- erasing it takes. Five ticks go by before each change of changed-hands-twice: the tank drives for seconds.
HitTimeout = DateTime.Seconds(30)
ControlTimeout = DateTime.Seconds(20)
HoldDelay = DateTime.Seconds(3)
RiseTimeout = DateTime.Seconds(30)
SwapDelay = 5

-- How long each of hemmed-in's rings stands, in ticks: far longer than the engine's move waits for others to make way
-- before it gives up, about two seconds. So is half of it, after which ringed-in-taken looks at its tank. Idle tanks
-- have moved out of the way long before it is over.
RingDelay = DateTime.Seconds(10)

-- Shared between cases, nil until a case sets them: the entering and full-refused tanks (the latter goes on with
-- vehicle-killed), reaches-farther's tank, target and hits (which fires-harder and fires-faster go on with), and the
-- holds-on-attack tank that leaves-on-move goes on with.
EntryTank = nil
SecondTank = nil
BonusTank = nil
BonusTarget = nil
BonusRecord = nil
HoldTank = nil

-- True while the vehicle stands inside the bunker and the bunker still holds it.
IsBunkered = function(vehicle, bunker)
	return not vehicle.IsDead and vehicle.Bunker == bunker and bunker.Occupant == vehicle
		and vehicle.CenterPosition == bunker.CenterPosition
end

-- True once the vehicle is in no bunker and its centre lies clear of every cell of the bunker at centre.
IsOutside = function(vehicle, centre)
	local offset = vehicle.CenterPosition - centre
	return vehicle.Bunker == nil and offset.X * offset.X + offset.Y * offset.Y > OutsideDistance * OutsideDistance
end

-- Gives the vehicle a player's click on the bunker and calls onInside() once it is inside, failing the case if the
-- click gives another order or the vehicle never gets in.
Enter = function(case, vehicle, bunker, onInside)
	local order = vehicle.ClickOn(bunker)
	if order ~= "EnterBunker" then
		TestMap.Report(case, false, "a click on the bunker gave " .. tostring(order))
		return
	end

	WhenBunkered(case, vehicle, bunker, onInside, "a click on the bunker never took the vehicle inside")
end

-- Calls onInside() once the vehicle is inside the bunker; fails with failure after MoveTimeout.
WhenBunkered = function(case, vehicle, bunker, onInside, failure)
	TestMap.Poll(1, MoveTimeout, function() return IsBunkered(vehicle, bunker) end, onInside,
		function() TestMap.Report(case, false, failure) end)
end

-- Calls onOutside() once the vehicle is in no bunker and clear of it; fails with failure after MoveTimeout.
WhenOutside = function(case, vehicle, centre, onOutside, failure)
	TestMap.Poll(1, MoveTimeout, function() return IsOutside(vehicle, centre) end, onOutside,
		function() TestMap.Report(case, false, failure) end)
end

-- Calls onThere() once the vehicle stands idle on the cell; fails with failure after MoveTimeout.
WhenAt = function(case, vehicle, cell, onThere, failure)
	TestMap.Poll(1, MoveTimeout, function() return vehicle.Location == cell and vehicle.IsIdle end,
		onThere, function() TestMap.Report(case, false, failure) end)
end

-- Fails with failure the moment the vehicle is no longer inside; calls onStayed() once StayWatch has gone by.
StaysBunkered = function(case, vehicle, bunker, onStayed, failure)
	TestMap.Poll(1, StayWatch, function() return not IsBunkered(vehicle, bunker) end,
		function() TestMap.Report(case, false, failure) end, onStayed)
end

-- Fails with failure as soon as the bunker takes the vehicle in or it moves off its cell; calls onStayed() once
-- StayWatch has gone by without either.
StaysOut = function(case, vehicle, bunker, onStayed, failure)
	local cell = vehicle.Location

	TestMap.Poll(1, StayWatch, function() return bunker.Occupant == vehicle or vehicle.Location ~= cell end,
		function() TestMap.Report(case, false, failure) end, onStayed)
end

-- Fails with failure as soon as the bunker has an occupant; calls onStayed() once StayWatch has gone by without one.
StaysEmpty = function(case, bunker, onStayed, failure)
	TestMap.Poll(1, StayWatch, function() return bunker.Occupant ~= nil end,
		function() TestMap.Report(case, false, failure) end, onStayed)
end

-- Calls place(at) with each of the eight cells around the cell.
Around = function(cell, place)
	for x = -1, 1 do
		for y = -1, 1 do
			if x ~= 0 or y ~= 0 then
				place(cell + CVec.New(x, y))
			end
		end
	end
end

-- Tester's yard builds a tank bunker, which stands where the case places it.
RunBuiltAtYard = function(onDone)
	local case = "built-at-yard"
	TestMap.Look(Yard.Location)

	if not Tester.Build({ "natbnk" }) then
		TestMap.Report(case, false, "the queue was busy before the bunker was tried")
		return
	end

	TestMap.WaitFor(case, function()
		return Tester.IsBuildingReady("natbnk")
	end, BuildTimeout, function()
		if not Tester.PlaceBuilding("natbnk", BuiltBunkerCell) then
			TestMap.Report(case, false, "the bunker can't be placed at " .. tostring(BuiltBunkerCell))
			return
		end

		TestMap.WaitFor(case, function()
			for _, actor in ipairs(Tester.GetActorsByType("natbnk")) do
				if actor.Location == BuiltBunkerCell then
					return true
				end
			end
			return false
		end, BuildTimeout, function()
			TestMap.Report(case, true, "Tester's yard built a tank bunker, placed at " .. tostring(BuiltBunkerCell))
			onDone()
		end, "no bunker stands at " .. tostring(BuiltBunkerCell))
	end, "no bunker was ever ready")
end

-- A player's click on the bunker takes the Rhino waiting beside it inside.
RunEnters = function(onDone)
	local case = "enters"
	TestMap.Look(EntryBunker.Location)

	EntryTank = CreateHoldingFire("htnk", Tester, EntryBunker.Location + FirstOffset)
	Trigger.AfterDelay(SettleDelay, function()
		Enter(case, EntryTank, EntryBunker, function()
			TestMap.Report(case, true, "a click on the bunker took the Rhino inside")
			onDone()
		end)
	end)
end

-- A click on a bunker that is already full leaves the second tank where it stood.
RunFullRefused = function(onDone)
	local case = "full-refused"
	TestMap.Look(EntryBunker.Location)

	SecondTank = CreateHoldingFire("bunkertest", Tester, EntryBunker.Location + SecondOffset)
	Trigger.AfterDelay(SettleDelay, function()
		local order = SecondTank.ClickOn(EntryBunker)
		if order ~= "EnterBunker" then
			TestMap.Report(case, false, "a click on the full bunker gave " .. tostring(order))
			return
		end

		StaysOut(case, SecondTank, EntryBunker, function()
			if not IsBunkered(EntryTank, EntryBunker) then
				TestMap.Report(case, false, "the Rhino left the bunker")
				return
			end

			TestMap.Report(case, true, "the full bunker left the second tank where it stood, and the Rhino inside")
			onDone()
		end, "the second tank went into the full bunker or moved")
	end)
end

-- Once the Rhino inside is killed, the bunker is empty and takes the next tank in.
RunVehicleKilled = function(onDone)
	local case = "vehicle-killed"
	TestMap.Look(EntryBunker.Location)

	EntryTank.Kill()
	Trigger.AfterDelay(SettleDelay, function()
		if EntryBunker.Occupant ~= nil then
			TestMap.Report(case, false, "the bunker still had an occupant once the Rhino died")
			return
		end

		Enter(case, SecondTank, EntryBunker, function()
			TestMap.Report(case, true, "the Rhino killed inside, the bunker took the second tank in")
			onDone()
		end)
	end)
end

-- From inside a bunker the test tank hits a tank beyond its gun's reach outside one.
RunReachesFarther = function(onDone)
	local case = "reaches-farther"
	TestMap.Look(BonusBunker.Location)

	BonusTank = CreateHoldingFire("bunkertest", Tester, BonusBunker.Location + FirstOffset)
	Trigger.AfterDelay(SettleDelay, function()
		Enter(case, BonusTank, BonusBunker, function()
			BonusTarget = CreateHoldingFire("htnk", Enemy, BonusTank.Location + TargetOffset)
			BonusRecord = RecordHits(BonusTarget, BonusTank)
			Trigger.AfterDelay(SettleDelay, function()
				BonusTank.Attack(BonusTarget)
				TestMap.WaitFor(case, function()
					return #BonusRecord > 0
				end, HitTimeout, function()
					if not IsBunkered(BonusTank, BonusBunker) then
						TestMap.Report(case, false, "it hit the tank from outside the bunker")
						return
					end

					TestMap.Report(case, true, "from inside the bunker it hit a tank beyond its reach outside")
					onDone()
				end, "from inside the bunker it never hit the tank beyond its reach outside")
			end)
		end)
	end)
end

-- Each hit the test tank lands from inside a bunker deals three times its gun's damage.
RunFiresHarder = function(onDone)
	local case = "fires-harder"
	TestMap.Look(BonusBunker.Location)

	TestMap.WaitFor(case, function()
		return #BonusRecord >= BonusHitCount
	end, HitTimeout, function()
		for _, hit in ipairs(BonusRecord) do
			if hit.Damage ~= BunkeredDamage then
				TestMap.Report(case, false, "a hit from inside dealt " .. hit.Damage .. ", not " .. BunkeredDamage)
				return
			end
		end

		TestMap.Report(case, true, "every hit from inside dealt " .. BunkeredDamage .. ", three times the gun's damage")
		onDone()
	end, "fewer than " .. BonusHitCount .. " hits landed")
end

-- The test tank's hits from inside a bunker come in half its gun's reload.
RunFiresFaster = function(onDone)
	local case = "fires-faster"
	TestMap.Look(BonusBunker.Location)

	local wanted = #BonusRecord + BonusHitCount
	TestMap.WaitFor(case, function()
		return #BonusRecord >= wanted
	end, HitTimeout, function()
		for i = #BonusRecord - BonusHitCount + 1, #BonusRecord do
			local gap = BonusRecord[i].Tick - BonusRecord[i - 1].Tick
			if math.abs(gap - BunkeredReload) > TickSlack then
				TestMap.Report(case, false, "hits from inside came " .. gap .. " ticks apart, not " .. BunkeredReload)
				return
			end
		end

		BonusTank.PressStop()
		TestMap.Report(case, true, "hits from inside came " .. BunkeredReload .. " ticks apart, half the gun's reload")
		onDone()
	end, "the tank stopped hitting from inside the bunker")
end

-- A tank inside a bunker ordered to attack a tank beyond its reach stays inside, and the attack ends.
RunHoldsOnAttack = function(onDone)
	local case = "holds-on-attack"
	TestMap.Look(HoldBunker.Location)

	HoldTank = CreateHoldingFire("bunkertest", Tester, HoldBunker.Location + FirstOffset)

	Trigger.AfterDelay(SettleDelay, function()
		Enter(case, HoldTank, HoldBunker, function()
			local target = CreateHoldingFire("htnk", Enemy, HoldTank.Location + FarOffset)

			Trigger.AfterDelay(SettleDelay, function()
				local order = HoldTank.ClickOn(target)

				if order ~= "Attack" then
					TestMap.Report(case, false, "a click on the far tank gave " .. tostring(order))
					return
				end

				StaysBunkered(case, HoldTank, HoldBunker, function()
					if not HoldTank.IsIdle then
						TestMap.Report(case, false, "it kept the attack it can't carry out from inside")
						return
					end

					target.Destroy()
					TestMap.Report(case, true,
						"ordered to attack a tank beyond its reach, it stayed inside and dropped the attack")
					onDone()
				end, "ordered to attack a tank beyond its reach, it left the bunker")
			end)
		end)
	end)
end

-- A click on a cell takes the tank out of its bunker and there.
RunLeavesOnMove = function(onDone)
	local case = "leaves-on-move"
	TestMap.Look(HoldBunker.Location)

	local cell = HoldBunker.Location + AwayOffset
	local order = HoldTank.ClickAt(cell)

	if order ~= "Move" then
		TestMap.Report(case, false, "a click on a cell gave " .. tostring(order))
		return
	end

	WhenAt(case, HoldTank, cell, function()
		if HoldTank.Bunker ~= nil or HoldBunker.Occupant ~= nil then
			TestMap.Report(case, false, "it reached the cell still named as the bunker's occupant")
			return
		end

		TestMap.Report(case, true, "a click on a cell took it out of the bunker and there")
		onDone()
	end, "a click on a cell never took it there")
end

-- A click on a cell, queued after the click on a bunker, takes a tank into the bunker and then out to the cell.
RunQueuedMoveLeaves = function(onDone)
	local case = "queued-move-leaves"
	TestMap.Look(QueuedBunker.Location)

	local tank = CreateHoldingFire("bunkertest", Tester, QueuedBunker.Location + FirstOffset)
	local cell = QueuedBunker.Location + AwayOffset
	local reachedCentre = false

	Trigger.AfterDelay(SettleDelay, function()
		local entry = tank.ClickOn(QueuedBunker)

		if entry ~= "EnterBunker" then
			TestMap.Report(case, false, "a click on the bunker gave " .. tostring(entry))
			return
		end

		local move = tank.ClickAt(cell, true)

		if move ~= "Move" then
			TestMap.Report(case, false, "a queued click on a cell gave " .. tostring(move))
			return
		end

		TestMap.Poll(1, MoveTimeout, function()
			if tank.CenterPosition == QueuedBunker.CenterPosition then
				reachedCentre = true
			end

			return reachedCentre and tank.Location == cell and tank.IsIdle
		end, function()
			if tank.Bunker ~= nil then
				TestMap.Report(case, false, "it reached the cell still in the bunker")
				return
			end

			TestMap.Report(case, true,
				"a move queued after the order into the bunker took it in and then out to the cell")
			onDone()
		end, function()
			if not reachedCentre then
				TestMap.Report(case, false, "the queued move kept it from going into the bunker")
			else
				TestMap.Report(case, false, "once inside, its queued move never took it to the cell")
			end
		end)
	end)
end

-- The script's order takes a tank into its bunker, and LeaveBunker takes it clear of the bunker, leaving it empty.
RunScriptLeaves = function(onDone)
	local case = "script-leaves"
	TestMap.Look(ScriptBunker.Location)

	local tank = CreateHoldingFire("bunkertest", Tester, ScriptBunker.Location + FirstOffset)
	Trigger.AfterDelay(SettleDelay, function()
		tank.EnterBunker(ScriptBunker)
		WhenBunkered(case, tank, ScriptBunker, function()
			tank.LeaveBunker()
			WhenOutside(case, tank, ScriptBunker.CenterPosition, function()
				if ScriptBunker.Occupant ~= nil then
					TestMap.Report(case, false, "the bunker still named an occupant once the tank was clear of it")
					return
				end

				TestMap.Report(case, true, "the script's order took it in, and LeaveBunker took it clear of the bunker")
				onDone()
			end, "LeaveBunker never took it clear of the bunker")
		end, "the script's order never took it into the bunker")
	end)
end

-- A script's move, which the engine builds without the move wrapper, takes a tank out of its bunker as any move off the
-- bunker's centre does, and on to the cell, leaving the bunker empty.
RunScriptMoveLeaves = function(onDone)
	local case = "script-move-leaves"
	TestMap.Look(ScriptBunker.Location)

	local tank = CreateHoldingFire("bunkertest", Tester, ScriptBunker.Location + SecondOffset)
	local cell = ScriptBunker.Location + AwayOffset
	Trigger.AfterDelay(SettleDelay, function()
		tank.EnterBunker(ScriptBunker)
		WhenBunkered(case, tank, ScriptBunker, function()
			tank.Move(cell)
			WhenAt(case, tank, cell, function()
				if tank.Bunker ~= nil or ScriptBunker.Occupant ~= nil then
					TestMap.Report(case, false, "it reached the cell still named as the bunker's occupant")
					return
				end

				TestMap.Report(case, true, "a script's move took it out of the bunker and there")
				onDone()
			end, "a script's move never took it to the cell")
		end, "the script's order never took it into the bunker")
	end)
end

-- A tank whose bunker is destroyed stays on its cell, free to drive off.
RunBunkerDestroyed = function(onDone)
	local case = "bunker-destroyed"
	TestMap.Look(DestroyedBunker.Location)

	local tank = CreateHoldingFire("bunkertest", Tester, DestroyedBunker.Location + FirstOffset)
	local away = DestroyedBunker.Location + AwayOffset
	Trigger.AfterDelay(SettleDelay, function()
		Enter(case, tank, DestroyedBunker, function()
			local cell = tank.Location
			DestroyedBunker.Kill()
			TestMap.WaitFor(case, function()
				return not tank.IsDead and tank.Bunker == nil and tank.Location == cell and tank.IsIdle
			end, MoveTimeout, function()
				local order = tank.ClickAt(away)
				if order ~= "Move" then
					TestMap.Report(case, false, "a click on a cell gave " .. tostring(order))
					return
				end

				WhenAt(case, tank, away, function()
					TestMap.Report(case, true,
						"the bunker destroyed, the tank stayed on its cell and then drove off when ordered")
					onDone()
				end, "freed, it never drove to the cell")
			end, "the bunker destroyed, the tank never stood free on its cell")
		end)
	end)
end

-- A tank whose bunker is sold drives clear of it, and an order to stop that comes first doesn't keep it there.
RunBunkerSold = function(onDone)
	local case = "bunker-sold"
	TestMap.Look(SoldBunker.Location)

	local tank = CreateHoldingFire("bunkertest", Tester, SoldBunker.Location + FirstOffset)
	Trigger.AfterDelay(SettleDelay, function()
		Enter(case, tank, SoldBunker, function()
			local centre = SoldBunker.CenterPosition
			SoldBunker.Sell()
			tank.PressStop()
			WhenOutside(case, tank, centre, function()
				TestMap.Report(case, true, "the bunker sold, the tank drove clear of it, though told to stop")
				onDone()
			end, "the bunker sold, the tank never drove clear of it")
		end)
	end)
end

-- A tank whose bunker Enemy takes drives clear of it.
RunBunkerTaken = function(onDone)
	local case = "bunker-taken"
	TestMap.Look(TakenBunker.Location)

	local tank = CreateHoldingFire("bunkertest", Tester, TakenBunker.Location + FirstOffset)
	Trigger.AfterDelay(SettleDelay, function()
		Enter(case, tank, TakenBunker, function()
			local centre = TakenBunker.CenterPosition
			TakenBunker.Owner = Enemy
			WhenOutside(case, tank, centre, function()
				if TakenBunker.Occupant ~= nil then
					TestMap.Report(case, false, "the bunker still had an occupant")
					return
				end

				-- A vehicle carried as cargo would have gone to Enemy with the bunker.
				if tank.Owner ~= Tester then
					TestMap.Report(case, false, "Tester's tank went to Enemy with its bunker")
					return
				end

				TestMap.Report(case, true, "its bunker handed to Enemy, Tester's tank drove clear of it, still Tester's")
				onDone()
			end, "its bunker handed to Enemy, Tester's tank stayed inside")
		end)
	end)
end

-- A tank that Enemy's controller takes inside Tester's bunker drives clear of it.
RunVehicleControlled = function(onDone)
	local case = "vehicle-controlled"
	TestMap.Look(ControlledBunker.Location)

	local tank = CreateHoldingFire("bunkertest", Tester, ControlledBunker.Location + FirstOffset)
	Trigger.AfterDelay(SettleDelay, function()
		Enter(case, tank, ControlledBunker, function()
			local centre = ControlledBunker.CenterPosition
			local controller = CreateHoldingFire("bunker.controller", Enemy, tank.Location + ControllerOffset)
			Trigger.AfterDelay(SettleDelay, function()
				controller.Attack(tank)
				TestMap.Poll(1, ControlTimeout, function()
					return tank.Owner == Enemy
				end, function()
					Trigger.AfterDelay(1, function()
						tank.Stance = "HoldFire"
					end)
					WhenOutside(case, tank, centre, function()
						TestMap.Report(case, true, "taken by Enemy's controller, it drove clear of Tester's bunker")

						-- The controller, Enemy's, would keep its hold on the tank in a lane no case looks at again.
						controller.Destroy()
						tank.Destroy()
						onDone()
					end, "taken by Enemy's controller, it stayed in Tester's bunker")
				end, function()
					TestMap.Report(case, false, "the controller never took the tank")
				end)
			end)
		end)
	end)
end

-- A bunker a beam holds takes no tank in, and takes one once the beam lets go.
RunHeldRefuses = function(onDone)
	local case = "held-refuses"
	TestMap.Look(HeldBunker.Location)

	local tank = CreateHoldingFire("bunkertest", Tester, HeldBunker.Location + FirstOffset)
	local legionnaire = CreateHoldingFire("cleg", Enemy, HeldBunker.Location + LegionnaireOffset)
	Trigger.AfterDelay(SettleDelay, function()
		legionnaire.Attack(HeldBunker)
		Trigger.AfterDelay(HoldDelay, function()
			local order = tank.ClickOn(HeldBunker)
			if order ~= "EnterBunker" then
				TestMap.Report(case, false, "a click on the held bunker gave " .. tostring(order))
				return
			end

			StaysOut(case, tank, HeldBunker, function()
				legionnaire.Kill()
				Trigger.AfterDelay(OrderDelay, function()
					Enter(case, tank, HeldBunker, function()
						TestMap.Report(case, true,
							"the bunker a beam held left the tank out, and took it in once the beam let go")
						onDone()
					end)
				end)
			end, "the held bunker took the tank in, or the tank moved")
		end)
	end)
end

-- A bunker that is still being built refuses the tank beside it, and takes it in once it stands.
RunUnfinishedRefuses = function(onDone)
	local case = "unfinished-refuses"
	TestMap.Look(UnfinishedBunkerCell)

	local tank = CreateHoldingFire("bunkertest", Tester, UnfinishedBunkerCell + BesideOffset)
	Trigger.AfterDelay(SettleDelay, function()
		local bunker = Actor.Create("natbnk", true, { Owner = Tester, Location = UnfinishedBunkerCell })
		Trigger.OnAddedToWorld(bunker, function()
			local order = tank.ClickOn(bunker)
			if order ~= "EnterBunker" then
				TestMap.Report(case, false, "a click on the unfinished bunker gave " .. tostring(order))
				return
			end

			StaysOut(case, tank, bunker, function()
				Enter(case, tank, bunker, function()
					TestMap.Report(case, true, "the bunker still being built left the tank out, and took it in once it stood")
					onDone()
				end)
			end, "the unfinished bunker took the tank in, or the tank moved")
		end)
	end)
end

-- A gattling tank's gattling rises as it fires from inside a bunker.
RunGattlingInside = function(onDone)
	local case = "gattling-inside"
	TestMap.Look(GattlingBunker.Location)

	local tank = CreateHoldingFire("ytnk", Tester, GattlingBunker.Location + FirstOffset)
	Trigger.AfterDelay(SettleDelay, function()
		Enter(case, tank, GattlingBunker, function()
			local target = CreateHoldingFire("htnk", Enemy, tank.Location + GattlingTargetOffset)
			Trigger.AfterDelay(SettleDelay, function()
				tank.Attack(target)
				TestMap.Poll(1, RiseTimeout, function()
					return tank.GattlingStage >= RisenStage
				end, function()
					if not IsBunkered(tank, GattlingBunker) then
						TestMap.Report(case, false, "its gattling rose outside the bunker")
						return
					end

					tank.Stop()
					target.Destroy()
					TestMap.Report(case, true, "inside the bunker its gattling rose to stage " .. RisenStage)
					onDone()
				end, function()
					TestMap.Report(case, false, "inside the bunker its gattling stayed at stage " .. tank.GattlingStage)
				end)
			end)
		end)
	end)
end

-- A click on a bunker doesn't order a vehicle without a turret, the V3 launcher, into it.
RunNotBunkerable = function(onDone)
	local case = "not-bunkerable"
	TestMap.Look(LauncherBunker.Location)

	local launcher = CreateHoldingFire("v3", Tester, LauncherBunker.Location + FirstOffset)
	Trigger.AfterDelay(SettleDelay, function()
		local order = launcher.ClickOn(LauncherBunker)
		if order == "EnterBunker" then
			TestMap.Report(case, false, "a click on the bunker ordered the V3 launcher into it")
			return
		end

		StaysEmpty(case, LauncherBunker, function()
			TestMap.Report(case, true, "a click on the bunker gave the V3 launcher " .. (order or "no order") ..
				", and the bunker stayed empty")
			onDone()
		end, "the bunker took the V3 launcher in")
	end)
end

-- Tester's tank can't be ordered into Enemy's bunker, by a click or by the script.
RunEnemyRefused = function(onDone)
	local case = "enemy-refused"
	TestMap.Look(EnemyBunker.Location)

	local tank = CreateHoldingFire("bunkertest", Tester, EnemyBunker.Location + FirstOffset)
	Trigger.AfterDelay(SettleDelay, function()
		local order = tank.ClickOrderFor(EnemyBunker)
		if order == "EnterBunker" then
			TestMap.Report(case, false, "a click on Enemy's bunker would order the tank into it")
			return
		end

		tank.EnterBunker(EnemyBunker)
		StaysEmpty(case, EnemyBunker, function()
			if tank.Bunker ~= nil then
				TestMap.Report(case, false, "the tank is in a bunker")
				return
			end

			TestMap.Report(case, true, "a click on Enemy's bunker would give " .. tostring(order) ..
				", and the order into it left the tank out")
			onDone()
		end, "Tester's tank went into Enemy's bunker")
	end)
end

-- A tank drives from a cell's centre to the centre of a bunker of two cells by two, which is no cell's, and back out.
RunWideBunker = function(onDone)
	local case = "wide-bunker"
	TestMap.Look(WideBunker.Location)

	local tank = CreateHoldingFire("bunkertest", Tester, WideBunker.Location + FirstOffset)
	local cell = WideBunker.Location + AwayOffset
	local last = nil
	local jump = nil

	-- Calls onThere() once isThere() holds; fails the case if the tank jumps on its way, or with failure after
	-- MoveTimeout.
	local whenDriven = function(isThere, onThere, failure)
		TestMap.Poll(1, MoveTimeout, function()
			local pos = tank.CenterPosition
			local step = pos - last
			if step.X * step.X + step.Y * step.Y > JumpLimit * JumpLimit then
				jump = "from " .. tostring(last) .. " to " .. tostring(pos)
			end

			last = pos
			return jump ~= nil or isThere()
		end, function()
			if jump ~= nil then
				TestMap.Report(case, false, "the tank jumped " .. jump)
				return
			end

			onThere()
		end, function() TestMap.Report(case, false, failure) end)
	end

	Trigger.AfterDelay(SettleDelay, function()
		last = tank.CenterPosition
		local entry = tank.ClickOn(WideBunker)
		if entry ~= "EnterBunker" then
			TestMap.Report(case, false, "a click on the bunker gave " .. tostring(entry))
			return
		end

		whenDriven(function() return IsBunkered(tank, WideBunker) end, function()
			local move = tank.ClickAt(cell)
			if move ~= "Move" then
				TestMap.Report(case, false, "a click on a cell gave " .. tostring(move))
				return
			end

			whenDriven(function() return tank.Location == cell and tank.IsIdle end, function()
				if tank.Bunker ~= nil or WideBunker.Occupant ~= nil then
					TestMap.Report(case, false, "it reached the cell still named as the bunker's occupant")
					return
				end

				if tank.CenterPosition ~= Map.CenterOfCell(cell) then
					TestMap.Report(case, false, "it came to rest off the centre of its cell, at "
						.. tostring(tank.CenterPosition))
					return
				end

				TestMap.Report(case, true, "a tank drove into a two by two bunker and out again without a jump")
				onDone()
			end, "a click on a cell never took it there")
		end, "a click on the bunker never took the tank inside")
	end)
end

-- The bunker goes to Enemy and back to Tester while a tank drives to it. The tank arrives at a bunker that would take
-- it, but not the one it was ordered into, as far as the engine is concerned: it stops, and a new click takes it in.
RunChangedHandsTwice = function(onDone)
	local case = "changed-hands-twice"
	TestMap.Look(SwappedBunker.Location)

	local tank = CreateHoldingFire("bunkertest", Tester, SwappedBunker.Location + FirstOffset)
	local enterAnew = function()
		if tank.Bunker ~= nil then
			TestMap.Report(case, false, "the order into the bunker outlived its changes of hands")
			return
		end

		Enter(case, tank, SwappedBunker, function()
			TestMap.Report(case, true, "its bunker handed to Enemy and back, the tank dropped its order, and a new one "
				.. "took it in")
			onDone()
		end)
	end

	Trigger.AfterDelay(SettleDelay, function()
		local order = tank.ClickOn(SwappedBunker)
		if order ~= "EnterBunker" then
			TestMap.Report(case, false, "a click on the bunker gave " .. tostring(order))
			return
		end

		Trigger.AfterDelay(SwapDelay, function()
			SwappedBunker.Owner = Enemy
			Trigger.AfterDelay(SwapDelay, function()
				if tank.IsIdle then
					TestMap.Report(case, false, "the tank stopped before the bunker came back, which shows nothing")
					return
				end

				SwappedBunker.Owner = Tester
				TestMap.Poll(1, MoveTimeout, function() return tank.IsIdle or tank.Bunker ~= nil end, enterAnew,
					function() TestMap.Report(case, false, "the tank never came to rest") end)
			end)
		end)
	end)
end

-- Told to guard a tank beside its bunker, a tank need not move to be near it. It drives clear of the bunker all the
-- same and leaves it to others.
RunGuardLeaves = function(onDone)
	local case = "guard-leaves"
	TestMap.Look(GuardBunker.Location)

	local tank = CreateHoldingFire("bunkertest", Tester, GuardBunker.Location + FirstOffset)
	Trigger.AfterDelay(SettleDelay, function()
		Enter(case, tank, GuardBunker, function()
			local charge = CreateHoldingFire("bunkertest", Tester, GuardBunker.Location + BesideOffset)
			Trigger.AfterDelay(SettleDelay, function()
				if not tank.OrderGuard(charge) then
					TestMap.Report(case, false, "the tank takes no order to guard another")
					return
				end

				WhenOutside(case, tank, GuardBunker.CenterPosition, function()
					if GuardBunker.Occupant ~= nil then
						TestMap.Report(case, false, "the bunker still named an occupant once the tank was clear of it")
						return
					end

					TestMap.Report(case, true, "told to guard a tank beside its bunker, it drove clear of the bunker")
					onDone()
				end, "told to guard a tank beside its bunker, it never drove clear of the bunker")
			end)
		end)
	end)
end

-- The map has water all round the cell west of this bunker, so no way leads there, and the move ends where it begins.
RunCutOffCell = function(onDone)
	local case = "cut-off-cell"
	TestMap.Look(CutOffBunker.Location)

	local tank = CreateHoldingFire("bunkertest", Tester, CutOffBunker.Location + FirstOffset)
	Trigger.AfterDelay(SettleDelay, function()
		Enter(case, tank, CutOffBunker, function()
			local cell = CutOffBunker.Location + AwayOffset
			local order = tank.ClickAt(cell)
			if order ~= "Move" then
				TestMap.Report(case, false, "a click on the cut off cell gave " .. tostring(order))
				return
			end

			WhenOutside(case, tank, CutOffBunker.CenterPosition, function()
				TestMap.Report(case, true, "a click on a cell that water cuts off took it clear of the bunker")
				onDone()
			end, "a click on a cell that water cuts off never took it clear of the bunker")
		end)
	end)
end

-- Told to stop in the tick in which it leaves a bunker of two cells by two, a tank comes to rest clear of it, and not
-- on one of the bunker's cells.
RunStoppedOnItsWay = function(onDone)
	local case = "stopped-on-its-way"
	TestMap.Look(StoppedBunker.Location)

	local tank = CreateHoldingFire("bunkertest", Tester, StoppedBunker.Location + FirstOffset)
	Trigger.AfterDelay(SettleDelay, function()
		Enter(case, tank, StoppedBunker, function()
			local order = tank.ClickAt(StoppedBunker.Location + AwayOffset)
			if order ~= "Move" then
				TestMap.Report(case, false, "a click on a cell gave " .. tostring(order))
				return
			end

			TestMap.Poll(1, MoveTimeout, function() return tank.Bunker == nil end, function()
				if IsOutside(tank, StoppedBunker.CenterPosition) then
					TestMap.Report(case, false, "the tank was clear of the bunker before the stop, which shows nothing")
					return
				end

				tank.PressStop()
				TestMap.Poll(1, MoveTimeout, function() return tank.IsIdle end, function()
					if not IsOutside(tank, StoppedBunker.CenterPosition) then
						TestMap.Report(case, false, "told to stop on its way out, the tank came to rest in the bunker, at "
							.. tostring(tank.Location))
						return
					end

					TestMap.Report(case, true, "told to stop on its way out, the tank came to rest clear of the bunker, at "
						.. tostring(tank.Location))
					onDone()
				end, function() TestMap.Report(case, false, "told to stop, the tank never came to rest") end)
			end, function() TestMap.Report(case, false, "a click on a cell never took it out of the bunker") end)
		end)
	end)
end

-- A tank that a beam holds inside its bunker can't leave: told to move, it stays the bunker's, and drives off once the
-- beam lets go.
RunHeldInside = function(onDone)
	local case = "held-inside"
	TestMap.Look(FrozenBunker.Location)

	local tank = CreateHoldingFire("bunkertest", Tester, FrozenBunker.Location + FirstOffset)
	local cell = FrozenBunker.Location + AwayOffset
	Trigger.AfterDelay(SettleDelay, function()
		Enter(case, tank, FrozenBunker, function()
			local hold = tank.GrantCondition("chronodisable")
			local order = tank.ClickAt(cell)
			if order ~= "Move" then
				TestMap.Report(case, false, "a click on a cell gave the held tank " .. tostring(order))
				return
			end

			StaysBunkered(case, tank, FrozenBunker, function()
				tank.RevokeCondition(hold)
				WhenAt(case, tank, cell, function()
					TestMap.Report(case, true, "told to move while a beam held it, it stayed the bunker's, and drove off "
						.. "once the beam let go")
					onDone()
				end, "let go, the tank never drove to the cell")
			end, "held by a beam, the tank still left the bunker where it stood")
		end)
	end)
end

-- Puts a tank of owner's on each cell around the bunker, and returns them. Each is busy for the given ticks with a wait
-- of its own, and so deaf to a tank that wants past, or idle if none are given.
RingOf = function(bunker, owner, ticks)
	local ring = { }
	Around(bunker.Location, function(cell)
		local tank = CreateHoldingFire("bunkertest", owner, cell)
		if ticks ~= nil then
			tank.Wait(ticks)
		end

		ring[#ring + 1] = tank
	end)

	return ring
end

-- Eight tanks around the bunker keep the one inside from its way out for longer than a move tries: first its own
-- side's, all busy, then Enemy's, which make way for nobody. Meanwhile it is still the bunker's, and fires on with the
-- bonuses, but comes out once they have gone.
RunHemmedIn = function(onDone)
	local case = "hemmed-in"
	TestMap.Look(HemmedBunker.Location)

	local tank = CreateHoldingFire("bunkertest", Tester, HemmedBunker.Location + FirstOffset)

	local whenHeld = function(whose, onHeld)
		Trigger.AfterDelay(RingDelay, function()
			if not IsBunkered(tank, HemmedBunker) then
				TestMap.Report(case, false, whose .. " ring around it, the tank gave its bunker up")
				return
			end

			onHeld()
		end)
	end

	Trigger.AfterDelay(SettleDelay, function()
		Enter(case, tank, HemmedBunker, function()
			local own = RingOf(HemmedBunker, Tester, 2 * RingDelay)
			local target = CreateHoldingFire("htnk", Enemy, HemmedBunker.Location + TargetOffset)
			Trigger.AfterDelay(OrderDelay, function()
				local order = tank.ClickAt(HemmedBunker.Location + AwayOffset)
				if order ~= "Move" then
					TestMap.Report(case, false, "a click on a cell gave " .. tostring(order))
					return
				end

				local hits = RecordHits(target, tank)
				tank.Stance = "AttackAnything"
				whenHeld("its own side's", function()
					if #hits < BonusHitCount or Utils.Any(hits, function(hit) return hit.Damage ~= BunkeredDamage end) then
						TestMap.Report(case, false, "waiting to get out, the tank didn't fire on with its bonuses: "
							.. #hits .. " hits")
						return
					end

					-- The second ring stands before the first has gone, so there is no tick without one.
					tank.Stance = "HoldFire"
					Remove(target)
					local enemies = RingOf(HemmedBunker, Enemy)
					Utils.Do(own, Remove)

					whenHeld("Enemy's", function()
						Utils.Do(enemies, Remove)
						WhenOutside(case, tank, HemmedBunker.CenterPosition, function()
							Remove(tank)
							TestMap.Report(case, true, "the tank fired on from the bunker with its bonuses, " .. #hits
								.. " hits, and came out once the rings around it had gone")
							onDone()
						end, "the rings gone, the tank still stood on the bunker's cell")
					end)
				end)
			end)
		end)
	end)
end

-- Idle tanks of its own side all around, which make way when a tank asks them to. The bunker is hemmed-in's.
RunFriendsMakeWay = function(onDone)
	local case = "friends-make-way"
	TestMap.Look(HemmedBunker.Location)

	local tank = CreateHoldingFire("bunkertest", Tester, HemmedBunker.Location + FirstOffset)
	Trigger.AfterDelay(SettleDelay, function()
		Enter(case, tank, HemmedBunker, function()
			local friends = RingOf(HemmedBunker, Tester)
			Trigger.AfterDelay(OrderDelay, function()
				local order = tank.ClickAt(HemmedBunker.Location + AwayOffset)
				if order ~= "Move" then
					TestMap.Report(case, false, "a click on a cell gave " .. tostring(order))
					return
				end

				TestMap.Poll(1, RingDelay, function() return IsOutside(tank, HemmedBunker.CenterPosition) end, function()
					Utils.Do(friends, Remove)
					Remove(tank)
					TestMap.Report(case, true, "a tank of its own side made way, and the tank came out")
					onDone()
				end, function() TestMap.Report(case, false, "no tank of its own side made way") end)
			end)
		end)
	end)
end

-- A tank whose bunker Enemy takes has no bunker to wait in, and yet no way out while busy tanks stand all around. It
-- waits on its cell, and has them make way once they are idle. The bunker is hemmed-in's.
RunRingedInTaken = function(onDone)
	local case = "ringed-in-taken"
	TestMap.Look(HemmedBunker.Location)

	local tank = CreateHoldingFire("bunkertest", Tester, HemmedBunker.Location + FirstOffset)
	Trigger.AfterDelay(SettleDelay, function()
		Enter(case, tank, HemmedBunker, function()
			local friends = RingOf(HemmedBunker, Tester, RingDelay)
			Trigger.AfterDelay(OrderDelay, function()
				HemmedBunker.Owner = Enemy
				Trigger.AfterDelay(RingDelay / 2, function()
					if tank.Bunker ~= nil or tank.Location ~= HemmedBunker.Location then
						TestMap.Report(case, false, "the ring didn't keep the tank on the cell of Enemy's bunker, which "
							.. "shows nothing")
						return
					end

					WhenOutside(case, tank, HemmedBunker.CenterPosition, function()
						Utils.Do(friends, Remove)
						Remove(tank)
						TestMap.Report(case, true, "its bunker taken, the tank waited on its cell and came out once the "
							.. "tanks around it made way")
						onDone()
					end, "its bunker taken, the tank never got away from its cell")
				end)
			end)
		end)
	end)
end

-- A tank that waits for a way out of a bunker that isn't its side's any more has its cell to itself once that is
-- destroyed, so it needn't leave it, not even when a beam holds it meanwhile. The bunker is hemmed-in's.
RunHeldInTheRuins = function(onDone)
	local case = "held-in-the-ruins"
	TestMap.Look(HemmedBunker.Location)

	HemmedBunker.Owner = Tester
	local tank = CreateHoldingFire("bunkertest", Tester, HemmedBunker.Location + FirstOffset)
	Trigger.AfterDelay(SettleDelay, function()
		Enter(case, tank, HemmedBunker, function()
			local cell = tank.Location
			local friends = RingOf(HemmedBunker, Tester, RingDelay)
			Trigger.AfterDelay(OrderDelay, function()
				HemmedBunker.Owner = Enemy

				-- The tank waits for its way out by then, and only looks at its cell again.
				Trigger.AfterDelay(SettleDelay, function()
					local hold = tank.GrantCondition("chronodisable")
					HemmedBunker.Kill()
					Utils.Do(friends, Remove)
					Trigger.AfterDelay(HoldDelay, function()
						tank.RevokeCondition(hold)
						TestMap.Poll(1, StayWatch, function() return tank.Location ~= cell end, function()
							TestMap.Report(case, false, "let go by the beam, the tank left the cell that it has to itself")
						end, function()
							if not tank.IsIdle then
								TestMap.Report(case, false, "let go by the beam, the tank still waited")
								return
							end

							TestMap.Report(case, true, "let go by the beam, the tank stayed where its bunker had stood")
							onDone()
						end)
					end)
				end)
			end)
		end)
	end)
end

-- No way leads out between the bunkers around this one. The tank doesn't try for good, as it does when only vehicles
-- are in its way: it comes to rest on its cell and takes the next order, which the one back into its bunker shows.
RunWalledIn = function(onDone)
	local case = "walled-in"
	TestMap.Look(WalledBunker.Location)

	local tank = CreateHoldingFire("bunkertest", Tester, WalledBunker.Location + FirstOffset)
	Trigger.AfterDelay(SettleDelay, function()
		Enter(case, tank, WalledBunker, function()
			Around(WalledBunker.Location, function(cell)
				Actor.Create("natbnk", true, { Owner = Tester, Location = cell })
			end)

			Trigger.AfterDelay(OrderDelay, function()
				local order = tank.ClickAt(WalledBunker.Location + AwayOffset)
				if order ~= "Move" then
					TestMap.Report(case, false, "a click on a cell gave " .. tostring(order))
					return
				end

				TestMap.Poll(1, MoveTimeout, function() return tank.Bunker == nil and tank.IsIdle end, function()
					if tank.Location ~= WalledBunker.Location then
						TestMap.Report(case, false, "the tank found a way out, which shows nothing")
						return
					end

					Enter(case, tank, WalledBunker, function()
						TestMap.Report(case, true, "with no way out, the tank gave its move up, and a click took it back in")
						onDone()
					end)
				end, function() TestMap.Report(case, false, "with no way out, the tank never gave its move up") end)
			end)
		end)
	end)
end

-- The ground rises beside the bunker, steeper than anything drives, between it and the cell that the tank is told to go
-- to. The cells up there are free, and the nearest to where it goes, but once up it would never get down again.
RunBesideACliff = function(onDone)
	local case = "beside-a-cliff"
	TestMap.Look(CliffBunker.Location)

	local tank = CreateHoldingFire("bunkertest", Tester, CliffBunker.Location + FirstOffset)
	local cell = CliffBunker.Location + AwayOffset
	Trigger.AfterDelay(SettleDelay, function()
		Enter(case, tank, CliffBunker, function()
			local order = tank.ClickAt(cell)
			if order ~= "Move" then
				TestMap.Report(case, false, "a click on a cell gave " .. tostring(order))
				return
			end

			local isUpTheCliff = function() return tank.CenterPosition.Z > 0 end
			TestMap.Poll(1, MoveTimeout, function()
				return isUpTheCliff() or (tank.Location == cell and tank.IsIdle)
			end, function()
				if isUpTheCliff() then
					TestMap.Report(case, false, "the tank drove up the cliff beside its bunker")
					return
				end

				TestMap.Report(case, true, "the tank drove round the cliff beside its bunker to the cell beyond")
				onDone()
			end, function() TestMap.Report(case, false, "the tank never came to the cell beyond the cliff") end)
		end)
	end)
end

-- A slow tank turns about in its bunker before it drives off. A second, waiting at the bunker and ordered in over and
-- over, stays off until the first is on its way, so that the two never stand in one another.
RunNextWaits = function(onDone)
	local case = "next-waits"
	TestMap.Look(SharedBunker.Location)

	local first = CreateHoldingFire("bunkertest.slow", Tester, SharedBunker.Location + FirstOffset)
	Trigger.AfterDelay(SettleDelay, function()
		Enter(case, first, SharedBunker, function()
			local second = CreateHoldingFire("bunkertest", Tester, SharedBunker.Location - BesideOffset,
				Angle.NorthWest)
			Trigger.AfterDelay(SettleDelay, function()
				first.ClickAt(SharedBunker.Location + AwayOffset)

				local isTooNear = function()
					local gap = second.CenterPosition - first.CenterPosition
					return gap.X * gap.X + gap.Y * gap.Y < OverlapDistance * OverlapDistance
				end
				TestMap.Poll(1, MoveTimeout, function()
					if second.IsIdle and second.Bunker == nil then
						second.ClickOn(SharedBunker)
					end

					return isTooNear() or IsBunkered(second, SharedBunker)
				end, function()
					if isTooNear() then
						TestMap.Report(case, false, "the second tank drove into the first, still in the bunker")
						return
					end

					TestMap.Report(case, true, "the second tank went in only once the first was on its way out")
					onDone()
				end, function() TestMap.Report(case, false, "the bunker never took the second tank in") end)
			end)
		end)
	end)
end

WorldLoaded = function()
	Tester.Cash = StartingCash

	TestMap.Start("tank-bunker", { "built-at-yard", "enters", "full-refused", "vehicle-killed", "reaches-farther",
		"fires-harder", "fires-faster", "holds-on-attack", "leaves-on-move", "queued-move-leaves", "script-leaves",
		"script-move-leaves", "bunker-destroyed", "bunker-sold", "bunker-taken", "vehicle-controlled", "held-refuses",
		"unfinished-refuses", "gattling-inside", "not-bunkerable", "enemy-refused", "wide-bunker",
		"changed-hands-twice", "guard-leaves", "cut-off-cell", "stopped-on-its-way", "held-inside", "hemmed-in",
		"friends-make-way", "ringed-in-taken", "held-in-the-ruins", "walled-in", "beside-a-cliff", "next-waits" })
	TestMap.RunInTurn({ RunBuiltAtYard, RunEnters, RunFullRefused, RunVehicleKilled, RunReachesFarther, RunFiresHarder,
		RunFiresFaster, RunHoldsOnAttack, RunLeavesOnMove, RunQueuedMoveLeaves, RunScriptLeaves, RunScriptMoveLeaves,
		RunBunkerDestroyed, RunBunkerSold, RunBunkerTaken, RunVehicleControlled, RunHeldRefuses, RunUnfinishedRefuses,
		RunGattlingInside, RunNotBunkerable, RunEnemyRefused, RunWideBunker, RunChangedHandsTwice, RunGuardLeaves,
		RunCutOffCell, RunStoppedOnItsWay, RunHeldInside, RunHemmedIn, RunFriendsMakeWay,
		RunRingedInTaken, RunHeldInTheRuins, RunWalledIn, RunBesideACliff, RunNextWaits })
end
