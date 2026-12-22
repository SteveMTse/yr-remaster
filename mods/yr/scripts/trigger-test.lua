--[[
   What the test maps for a mission's triggers share: they count how often each trigger springs, and play a case as
   steps, each of which says how often its triggers must have sprung by its end. Each lists this script before its own:
     LuaScript:
       Scripts: yr|scripts/test-map.lua, yr|scripts/trigger-test.lua, <map>.lua
   A map calls Watch for the triggers of a case beside the case, so that they are counted from the start.
]]

-- A step that takes longer than this fails its case.
SceneTimeout = DateTime.Minutes(1)

-- A trigger looks at what happened on the next tick, so whatever springs does so within this.
local SettleDelay = 10

-- When each trigger sprang, every time.
Springs = { }

-- Has the script keep count of triggers from the start. Each case names its own.
Watch = function(...)
	for _, trigger in ipairs({ ... }) do
		Springs[trigger] = { }
		Mission.OnSprung(trigger, function()
			table.insert(Springs[trigger], DateTime.GameTime)
		end)
	end
end

-- When a trigger sprang. One that no case watches is a slip in the map's script, and no failure of the game's.
local function SpringsOf(trigger)
	return Springs[trigger] or error("no case watches the trigger " .. trigger)
end

-- Whether a trigger springs on this very tick. One whose tag repeats does so on every tick while its events are met.
IsSpringing = function(trigger)
	local springs = SpringsOf(trigger)
	return springs[#springs] == DateTime.GameTime
end

-- Which of the triggers haven't sprung as often as expected by now; nil if all have.
local function FindWrong(expected)
	local wrong = { }
	for trigger, times in pairs(expected) do
		local sprang = #SpringsOf(trigger)
		if sprang ~= times then
			table.insert(wrong, trigger .. " sprang " .. sprang .. " times, not " .. times)
		end
	end

	table.sort(wrong)
	if #wrong > 0 then
		return table.concat(wrong, ", ")
	end
end

-- Plays the steps of a case one after the other. A step's fields, of which only the first is needed:
--   After     what has happened by its end, in words;
--   Act       has it happen;
--   Until     says when it has;
--   Sprang    how often each of the case's triggers must have sprung soon after that;
--   Holds     what else must be so then.
PlaySteps = function(case, steps)
	local moments = { }

	local function PlayFrom(i)
		local step = steps[i]
		if step == nil then
			TestMap.Report(case, true, "as expected after " .. table.concat(moments, ", after "))
			return
		end

		local function Judge()
			local wrong = FindWrong(step.Sprang or { })
			if wrong ~= nil then
				TestMap.Report(case, false, "after " .. step.After .. ": " .. wrong)
			elseif step.Holds ~= nil and not step.Holds() then
				TestMap.Report(case, false, "after " .. step.After .. " things aren't as they should be")
			else
				table.insert(moments, step.After)
				PlayFrom(i + 1)
			end
		end

		if step.Act ~= nil then
			step.Act()
		end

		TestMap.Poll(1, SceneTimeout, step.Until or function() return true end, function()
			Trigger.AfterDelay(SettleDelay, Judge)
		end, function()
			TestMap.Report(case, false, "it never came to " .. step.After)
		end)
	end

	PlayFrom(1)
end
