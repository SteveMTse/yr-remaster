--[[
   Copyright (c) The OpenRA Developers and Contributors
   This file is part of OpenRA, which is free software. It is made
   available to you under the terms of the GNU General Public License
   as published by the Free Software Foundation, either version 3 of
   the License, or (at your option) any later version. For more
   information, see COPYING.

   The hotkeys panel's Key layout dropdown (docs/design/original-commands.md), which the map's InterfaceSteps open
   on the settings' hotkeys tab and set to the engine's layout, then back to the original's. The keys of three
   commands tell the layouts apart: deploy and follow swap D and F, and next unit has N in the original's alone.
   The cases, in order:
   - original-by-default: before the dropdown is touched, the keys are the original's;
   - openra-chosen: choosing OpenRA gives the engine's keys;
   - original-chosen: choosing Original gives the original's back.
]]

Original = { Deploy = "D", Guard = "F", NextUnit = "N" }
OpenRA = { Deploy = "F", Guard = "D", NextUnit = "" }

-- Each choice comes about three seconds of the clock after the last (rules.yaml's InterfaceSteps).
ChoiceTimeout = DateTime.Seconds(15)

Describe = function()
	return "deploy " .. Controls.KeyOf("Deploy") .. ", follow " .. Controls.KeyOf("Guard") .. ", next unit "
		.. Controls.KeyOf("NextUnit")
end

Are = function(layout)
	for hotkey, key in pairs(layout) do
		if Controls.KeyOf(hotkey) ~= key then
			return false
		end
	end

	return true
end

WaitForLayout = function(case, layout, detail, onDone)
	TestMap.Poll(1, ChoiceTimeout, function() return Are(layout) end, function()
		TestMap.Report(case, true, detail)
		if onDone then
			onDone()
		end
	end, function()
		TestMap.Report(case, false, Describe())
	end)
end

WorldLoaded = function()
	TestMap.Start("hotkey-layouts", { "original-by-default", "openra-chosen", "original-chosen" })
	TestMap.Report("original-by-default", Are(Original), Describe())
	WaitForLayout("openra-chosen", OpenRA, "the engine's keys", function()
		WaitForLayout("original-chosen", Original, "the original's keys again")
	end)
end
