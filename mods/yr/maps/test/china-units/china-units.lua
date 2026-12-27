--[[
   Regression test for China's own units and the side's bonus (docs/design/china-side.md).

   It plays itself. Run
     tools/testmaps/run_test_map.py china-units
   which starts the game on this map and prints the "TEST china-units" lines of the lua log.
   Tester plays China and Rival, its enemy, Russia. Each case sets China's type against the Soviet type it twins, in
   the same place and the same tick, and compares what the multiplier changes, never a number of the game's:
     militia      a militia costs Tester four fifths of a conscript's price;
     qilin        a Qilin tank's first hit on a Soviet power plant does 115 % of a heavy tank's;
     side-bonus   China's power plant takes 90 % of what a Soviet one takes from the same tank;
     great-wall   China's wall takes 45 % of what a Soviet wall takes, half and the side's bonus, from a
                  rocket's blast on a tank beside it: no weapon here may aim at a wall itself;
     fortress     a new Fortress tank mends in a minute what an elite Soviet super-heavy tank mends, more than a new
                  one, all at half health;
     fortress-elite  an elite Fortress tank mends no faster than a new one: promotion adds no second mending;
     thunder      a Thunder launcher reaches 120 % as far as the Soviet rocket launcher.
   First of all, picture: China's own units stand in a row for a drawn run's picture, and then go.
   A hit's damage and a price round down, so a comparison allows a slack of one point in a hundred and two points of
   health; a wall loses little to one blast, so its share shows that rounding most.
]]

Tester = Player.GetPlayer("Tester")
Rival = Player.GetPlayer("Rival")

SettleDelay = DateTime.Seconds(1)
HitTimeout = DateTime.Seconds(30)
MendTime = DateTime.Minutes(1)
PictureTimeout = DateTime.Minutes(2)
PictureDone = DateTime.Seconds(25)
StartingCash = 10000

-- Where each case puts its pair: the Soviet type at A, China's at B, each shooter four cells above its target.
CellA = CPos.New(50, 50)
CellB = CPos.New(64, 50)
ShooterOffset = CVec.New(0, -4)
-- Where a case's elite unit stands, beside its new one; and more levels than any unit has.
RankOffset = CVec.New(4, 0)
MaxLevels = 10
WallCellA = CPos.New(70, 40)
WallCellB = CPos.New(90, 40)
BarracksCell = CPos.New(56, 30)
PictureCells = {
	cnhtnk = CPos.New(52, 40), cnapoc = CPos.New(55, 40), cnv3 = CPos.New(58, 40), cne2 = CPos.New(61, 40),
}
WallCells = { CPos.New(52, 43), CPos.New(53, 43), CPos.New(54, 43), CPos.New(55, 43), CPos.New(56, 43) }

-- Whether `measured` is `percent` of `base`, within the slack of rounding at each multiplier.
IsPercentOf = function(measured, base, percent)
	return math.abs(measured * 100 - base * percent) <= base + 200
end

PercentText = function(measured, base)
	return tostring(math.floor(measured * 100 / base + 0.5)) .. " %"
end

DestroyAll = function(actors)
	for _, actor in ipairs(actors) do
		if not actor.IsDead then
			actor.Destroy()
		end
	end
end

-- Has each shooter fire on its target in the same tick and calls onHits with the damage of each target's first hit,
-- polled every tick, so both hits land as alike as the two shooters fire.
FirstHits = function(case, shooters, targets, onHits)
	local damage = { }
	for i, shooter in ipairs(shooters) do
		shooter.Attack(targets[i], false, true)
	end

	TestMap.Poll(1, HitTimeout, function()
		for i, target in ipairs(targets) do
			if damage[i] == nil and TestMap.IsHurt(target) then
				damage[i] = target.MaxHealth - target.Health
			end
		end

		return damage[1] ~= nil and damage[2] ~= nil
	end, function()
		onHits(damage[1], damage[2])
	end, function()
		TestMap.Report(case, false, "a target was never hit")
	end)
end

-- A case that sets shooters of the two types on targets of the two types, A's and B's, and expects B's first hit to
-- do `percent` of A's.
HitCase = function(case, shooterTypes, targetTypes, percent, what)
	return function(onDone)
		local targets = {
			Actor.Create(targetTypes[1], true, { Owner = Rival, Location = CellA }),
			Actor.Create(targetTypes[2], true, { Owner = Rival, Location = CellB }),
		}
		local shooters = {
			Actor.Create(shooterTypes[1], true, { Owner = Tester, Location = CellA + ShooterOffset }),
			Actor.Create(shooterTypes[2], true, { Owner = Tester, Location = CellB + ShooterOffset }),
		}

		Trigger.AfterDelay(SettleDelay, function()
			FirstHits(case, shooters, targets, function(base, measured)
				local passed = IsPercentOf(measured, base, percent)
				TestMap.Report(case, passed, what .. " " .. PercentText(measured, base) .. ", expected " .. percent .. " %")
				DestroyAll(shooters)
				DestroyAll(targets)
				if passed then
					Trigger.AfterDelay(SettleDelay, onDone)
				end
			end)
		end)
	end
end

-- Places a unit that holds its fire, so only the orders of a case shoot.
Place = function(type, owner, cell)
	local actor = Actor.Create(type, true, { Owner = owner, Location = cell, Facing = Angle.East })
	if actor.HasProperty("Stance") then
		actor.Stance = "HoldFire"
	end

	return actor
end

-- A tank of Rival's with a wall of the type beside it, east of the lane, and a rocket launcher of Tester's far down the
-- lane, whose rocket's blast reaches the wall as it reaches it in the other lane.
WallLane = function(wallType, cell)
	local lane = { wall = { } }
	lane.target = Place("htnk", Rival, cell)
	lane.shooter = Place("v3", Tester, cell + CVec.New(-12, 0))
	for y = -1, 1 do
		lane.wall[#lane.wall + 1] = Actor.Create(wallType, true, { Owner = Rival, Location = cell + CVec.New(1, y) })
	end

	return lane
end

WallLost = function(lane)
	local lost = 0
	for _, piece in ipairs(lane.wall) do
		lost = lost + piece.MaxHealth - piece.Health
	end

	return lost
end

RunGreatWall = function(onDone)
	local case = "great-wall"
	local lanes = { WallLane("nawall", WallCellA), WallLane("cnwall", WallCellB) }
	TestMap.Look(WallCellA)
	local lost = { }

	Trigger.AfterDelay(SettleDelay, function()
		for _, lane in ipairs(lanes) do
			lane.shooter.Attack(lane.target, true, true)
		end

		TestMap.Poll(1, HitTimeout, function()
			for i, lane in ipairs(lanes) do
				if lost[i] == nil and WallLost(lane) > 0 then
					lost[i] = WallLost(lane)
				end
			end

			return lost[1] ~= nil and lost[2] ~= nil
		end, function()
			local passed = IsPercentOf(lost[2], lost[1], 45)
			TestMap.Report(case, passed, "China's wall took " .. PercentText(lost[2], lost[1]) .. ", expected 45 %")
			for _, lane in ipairs(lanes) do
				DestroyAll({ lane.target, lane.shooter })
				DestroyAll(lane.wall)
			end
			if passed then
				Trigger.AfterDelay(SettleDelay, onDone)
			end
		end, function()
			local seen = { }
			for i, lane in ipairs(lanes) do
				seen[i] = lane.wall[1].Type .. (WallLost(lane) > 0 and " hit" or " whole")
					.. (TestMap.IsHurt(lane.target) and ", its tank hit" or ", its tank whole")
			end
			TestMap.Report(case, false, "a wall was never hit: " .. table.concat(seen, "; "))
		end)
	end)
end

RunMilitia = function(onDone)
	local case = "militia"

	local barracks = Actor.Create("cnhand", true, { Owner = Tester, Location = BarracksCell })
	Trigger.AfterDelay(SettleDelay, function()
		local before = Tester.Cash + Tester.Resources
		TestMap.Train(Tester, "cne2", case, function(militia)
			local spent = before - (Tester.Cash + Tester.Resources)
			local price = Actor.Cost("cne2")
			local passed = math.abs(spent * 100 - price * 80) <= 100
			TestMap.Report(case, passed,
				"a militia cost " .. PercentText(spent, price) .. " of a conscript's price, expected 80 %")
			DestroyAll({ militia, barracks })
			if passed then
				Trigger.AfterDelay(SettleDelay, onDone)
			end
		end)
	end)
end

-- Four super-heavy tanks at half health, a Soviet and a China one of each rank, and what each mends in a minute.
RunFortress = function(onDone)
	local tanks = {
		soviet = Actor.Create("apoc", true, { Owner = Tester, Location = CellA }),
		sovietElite = Actor.Create("apoc", true, { Owner = Tester, Location = CellA + RankOffset }),
		china = Actor.Create("cnapoc", true, { Owner = Tester, Location = CellB }),
		chinaElite = Actor.Create("cnapoc", true, { Owner = Tester, Location = CellB + RankOffset }),
	}
	tanks.sovietElite.GiveLevels(MaxLevels, true)
	tanks.chinaElite.GiveLevels(MaxLevels, true)

	Trigger.AfterDelay(SettleDelay, function()
		local start = { }
		for name, tank in pairs(tanks) do
			tank.Health = math.floor(tank.MaxHealth / 2)
			start[name] = tank.Health
		end

		Trigger.AfterDelay(MendTime, function()
			local gain = { }
			for name, tank in pairs(tanks) do
				gain[name] = tank.Health - start[name]
			end

			local asElite = gain.china > gain.soviet and IsPercentOf(gain.china, gain.sovietElite, 100)
			TestMap.Report("fortress", asElite, "a new Fortress tank mended "
				.. PercentText(gain.china, gain.sovietElite)
				.. " of what an elite Soviet super-heavy tank mended in a minute, expected 100 %, and "
				.. (gain.china > gain.soviet and "more" or "no more") .. " than a new one")
			local once = IsPercentOf(gain.chinaElite, gain.china, 100)
			TestMap.Report("fortress-elite", once, "an elite Fortress tank mended "
				.. PercentText(gain.chinaElite, gain.china)
				.. " of what a new one mended in a minute, expected 100 %: its mending is the elite one")
			DestroyAll({ tanks.soviet, tanks.sovietElite, tanks.china, tanks.chinaElite })
			if asElite and once then
				Trigger.AfterDelay(SettleDelay, onDone)
			end
		end)
	end)
end

RunThunder = function(onDone)
	local case = "thunder"
	local soviet = Actor.Create("v3", true, { Owner = Tester, Location = CellA })
	local china = Actor.Create("cnv3", true, { Owner = Tester, Location = CellB })

	local passed = soviet.MaxRange > 0 and IsPercentOf(china.MaxRange, soviet.MaxRange, 120)
	TestMap.Report(case, passed, "the Thunder launcher reaches " .. PercentText(china.MaxRange, soviet.MaxRange)
		.. " as far as the Soviet rocket launcher, expected 120 %")
	DestroyAll({ soviet, china })
	if passed then
		Trigger.AfterDelay(SettleDelay, onDone)
	end
end

-- First, while nothing else stands on the map: China's own units in a row for a drawn run's picture, taken before
-- PictureDone. They go before the other cases, whose targets the launcher would otherwise shoot at.
RunPicture = function(onDone)
	TestMap.Look(PictureCells.cnapoc)
	local shown = { }
	for type, cell in pairs(PictureCells) do
		shown[#shown + 1] = Actor.Create(type, true, { Owner = Tester, Location = cell, Facing = Angle.South })
	end
	for _, cell in ipairs(WallCells) do
		shown[#shown + 1] = Actor.Create("cnwall", true, { Owner = Tester, Location = cell })
	end

	TestMap.WaitFor("picture", function() return DateTime.GameTime > PictureDone end, PictureTimeout, function()
		TestMap.Report("picture", true, "the game went on past the picture's time")
		DestroyAll(shown)
		TestMap.Look(CellA)
		Trigger.AfterDelay(SettleDelay, onDone)
	end, "the game didn't go on past the picture's time")
end

WorldLoaded = function()
	TestMap.Start("china-units",
		{ "picture", "militia", "qilin", "side-bonus", "great-wall", "fortress", "fortress-elite", "thunder" })
	Tester.Cash = StartingCash

	-- Build doesn't work in the first tick.
	Trigger.AfterDelay(1, function()
		TestMap.RunInTurn({
			RunPicture,
			RunMilitia,
			HitCase("qilin", { "htnk", "cnhtnk" }, { "napowr", "napowr" }, 115, "the Qilin tank's hit did"),
			HitCase("side-bonus", { "htnk", "htnk" }, { "napowr", "cnpowr" }, 90, "China's power plant took"),
			RunGreatWall,
			RunFortress,
			RunThunder
		})
	end)
end
