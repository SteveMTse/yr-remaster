--[[
   What the mind-control and psychic-dominator test maps share: the waits that see a unit change hands, or keep it.
   A map lists it after test-map.lua, whose TestMap it uses; the maps also load drone-test.lua and chrono-test.lua
   for their players, CreateHoldingFire, the legionnaire and the delays.
]]

-- A control weapon fires once a second here and reaches six cells, past the four between a controller and its target,
-- so a controller takes its target within a second or two of its order. A unit that hasn't changed hands after this
-- never will.
TakeTimeout = DateTime.Seconds(10)

-- Long enough for a controller that could fire to have fired several times over.
RefuseDelay = DateTime.Seconds(5)

-- What became of an actor, for a failure's detail: that it died, or whose it is.
Whereabouts = function(actor)
	if actor.IsDead then
		return "it died"
	end

	return "it is " .. actor.Owner.InternalName .. "'s"
end

-- Calls onOwned once the actor is alive and the player's, looking once a second; fails the case with failure and the
-- actor's whereabouts if it isn't by TakeTimeout.
WhenOwnedBy = function(case, actor, player, onOwned, failure)
	TestMap.Poll(DateTime.Seconds(1), TakeTimeout, function() return not actor.IsDead and actor.Owner == player end,
		onOwned, function() TestMap.Report(case, false, failure .. ": " .. Whereabouts(actor)) end)
end

-- Calls onKept once RefuseDelay has gone by with the actor alive and the player's throughout, looking once a second;
-- fails the case with failure and the actor's whereabouts as soon as it isn't.
WhileOwnedBy = function(case, actor, player, onKept, failure)
	TestMap.Poll(DateTime.Seconds(1), RefuseDelay, function() return actor.IsDead or actor.Owner ~= player end,
		function() TestMap.Report(case, false, failure .. ": " .. Whereabouts(actor)) end, onKept)
end

-- Orders the controller to take the target and calls onTaken once the target is the controller's side's.
TakeThen = function(case, controller, target, onTaken)
	controller.Attack(target, true, true)
	WhenOwnedBy(case, target, controller.Owner, onTaken, "the " .. controller.Type .. " never took the " .. target.Type)
end
