--[[
   What the test maps of the cheats share (docs/design/cheats.md): the case "spares", in which the enemy's fire hits
   Tester's heavy tank and power plant, the map's actors Spared and Plant, and god mode leaves both unharmed. Each map
   calls CountHits as its world loads, sets its enemy tanks ShooterA and ShooterB on the targets, and lists the script
   after test-map.lua:
     LuaScript:
       Scripts: yr|scripts/test-map.lua, yr|scripts/cheats-test.lua, <map>.lua
]]

-- The tanks fire for this long before a spared target is looked at.
FireTime = DateTime.Seconds(5)

-- How often weapons have hit each of Tester's targets: a harmless hit still counts.
Hits = { Spared = 0, Plant = 0 }

CountHits = function()
	Trigger.OnDamaged(Spared, function() Hits.Spared = Hits.Spared + 1 end)
	Trigger.OnDamaged(Plant, function() Hits.Plant = Hits.Plant + 1 end)
end

-- The enemy's tanks sleep, as the maps have them, so that they do only what they are told; each holds its fire but for
-- its target, so that it harms only what its case looks at.
SetOn = function(shooter, target)
	shooter.Stance = "HoldFire"
	shooter.Attack(target, true, true)
end

-- Sets the enemy's first tank on the heavy tank, which holds its fire so that it harms neither of them.
SetOnTank = function(tank)
	tank.Stance = "HoldFire"
	SetOn(ShooterA, tank)
end

-- Reports "spares" once the tanks set on the targets have fired for FireTime: both were hit and kept their health.
-- Calls passed if so.
Spares = function(passed)
	local healthAtStart = { Spared = Spared.Health, Plant = Plant.Health }
	Trigger.AfterDelay(FireTime, function()
		local spared = Spared.Health == healthAtStart.Spared and Plant.Health == healthAtStart.Plant
		local hit = Hits.Spared > 0 and Hits.Plant > 0
		TestMap.Report("spares", spared and hit, "the tank was hit " .. Hits.Spared .. " times and the plant "
			.. Hits.Plant .. ", and they kept their health: " .. tostring(spared))
		if spared and hit then
			passed()
		end
	end)
end
