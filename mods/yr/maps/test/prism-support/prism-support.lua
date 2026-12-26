--[[
   Prism towers supporting each other (AttackPrismTower, D-419). A tower fires at a sturdy target; the damage of its
   first shot is measured alone, then with supporters around it, which stand out of the target's reach. The rules give
   the test's own numbers: each supporter adds half, a shot takes two at most, a supporter rests four seconds. Cases:
     lone    a tower alone hits the target
     one     one supporter adds half to the shot
     cap     of three supporters, only two add to it
     far     a tower beyond the support reach adds nothing
     ally    an ally's tower adds nothing
     busy    a tower attacking a target of its own adds nothing
     rest    a tower that has just supported holds its fire for the rest it takes
     again   a tower supported once is supported again on a later shot, once its supporter has rested
]]

local Firing = CPos.New(100, -82)
local TargetCell = CPos.New(100, -79)
local Near = { CPos.New(100, -87), CPos.New(102, -86), CPos.New(98, -86) }
local Far = CPos.New(100, -90)
local BusyTargetCell = CPos.New(100, -91)
local Timeout = DateTime.Seconds(60)

-- The test's own numbers, as its rules set them.
local SupportModifier = 50
local SupportDelay = 100

local tester
local friend
local enemy
local lone
local scene = { }

local function Clear()
	Utils.Do(scene, function(actor)
		if not actor.IsDead then
			actor.Destroy()
		end
	end)
	scene = { }
end

local function Place(type, owner, cell)
	local actor = Actor.Create(type, true, { Owner = owner, Location = cell })
	scene[#scene + 1] = actor
	return actor
end

-- Sets up a scene of the firing tower, a target and whatever `setup` adds, and gives the damage of the target's first
-- hit, with the tick it came, to `onHit`. The scene is cleared before the next one starts.
local function FirstHit(case, setup, onHit)
	Clear()
	Trigger.AfterDelay(5, function()
		local target = Place("amcv", enemy, TargetCell)
		local hit = false
		Trigger.OnDamaged(target, function(_, _, damage)
			if not hit and damage > 0 then
				hit = true
				onHit(damage, DateTime.GameTime)
			end
		end)
		setup()
		Place("atesla", tester, Firing)
		Trigger.AfterDelay(Timeout, function()
			if not hit then
				TestMap.Report(case, false, "the firing tower never hit the target")
			end
		end)
	end)
end

-- The damage of a shot as a percentage of a lone one's, so that the log shows no value of the original's weapon.
local function Expect(case, supporters, damage, what)
	local wanted = 100 + supporters * SupportModifier
	local got = math.floor(damage * 100 / lone + 0.5)
	TestMap.Report(case, math.abs(got - wanted) <= 1,
		what .. ": the shot did " .. got .. "% of a lone shot's damage, and " .. wanted .. "% was wanted")
end

local Scenes

local function Next(index)
	local nextScene = Scenes[index]
	if nextScene then
		nextScene(function() Next(index + 1) end)
	else
		Clear()
	end
end

Scenes = {
	function(onDone)
		FirstHit("lone", function() end, function(damage)
			lone = damage
			TestMap.Report("lone", damage > 0, "a lone tower's shot hit the target")
			onDone()
		end)
	end,

	-- One supporter, which then rests: a target set by it at once must wait out its rest before it is hit.
	function(onDone)
		local supporter
		FirstHit("one", function() supporter = Place("atesla", tester, Near[1]) end, function(damage, shotAt)
			Expect("one", 1, damage, "one supporter")
			local busy = Place("amcv", enemy, BusyTargetCell)
			local hit = false
			Trigger.OnDamaged(busy, function(_, attacker)
				if not hit and attacker == supporter then
					hit = true
					local waited = DateTime.GameTime - shotAt
					TestMap.Report("rest", waited >= SupportDelay - 20, "the supporter fired again " .. waited
						.. " ticks after the supported shot, of a rest of " .. SupportDelay .. " from its beam, which "
						.. "came at most the charge's 20 ticks before the shot")
					onDone()
				end
			end)
			Trigger.AfterDelay(Timeout, function()
				if not hit then
					TestMap.Report("rest", false, "the supporter never fired again")
					onDone()
				end
			end)
		end)
	end,

	function(onDone)
		FirstHit("cap", function()
			Utils.Do(Near, function(cell) Place("atesla", tester, cell) end)
		end, function(damage)
			Expect("cap", 2, damage, "three supporters with a cap of two")
			onDone()
		end)
	end,

	function(onDone)
		FirstHit("far", function() Place("atesla", tester, Far) end, function(damage)
			Expect("far", 0, damage, "a tower beyond the support reach")
			onDone()
		end)
	end,

	function(onDone)
		FirstHit("ally", function() Place("atesla", friend, Near[1]) end, function(damage)
			Expect("ally", 0, damage, "an ally's tower")
			onDone()
		end)
	end,

	-- After the first supported shot the target goes, and a new one comes once the supporter has rested.
	function(onDone)
		FirstHit("again", function() Place("atesla", tester, Near[1]) end, function(first, shotAt)
			if math.abs(math.floor(first * 100 / lone + 0.5) - 100 - SupportModifier) > 1 then
				Expect("again", 1, first, "the first supported shot")
				onDone()
				return
			end

			scene[1].Destroy()
			Trigger.AfterDelay(SupportDelay + 40 - (DateTime.GameTime - shotAt), function()
				local target = Place("amcv", enemy, TargetCell)
				local hit = false
				Trigger.OnDamaged(target, function(_, _, damage)
					if not hit and damage > 0 then
						hit = true
						Expect("again", 1, damage, "the second supported shot")
						onDone()
					end
				end)
				Trigger.AfterDelay(Timeout, function()
					if not hit then
						TestMap.Report("again", false, "the firing tower never hit the second target")
						onDone()
					end
				end)
			end)
		end)
	end,

	-- The supporter's own target stands within its reach and out of the firing tower's, so that it keeps attacking it.
	function(onDone)
		FirstHit("busy", function()
			Place("amcv", enemy, BusyTargetCell)
			Place("atesla", tester, Near[1])
		end, function(damage)
			Expect("busy", 0, damage, "a tower attacking a target of its own")
			onDone()
		end)
	end,
}

WorldLoaded = function()
	tester = Player.GetPlayer("Tester")
	friend = Player.GetPlayer("Friend")
	enemy = Player.GetPlayer("Enemy")
	TestMap.Start("prism-support", { "lone", "one", "rest", "cap", "far", "ally", "again", "busy" })
	TestMap.Look(Firing)
	Next(1)
end
