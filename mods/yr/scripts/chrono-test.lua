--[[
   What the chrono legionnaire's two test maps share: chrono, and chrono-hold, which goes on with the hold's cases where
   chrono has no room left. Both load chrono's rules and weapons, which fix the numbers here: the targets' strengths, a
   beam's erase rate and its reload.
]]

Tester = Player.GetPlayer("Tester")
Enemy = Player.GetPlayer("Enemy")
Neutral = Player.GetPlayer("Neutral")

-- Where a lane's first target stands: four cells east of its legionnaire, well inside the beam's reach here.
TargetOffset = CVec.New(4, 0)

-- One rookie beam erases a strength of 100, which every target here has unless a case says otherwise, in this many
-- ticks: ten times the strength at the maps' 4 a tick. An elite beam takes half as long.
EraseTicks = 250

-- A beam holds its target for two of its reloads, 50 ticks here, past each shot.
HoldWindow = 50

-- Actors a script creates join the world only at the end of the tick, so a case gives its first order a second
-- after it places them.
SettleDelay = DateTime.Seconds(1)

-- Well short of EraseTicks: long enough to see that a held unit does nothing, short enough that it is still there.
HoldDelay = DateTime.Seconds(3)

-- A legionnaire four cells from its target, facing it, fires within a second of its order, and one ordered at a target
-- it can't take is idle again as soon.
OrderDelay = DateTime.Seconds(1)

-- A legionnaire of Tester's, facing east towards its lane's targets, which fires only when ordered.
CreateLegionnaire = function(cell)
	return CreateHoldingFire("cleg", Tester, cell)
end

-- Calls onMoved with the ticks it took once the actor has left its cell, looking every tick; calls onStuck once limit
-- ticks have gone by without that.
WhenMoved = function(actor, limit, onMoved, onStuck)
	local cell = actor.Location
	local start = DateTime.GameTime
	TestMap.Poll(1, limit, function() return actor.Location ~= cell end,
		function() onMoved(DateTime.GameTime - start) end, onStuck)
end

-- Kills the legionnaire, which ends its hold at once, as chrono's killed-releases shows, and calls onReleased a second
-- later.
WhenReleased = function(legionnaire, onReleased)
	legionnaire.Kill()
	Trigger.AfterDelay(DateTime.Seconds(1), onReleased)
end
