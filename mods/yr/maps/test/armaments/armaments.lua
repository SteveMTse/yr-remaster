--[[
   Regression test for the weapons that upstream's units lack (rules/armaments.yaml, and the IFV's in
   rules/allied-vehicles.yaml): those a unit fires once it is elite, the chrono commando's own gun, a freed slave's
   shovel, the deployed slave miner's gun, and those that the Guardian GI, the initiate and the virus give the IFV they
   ride in.

   It plays itself. Run
     tools/testmaps/run_test_map.py armaments
   which starts the game on this map and prints the "TEST armaments" lines of the lua log.
   On this map the weapons under test harm what they hit, and those they take the place of don't. Each case has two
   shooters of one type, each told to attack a target of its own: one that must fire the new weapon, elite or with its
   passenger, and one that mustn't, neither elite nor with a passenger. The case passes once the first target has been
   hurt and, some time later, the second one still hasn't. The chrono commando, the slave and the slave miner have
   theirs from the start, so they have no second shooter.
   All cases run at once. The camera looks at the middle of them, so a run can also be watched.
]]

Tester = Player.GetPlayer("Tester")
Enemy = Player.GetPlayer("Enemy")

-- Two promotions make a unit elite.
EliteLevels = 2

-- Actors a script creates join the world only at the end of the tick; a chopper lands and unfolds its gun in less than
-- the longer delay.
SettleDelay = DateTime.Seconds(1)
DeployDelay = DateTime.Seconds(10)

-- An aircraft that starts beside its target flies off and comes back to it well within this.
HitTimeout = DateTime.Seconds(60)

-- Every weapon here reloads in less, so a shooter that hasn't harmed its target by then fires a harmless weapon.
ControlDelay = DateTime.Seconds(10)

-- The cases, one beside another. A shooter that Flies starts in the air. Each shoots at the target type named, or else
-- the plain one, from the distance named, or else three cells.
Cases = {
	{ Name = "flak-track", Type = "htk" },
	{ Name = "flak-track-air", Type = "htk", Target = "target.air" },
	{ Name = "scorpion", Type = "hyd" },
	{ Name = "scorpion-air", Type = "hyd", Target = "target.air" },
	{ Name = "aegis", Type = "aegis", Target = "target.air" },
	{ Name = "dolphin", Type = "dlph", Target = "target.sea" },
	{ Name = "squid", Type = "sqd", Target = "target.sea", Distance = 1 },
	{ Name = "nighthawk", Type = "shad", Flies = true },
	{ Name = "chopper", Type = "schp", Flies = true },
	{ Name = "chopper-landed", Type = "schp", Flies = true, Deploys = true, Distance = 5 },
	{ Name = "harrier", Type = "orca", Flies = true },
	{ Name = "black-eagle", Type = "beag", Flies = true },
	{ Name = "chrono-commando", Type = "ccomand", NoControl = true },
	{ Name = "freed-slave", Type = "slav", NoControl = true },
	{ Name = "deployed-miner", Type = "yarefn", NoControl = true, Distance = 6 },
	{ Name = "ifv-guardian", Type = "fv", Passenger = "ggi" },
	{ Name = "ifv-initiate", Type = "fv", Passenger = "init" },
	{ Name = "ifv-virus", Type = "fv", Passenger = "virus", Target = "target.soldier" },
}

-- Two rows of cases, sixteen cells apart, each with its second shooters eight cells beside the first. A cell (x, y) is
-- on this isometric map where x is at least y + 2 and x + y lies between 1 and 144.
CasesPerRow = 9
CellOf = function(index)
	local column = (index - 1) % CasesPerRow
	local row = math.floor((index - 1) / CasesPerRow)

	return CPos.New(32 + 12 * column, 4 - 16 * row)
end

CreateAt = function(type, owner, cell, flies)
	if not flies then
		return CreateHoldingFire(type, owner, cell)
	end

	local above = Map.CenterOfCell(cell) + WVec.New(0, 0, Actor.CruiseAltitude(type))
	local actor = Actor.Create(type, true, { Owner = owner, CenterPosition = above, Facing = Angle.East })
	actor.Stance = "HoldFire"

	return actor
end

-- Creates a shooter and its target and has the one attack the other; returns the target. The shooter is as the case
-- asks, unless it is the second one.
SetUp = function(case, cell, isControl)
	local shooter = CreateAt(case.Type, Tester, cell, case.Flies)
	local targetCell = cell + CVec.New(case.Distance or 3, 0)
	local target = CreateAt(case.Target or "target", Enemy, targetCell, case.Target == "target.air")

	if case.Passenger and not isControl then
		shooter.LoadPassenger(Actor.Create(case.Passenger, false, { Owner = Tester }))
	end

	Trigger.AfterDelay(SettleDelay, function()
		if not case.Passenger and not case.NoControl and not isControl then
			shooter.GiveLevels(EliteLevels, true)
		end

		if case.Deploys then
			shooter.OrderDeploy()
		end
	end)

	Trigger.AfterDelay(case.Deploys and DeployDelay or SettleDelay + 1, function()
		shooter.Attack(target)
	end)

	return target
end

Hurt = function(target)
	return target.IsDead or target.Health < target.MaxHealth
end

Run = function(case, cell)
	local target = SetUp(case, cell, false)
	local control
	if not case.NoControl then
		control = SetUp(case, cell + CVec.New(0, -8), true)
	end

	TestMap.WaitFor(case.Name, function() return Hurt(target) end, HitTimeout, function()
		Trigger.AfterDelay(ControlDelay, function()
			if control and Hurt(control) then
				TestMap.Report(case.Name, false, "the second " .. case.Type .. " fired the new weapon too")
			else
				TestMap.Report(case.Name, true, "the " .. case.Type .. " fired the new weapon")
			end
		end)
	end, "the " .. case.Type .. " never harmed its target")
end

WorldLoaded = function()
	local names = { }
	for _, case in ipairs(Cases) do
		names[#names + 1] = case.Name
	end

	TestMap.Start("armaments", names)
	TestMap.Look(CPos.New(74, -8))
	for index, case in ipairs(Cases) do
		Run(case, CellOf(index))
	end
end
