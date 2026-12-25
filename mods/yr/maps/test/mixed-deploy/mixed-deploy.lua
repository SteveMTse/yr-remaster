--[[
   Copyright (c) The OpenRA Developers and Contributors
   This file is part of OpenRA, which is free software. It is made
   available to you under the terms of the GNU General Public License
   as published by the Free Software Foundation, either version 3 of
   the License, or (at your option) any later version. For more
   information, see COPYING.

   The deploy button with a selection of which some have deployed: the original deploys the others, where the
   engine's button would toggle each and swap them (D-401). The map's InterfaceSteps press the button twice, as a
   player does, once the script has deployed one rifleman of three and selected all three with an empty IFV, whose
   deploy order unloads and is no toggle: it must neither make the selection mixed nor keep the riflemen deployed.
   The cases, in order:
   - mixed-deploys-the-rest: after the first press all three stand deployed;
   - all-deployed-undeploys: after the second, all three have stood up again, and said they were undeploying on
     the way (D-404).
]]

Tester = Player.GetPlayer("Tester")

Cells = { CPos.New(40, 6), CPos.New(42, 6), CPos.New(44, 6) }
TransportCell = CPos.New(42, 9)

-- Deploying takes a rifleman well under this.
DeployTimeout = DateTime.Seconds(5)

-- The first press comes at tick 150 and the second six seconds later (rules.yaml's InterfaceSteps, whose waits are
-- milliseconds of the clock): each case waits for its press and the deploy, at the map's default speed.
PressTimeout = DateTime.Seconds(12)

Riflemen = { }

AllAre = function(state)
	for _, rifleman in ipairs(Riflemen) do
		if rifleman.DeployState ~= state then
			return false
		end
	end

	return true
end

Describe = function()
	local states = { }
	for i, rifleman in ipairs(Riflemen) do
		states[i] = rifleman.DeployState
	end

	return table.concat(states, ", ")
end

RunAllDeployedUndeploys = function()
	local sawUndeploying = false
	TestMap.Poll(1, PressTimeout, function()
		for _, rifleman in ipairs(Riflemen) do
			sawUndeploying = sawUndeploying or rifleman.DeployState == "Undeploying"
		end

		return AllAre("Undeployed")
	end, function()
		TestMap.Report("all-deployed-undeploys", sawUndeploying, sawUndeploying and "the second press stood all three up"
			or "all three stood up without saying they were undeploying")
	end, function()
		TestMap.Report("all-deployed-undeploys", false, "after the second press: " .. Describe())
	end)
end

RunMixedDeploysTheRest = function()
	TestMap.Poll(1, PressTimeout, function() return AllAre("Deployed") end, function()
		TestMap.Report("mixed-deploys-the-rest", true, "the first press deployed the two that stood")
		RunAllDeployedUndeploys()
	end, function()
		TestMap.Report("mixed-deploys-the-rest", false, "after the first press: " .. Describe())
	end)
end

WorldLoaded = function()
	TestMap.Start("mixed-deploy", { "mixed-deploys-the-rest", "all-deployed-undeploys" })

	for i, cell in ipairs(Cells) do
		Riflemen[i] = Actor.Create("e1", true, { Owner = Tester, Location = cell, Facing = Angle.East })
	end

	local transport = Actor.Create("fv", true, { Owner = Tester, Location = TransportCell, Facing = Angle.East })
	Camera.Position = Map.CenterOfCell(Cells[2])
	Riflemen[1].OrderDeploy()
	TestMap.Poll(1, DeployTimeout, function() return Riflemen[1].DeployState == "Deployed" end, function()
		Riflemen[1].Select()
		Riflemen[2].AddToSelection()
		Riflemen[3].AddToSelection()
		transport.AddToSelection()
		RunMixedDeploysTheRest()
	end, function()
		TestMap.Report("mixed-deploys-the-rest", false, "the first rifleman didn't deploy by itself")
	end)
end
