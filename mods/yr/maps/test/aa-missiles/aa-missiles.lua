--[[
   Anti-aircraft missiles catching aircraft (D-420). An aircraft that flies faster than upstream's missiles takes off
   beside an Allied anti-aircraft site and flies straight away from it, several times; a missile fired at it then
   has to catch it from behind, which only one faster than the aircraft does, and one that always homes. Cases:
     caught  the site's missiles hit the aircraft on every pass
]]

local Site = CPos.New(100, -82)
local Start = CPos.New(102, -84)
local Away = CPos.New(125, -107)
local Passes = 5
local PassTime = DateTime.Seconds(15)

local tester
local enemy
local caught = 0

local function Pass(number)
	if number > Passes then
		TestMap.Report("caught", caught == Passes, "the missiles hit the aircraft on " .. caught .. " of "
			.. Passes .. " passes away from the site")
		return
	end

	local aircraft = Actor.Create("orca", true, { Owner = enemy, Location = Start })
	aircraft.Stance = "HoldFire"
	local hit = false
	Trigger.OnDamaged(aircraft, function(_, attacker)
		if not hit and attacker ~= nil and attacker.Type == "nasam" then
			hit = true
			caught = caught + 1
		end
	end)

	Trigger.AfterDelay(1, function() aircraft.Move(Away) end)
	Trigger.AfterDelay(PassTime, function()
		aircraft.Destroy()
		Trigger.AfterDelay(5, function() Pass(number + 1) end)
	end)
end

WorldLoaded = function()
	tester = Player.GetPlayer("Tester")
	enemy = Player.GetPlayer("Enemy")
	TestMap.Start("aa-missiles", { "caught" })
	TestMap.Look(Site)
	Actor.Create("nasam", true, { Owner = tester, Location = Site })
	Trigger.AfterDelay(DateTime.Seconds(3), function() Pass(1) end)
end
