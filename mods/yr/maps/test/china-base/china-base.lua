--[[
   Regression test for the China side's country, MCV and build list (docs/design/china-side.md; player.yaml and the
   china-*.yaml rules): a player of the China country has its side's prerequisite alone; its MCV unfolds into the
   side's construction yard, which offers China's buildings and none of another side's; with China's whole base,
   the player's queues offer every China twin and none of the Soviet types they twin; and a Soviet player who holds
   China's barracks and war factory builds what asks for those buildings alone, but not what asks for the China
   country.

   It plays itself. Run
     tools/testmaps/run_test_map.py china-base
   which starts the game on this map and prints the "TEST china-base" lines of the lua log.
   Tester, of the China country, plays; Rival, of the Russian country, holds buildings but plays no part:
     country      Tester's country is china, and it has the prerequisite player.china but no other side's;
     deploy       China's MCV unfolds into China's construction yard, which gives Tester structures.china but not
                  structures.soviets;
     yard-offers  with only that yard, Tester's queues offer China's power plant, and no side's other power plant;
     whole-list   with China's base created about the yard, Tester's queues offer every China twin and none of the
                  Soviet types they twin;
     sold         China's power plant, sold, lets out China's conscripts and no Soviet one (the map's rules give
                  China's crew a divisor of their own, so the case doesn't hang on the import);
     captured     Rival, given a Soviet yard and handed Tester's second barracks and war factory, is offered China's
                  tank and conscript, which ask for those buildings alone, but not China's dog or engineer, which
                  ask for the China country, nor China's power plant, which asks for China's yard.
   The cases run one after another, and a failed case ends the run; every case without a verdict then fails as not
   run. The camera looks at each case's place, so a run can also be watched, and comes back to China's base at the
   end, where the map's rules take the picture china-base, which a drawn run keeps:
     picture      the game went on past the picture's time.
]]

Tester = Player.GetPlayer("Tester")
Rival = Player.GetPlayer("Rival")

StartingCash = 100000

-- A cell is on this isometric map only where its x is well above its y, and water covers the cells from x 92 to
-- x 104 between y 4 and y 36. Tester's base stands about its yard, Rival's apart from it.
YardCell = CPos.New(70, 20)
BaseCells = {
	cnpowr = CPos.New(64, 20),
	cnrefn = CPos.New(70, 25),
	cnhand = CPos.New(74, 25),
	cnweap = CPos.New(64, 25),
	cnradr = CPos.New(76, 20),
	cndept = CPos.New(64, 30),
	cntech = CPos.New(70, 30),
	cnyard = CPos.New(96, 20),
}
RivalYardCell = CPos.New(50, 40)
HandedCells = {
	cnhand = CPos.New(56, 40),
	cnweap = CPos.New(50, 45),
}

-- Each China twin by the Soviet type it twins (china-structures.yaml, china-infantry.yaml, china-vehicles.yaml and
-- china-naval.yaml).
Twins = {
	nacnst = "cncnst", napowr = "cnpowr", nahand = "cnhand", narefn = "cnrefn", naweap = "cnweap",
	naradr = "cnradr", nadept = "cndept", natech = "cntech", nayard = "cnyard", naindp = "cnindp",
	nanrct = "cnnrct", nawall = "cnwall", nabnkr = "cnbnkr", naflak = "cnflak", nalasr = "cnlasr",
	tesla = "cntesla", namisl = "cnmisl", nairon = "cniron",
	e2 = "cne2", flakt = "cnflakt", shk = "cnshk", ivan = "cnivan", boris = "cnboris", dog = "cndog",
	sengineer = "cnsengineer",
	harv = "cnharv", smcv = "cnsmcv", htnk = "cnhtnk", apoc = "cnapoc", v3 = "cnv3", htk = "cnhtk",
	dron = "cndron", zep = "cnzep", schp = "cnschp",
	sub = "cnsub", hyd = "cnhyd", dred = "cndred", sapc = "cnsapc", sqd = "cnsqd",
}

-- The construction yard is no player's to build: only its MCV makes one.
NotBuilt = { cncnst = true }

SettleDelay = DateTime.Seconds(1)

-- The rules' steps take the picture twenty seconds in; saving it takes up to twenty more in the Mac's own window.
PictureDone = DateTime.Seconds(30)
PictureTimeout = DateTime.Seconds(50)
TransformTimeout = DateTime.Seconds(30)
SoldTimeout = DateTime.Seconds(20)
GrantTimeout = DateTime.Seconds(10)

-- The first of the player's actors of the type within two cells of cell in both x and y, or nil.
local function FindNear(player, type, cell)
	for _, actor in ipairs(player.GetActorsByType(type)) do
		if math.abs(actor.Location.X - cell.X) <= 2 and math.abs(actor.Location.Y - cell.Y) <= 2 then
			return actor
		end
	end

	return nil
end

-- The types of the list, in a fixed order, that the player's queues offer, or don't when offered is false.
local function Offered(player, types, offered)
	local found = { }
	for _, type in ipairs(types) do
		if player.CanBuild(type) == offered then
			found[#found + 1] = type
		end
	end

	table.sort(found)
	return found
end

local function SortedTwins()
	local soviets = { }
	local china = { }
	for soviet, twin in pairs(Twins) do
		soviets[#soviets + 1] = soviet
		if not NotBuilt[twin] then
			china[#china + 1] = twin
		end
	end

	table.sort(soviets)
	table.sort(china)
	return soviets, china
end

local function RunCountry(onDone)
	local case = "country"

	if Tester.Faction ~= "china" then
		TestMap.Report(case, false, "Tester's country is " .. Tester.Faction)
		return
	end

	if not Tester.HasPrerequisites({ "player.china" }) then
		TestMap.Report(case, false, "Tester lacks player.china")
		return
	end

	for _, other in ipairs({ "player.soviets", "player.allies", "player.yuri" }) do
		if Tester.HasPrerequisites({ other }) then
			TestMap.Report(case, false, "Tester has " .. other)
			return
		end
	end

	TestMap.Report(case, true, "the China country, with its side's prerequisite alone")
	onDone()
end

local function RunDeploy(onDone)
	local case = "deploy"

	TestMap.Look(YardCell)
	if Tester.HasPrerequisites({ "structures.china" }) then
		TestMap.Report(case, false, "Tester had structures.china before its yard stood")
		return
	end

	local mcv = Actor.Create("cnsmcv", true, { Owner = Tester, Location = YardCell })
	Trigger.AfterDelay(SettleDelay, function()
		mcv.Deploy()

		local yard = nil
		TestMap.Poll(1, TransformTimeout, function()
			yard = FindNear(Tester, "cncnst", YardCell)
			return mcv.IsDead and yard ~= nil
		end, function()
			TestMap.WaitFor(case, function() return Tester.HasPrerequisites({ "structures.china" }) end, GrantTimeout,
				function()
					if Tester.HasPrerequisites({ "structures.soviets" }) then
						TestMap.Report(case, false, "China's yard gave the Soviet side's structures")
						return
					end

					TestMap.Report(case, true, "China's MCV unfolded into China's yard, which gives structures.china")
					onDone()
				end, "China's yard never gave structures.china")
		end, function()
			TestMap.Report(case, false, "China's MCV never became China's yard")
		end)
	end)
end

local function RunYardOffers(onDone)
	local case = "yard-offers"

	if not Tester.CanBuild("cnpowr") then
		TestMap.Report(case, false, "China's yard doesn't offer China's power plant")
		return
	end

	local others = Offered(Tester, { "napowr", "gapowr", "yapowr" }, true)
	if #others > 0 then
		TestMap.Report(case, false, "China's yard offers " .. table.concat(others, ", "))
		return
	end

	TestMap.Report(case, true, "China's yard offers China's power plant and no side's other one")
	onDone()
end

-- Tester's base, by type, once the whole-list case has created it.
Base = { }

local function RunWholeList(onDone)
	local case = "whole-list"

	for type, cell in pairs(BaseCells) do
		Base[type] = Actor.Create(type, true, { Owner = Tester, Location = cell })
	end

	-- A created building gives its prerequisites as it joins the world, after the script's tick.
	Trigger.AfterDelay(SettleDelay, function()
		local soviets, china = SortedTwins()
		local missing = Offered(Tester, china, false)
		if #missing > 0 then
			TestMap.Report(case, false, "China's base doesn't offer " .. table.concat(missing, ", "))
			return
		end

		local soviet = Offered(Tester, soviets, true)
		if #soviet > 0 then
			TestMap.Report(case, false, "China's base offers the Soviet " .. table.concat(soviet, ", "))
			return
		end

		TestMap.Report(case, true, "China's base offers every China twin and none of the Soviet types")
		onDone()
	end)
end

local function RunSold(onDone)
	local case = "sold"
	local plant = Base.cnpowr

	TestMap.Look(BaseCells.cnpowr)
	local before = #Tester.GetActorsByType("cne2")

	-- Sells it again each second while its build-up keeps it from selling.
	local function Sell()
		plant.Sell()
		Trigger.AfterDelay(SettleDelay, function()
			if not plant.IsDead then
				Sell()
			end
		end)
	end

	Sell()
	TestMap.WaitFor(case, function() return plant.IsDead end, SoldTimeout, function()
		Trigger.AfterDelay(SettleDelay, function()
			local crew = #Tester.GetActorsByType("cne2") - before
			if crew < 1 then
				TestMap.Report(case, false, "the sold power plant let out no China conscript")
				return
			end

			if #Tester.GetActorsByType("e2") > 0 then
				TestMap.Report(case, false, "the sold power plant let out a Soviet conscript")
				return
			end

			TestMap.Report(case, true, "the sold power plant let out " .. crew .. " China conscripts and no Soviet one")
			onDone()
		end)
	end, "the power plant was never sold")
end

-- The handed buildings are born Tester's, of the China country, and change hands as a capture changes them.
local function RunCaptured(onDone)
	local case = "captured"

	TestMap.Look(RivalYardCell)
	Actor.Create("nacnst", true, { Owner = Rival, Location = RivalYardCell })
	for type, cell in pairs(HandedCells) do
		local building = Actor.Create(type, true, { Owner = Tester, Location = cell })
		building.Owner = Rival
	end

	Trigger.AfterDelay(SettleDelay, function()
		local missing = Offered(Rival, { "cnhtnk", "cne2", "napowr" }, false)
		if #missing > 0 then
			TestMap.Report(case, false, "Rival isn't offered " .. table.concat(missing, ", "))
			return
		end

		local wrong = Offered(Rival, { "cndog", "cnsengineer", "cnpowr" }, true)
		if #wrong > 0 then
			TestMap.Report(case, false, "Rival is offered " .. table.concat(wrong, ", "))
			return
		end

		TestMap.Report(case, true, "Rival builds what China's buildings alone allow, and nothing of China's country")
		onDone()
	end)
end

local function RunPicture()
	TestMap.Look(YardCell)
	TestMap.WaitFor("picture", function() return DateTime.GameTime > PictureDone end, PictureTimeout, function()
		TestMap.Report("picture", true, "the game went on past the picture's time")
	end, "the game didn't go on past the picture's time")
end

WorldLoaded = function()
	TestMap.Start("china-base", { "country", "deploy", "yard-offers", "whole-list", "sold", "captured", "picture" })

	Tester.Cash = StartingCash
	Rival.Cash = StartingCash

	-- Build doesn't work in the first tick.
	Trigger.AfterDelay(1, function()
		TestMap.RunInTurn({
			RunCountry,
			RunDeploy,
			RunYardOffers,
			RunWholeList,
			RunSold,
			RunCaptured,
			RunPicture
		})
	end)
end
