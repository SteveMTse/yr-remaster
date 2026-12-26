--[[
   The AI defending its base (D-421). A Normal AI has a construction yard, a power plant and eight soldiers standing
   at home, fewer than it sends to attack; the tester has a power plant far away. After a while, tanks of the tester's
   come in from the far side and attack the AI's power plant. Cases:
     home      the soldiers stay at home while they are too few to attack
     defended  the soldiers attack the tanks
]]

local Yard = CPos.New(81, 45)
local Plant = CPos.New(76, 52)
local SoldierCells = {
	CPos.New(86, 40), CPos.New(87, 41), CPos.New(88, 42), CPos.New(86, 42),
	CPos.New(87, 39), CPos.New(88, 40), CPos.New(89, 41), CPos.New(89, 43),
}
local TesterPlant = CPos.New(119, -101)
local HomeTime = DateTime.Seconds(40)
local TankCells = { CPos.New(66, 66), CPos.New(67, 67), CPos.New(68, 66) }

WorldLoaded = function()
	local tester = Player.GetPlayer("Tester")
	local ai = Player.GetPlayer("AI1")
	TestMap.Start("ai-defence", { "home", "defended" })
	TestMap.Look(Plant)

	-- With no money the AI trains no more soldiers, which would make a squad big enough to go.
	ai.Cash = 0

	Actor.Create("gacnst", true, { Owner = ai, Location = Yard })
	local plant = Actor.Create("gapowr", true, { Owner = ai, Location = Plant })
	local soldiers = { }
	Utils.Do(SoldierCells, function(cell)
		soldiers[#soldiers + 1] = Actor.Create("e1", true, { Owner = ai, Location = cell })
	end)
	Actor.Create("gapowr", true, { Owner = tester, Location = TesterPlant })

	local defended = false
	Trigger.AfterDelay(HomeTime, function()
		local away = Utils.Where(soldiers, function(soldier)
			if soldier.IsDead then
				return true
			end
			local offset = soldier.Location - Yard
			return offset.X * offset.X + offset.Y * offset.Y > 15 * 15
		end)
		TestMap.Report("home", #away == 0, #away .. " of the AI's " .. #soldiers .. " soldiers left its base before "
			.. "it had enough to attack")
		Utils.Do(TankCells, function(cell)
			local tank = Actor.Create("mtnk", true, { Owner = tester, Location = cell })
			Trigger.OnDamaged(tank, function(_, attacker)
				if not defended and attacker ~= nil and attacker.Owner == ai and attacker.Type == "e1" then
					defended = true
					TestMap.Report("defended", true, "the AI's soldiers came to its base's defence")
				end
			end)
			Trigger.AfterDelay(1, function() tank.Attack(plant, true, true) end)
		end)
	end)

	Trigger.AfterDelay(HomeTime + DateTime.Seconds(60), function()
		TestMap.Report("defended", defended, "the AI's soldiers never attacked the tanks that attacked its power plant")
	end)
end
