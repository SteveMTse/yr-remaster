--[[
   What the self-checking test maps in mods/yr/maps/test/ share.

   A test map lists this script before its own:
     LuaScript:
       Scripts: yr|scripts/test-map.lua, <map>.lua

   The map calls TestMap.Start once from WorldLoaded, with its name and the names of its cases;
   every case reports one verdict, and the first verdict for a case is the one that counts.
   The lines it prints are what the test runner reads from lua.log:
     TEST <map> started
     TEST <map> <case>: PASS (<detail>)        or FAIL (<detail>)
     TEST <map> done                           once every case has a verdict
]]

TestMap = { }

-- Remembers which map is running and which cases it expects, so Report can print the lines.
TestMap.Start = function(name, cases)
	TestMap.Name = name
	TestMap.Cases = cases
	TestMap.Results = { }
	print("TEST " .. name .. " started")
end

-- A case reports once: its first verdict is the one that counts. The last verdict prints done.
TestMap.Report = function(case, passed, detail)
	if TestMap.HasResult(case) then
		return
	end

	TestMap.Results[case] = passed
	local verdict = "FAIL"
	if passed then
		verdict = "PASS"
	end

	print("TEST " .. TestMap.Name .. " " .. case .. ": " .. verdict .. " (" .. detail .. ")")

	for _, name in ipairs(TestMap.Cases) do
		if not TestMap.HasResult(name) then
			return
		end
	end

	print("TEST " .. TestMap.Name .. " done")
end

-- True once the case has a verdict.
TestMap.HasResult = function(case)
	return TestMap.Results[case] ~= nil
end

-- So a run can be watched.
TestMap.Look = function(cell)
	Camera.Position = Map.CenterOfCell(cell)
end
