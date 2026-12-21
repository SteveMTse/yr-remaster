--[[
   Regression test for a second house that the map puts under the player's orders (docs/design/mission-player.md,
   "Houses").

   It plays itself. Run
     tools/testmaps/run_test_map.py mission-second-house
   which starts the game on this map and prints the "TEST mission-second-house" lines of the lua log.
   The player has the house Tester and commands the units of Second; Friend is a friend of both, and Foe is Second's
   enemy. triggers.yaml holds the teams, and the triggers that this script springs. The cases all run at once, each at a
   place of its own:
     box-takes-both        a box that the player drags around a tank of each selects their own and Second's, but not
                           Friend's;
     both-obey             a click sends the two off;
     friend-stays          Friend's, clicked by itself, is selected and stays where it is all the same;
     group-holds-both      a control group keeps the two, and the key for all units selects those of both houses;
     click-selects-other   with the mouse style that has one button for both, a click on a tank of the other of the two
                           houses selects it, and one on Friend's sends there what is selected, a tank or a helicopter;
     leaves-its-team       a tank of Second's whose team waits goes where the player sends it, while its mate goes on
                           with the script; it keeps the tag that the team gave it, and the team doesn't take it back,
                           though its type replaces who is lost;
     comes-home            a team of Second's calls up a soldier whom the player has sent somewhere. A controller of
                           Foe's takes him, a script gives him to Friend, and he is Second's again once the controller
                           is dead. Called up once more, he is lost to the team's tag as before, though that springs
                           only once: the new team has it anew;
     trains-for-nobody     whom the player trains in Second's barracks isn't meant for its team of another group that
                           lacks one;
     leaves-taken-over     whom a member of a team of Second's takes over doesn't join it, though its type wants that;
     builds-nothing        Second puts up nothing of its plan and spends nothing, though its production has begun.
]]

-- The actors that the map places.
-- luacheck: read globals OwnTank SecondsTank FriendsTank OwnFlyer Guest SpareSoldier FirstYuri SecondYuri CalledTank
-- luacheck: read globals SecondsBarracks

local Tester, Second, Friend = Player.GetPlayer("Tester"), Player.GetPlayer("Second"), Player.GetPlayer("Friend")

-- Who was sent to a cell stands within so many of it in the end, others being there too.
local Beside = 3

-- Long enough for a unit that obeyed to have set out.
local SettleDelay = DateTime.Seconds(6)

-- Longer than a house that builds its plan needs for its first look and for paying.
local BuildDelay = DateTime.Seconds(30)

local function IsAt(actor, cell)
	return (actor.Location - cell).Length <= Beside
end

local function After(ticks)
	local over = DateTime.GameTime + ticks
	return function() return DateTime.GameTime >= over end
end

local function IsAmong(actors, actor)
	return Utils.Any(actors, function(other) return other == actor end)
end

-- Has the player click on an actor, and says whether that is who they have selected then.
local function Pick(actor)
	Controls.Drag(actor.CenterPosition, actor.CenterPosition)
	return #Controls.Selected == 1 and Controls.Selected[1] == actor
end

-- The cases follow, in the order of the list above. They share what is selected, so each looks at that in the tick in
-- which it selects.

BoxTakesBoth = function()
	local goal, aside = CPos.New(43, -22), CPos.New(52, -2)
	local place = FriendsTank.Location
	local isBoth, isPicked, isOver
	PlaySteps("box-takes-both", {
		{
			After = "the player had dragged a box around a tank of each",
			Act = function()
				Controls.Drag(Map.CenterOfCell(CPos.New(38, -10)), Map.CenterOfCell(CPos.New(48, -10)))
				local selected = Controls.Selected
				isBoth = #selected == 2 and IsAmong(selected, OwnTank) and IsAmong(selected, SecondsTank)
				Controls.MakeGroup(1)
				Controls.Click(goal)
			end,
			Holds = function() return isBoth end
		}
	})

	PlaySteps("both-obey", {
		{
			After = "they had been sent off",
			Until = function() return IsAt(OwnTank, goal) and IsAt(SecondsTank, goal) end
		}
	})

	PlaySteps("friend-stays", {
		{
			After = "the third was to be sent off",
			Act = function()
				isPicked = Pick(FriendsTank)
				Controls.Click(aside)
				isOver = After(SettleDelay)
			end,
			Until = function() return isOver() end,
			Holds = function() return isPicked and FriendsTank.Location == place end
		}
	})
end

GroupHoldsBoth = function()
	local isGroup, isEverybody
	PlaySteps("group-holds-both", {
		{ After = "the group had been made" },
		{
			After = "it was selected, and everybody after it",
			Act = function()
				Controls.SelectGroup(1)
				local group = Controls.Selected
				isGroup = #group == 2 and IsAmong(group, OwnTank) and IsAmong(group, SecondsTank)
				Controls.SelectAll()
				local all = Controls.Selected
				isEverybody = IsAmong(all, OwnTank) and IsAmong(all, SecondsTank) and IsAmong(all, SpareSoldier)
					and Utils.All(all, function(actor) return actor.Owner == Tester or actor.Owner == Second end)
			end,
			Holds = function() return isGroup and isEverybody end
		}
	})
end

ClickSelectsOther = function()
	local isSelected
	PlaySteps("click-selects-other", {
		{
			After = "a tank of each house and a helicopter had been selected",
			Act = function()
				isSelected = Utils.All({ OwnTank, OwnFlyer }, function(own)
					return Pick(own) and not Controls.WouldSendTo(SecondsTank) and Controls.WouldSendTo(FriendsTank)
				end)
				isSelected = isSelected and Pick(SecondsTank) and not Controls.WouldSendTo(OwnTank)
			end,
			Holds = function() return isSelected end
		}
	})
end

Watch("walker-dies")
LeavesItsTeam = function()
	local aside = CPos.New(56, -34)
	local sent, mate, isPicked
	PlaySteps("leaves-its-team", {
		{
			After = "a team had come",
			Act = function() Mission.Force("walkers") end,
			Until = function() return Mission.Local(1) end
		},
		{
			After = "one had been sent elsewhere, and the script had come to its end",
			Act = function()
				local team = Utils.Where(Second.GetActorsByType("mtnk"), function(actor)
					return (actor.Location - Mission.Waypoint(1)).Length <= Beside
				end)
				sent, mate = team[1], team[2]
				isPicked = Pick(sent)
				Controls.Click(aside)
			end,
			Until = function() return Mission.Local(2) end,
			Sprang = { ["walker-dies"] = 0 },
			Holds = function() return isPicked and IsAt(sent, aside) and IsAt(mate, Mission.Waypoint(2)) end
		},
		{
			After = "that one had died",
			Act = function() sent.Kill() end,
			Sprang = { ["walker-dies"] = 1 }
		}
	})
end

Watch("guest-taken")
ComesHome = function()
	local place = CPos.New(102, -70)
	local spot = SpareSoldier.Location
	local isPicked
	local function CallUp(after)
		return {
			After = after,
			Act = function() Mission.Force("called-up") end,
			Until = function() return Mission.Local(3) end,
			Holds = function() return IsAt(Guest, Mission.Waypoint(4)) and SpareSoldier.Location == spot end
		}
	end

	local function TakeAway(after, controller, times)
		return {
			After = after,
			Act = function() controller.Attack(Guest, true, true) end,
			Until = function() return Guest.Owner == Friend end,
			Sprang = { ["guest-taken"] = times }
		}
	end

	PlaySteps("comes-home", {
		{
			After = "the player had clicked on a soldier to send him off",
			Act = function()
				isPicked = Pick(Guest)
				Controls.Click(place)
			end,
			Until = function() return IsAt(Guest, place) end,
			Holds = function() return isPicked end
		},
		CallUp("a team had called him up"),
		TakeAway("a controller had taken him, and a script had given him to a third house", FirstYuri, 1),
		{
			After = "the controller had died",
			Act = function() FirstYuri.Kill() end,
			Until = function() return Guest.Owner == Second end,
			Sprang = { ["guest-taken"] = 1 }
		},
		CallUp("a team had called him up again"),
		TakeAway("another controller had taken him", SecondYuri, 2)
	})
end

TrainsForNobody = function()
	local isOver
	PlaySteps("trains-for-nobody", {
		{
			After = "the barracks had trained a soldier",
			Act = function()
				Mission.Force("called-elsewhere")
				SecondsBarracks.Produce("e1")
				isOver = After(2 * SettleDelay)
			end,
			Until = function() return isOver() end,
			Holds = function()
				return Utils.Any(Second.GetActorsByType("e1"), function(soldier)
					return (soldier.Location - SecondsBarracks.Location).Length <= 2 * Beside
				end)
			end
		}
	})
end

LeavesTakenOver = function()
	local place = CalledTank.Location
	PlaySteps("leaves-taken-over", {
		{
			After = "a team had taken a tank over and gone on",
			Act = function() Mission.Force("controllers") end,
			Until = function() return Mission.Local(4) end,
			Holds = function() return CalledTank.Owner == Second and CalledTank.Location == place end
		}
	})
end

BuildsNothing = function()
	local cash = Second.Cash
	local isOver = After(BuildDelay)
	PlaySteps("builds-nothing", {
		{
			After = "its production had begun long ago",
			Act = function() Mission.Force("begins") end,
			Until = isOver,
			Holds = function() return cash > 0 and Second.Cash == cash and #Second.GetActorsByType("napowr") == 0 end
		}
	})
end

WorldLoaded = function()
	TestMap.Start("mission-second-house", {
		"box-takes-both", "both-obey", "friend-stays", "group-holds-both", "click-selects-other", "leaves-its-team",
		"comes-home", "trains-for-nobody", "leaves-taken-over", "builds-nothing"
	})

	TestMap.Look(CPos.New(70, -34))

	-- The mission begins in the tick after the one that loads the script.
	Trigger.AfterDelay(1, function()
		Utils.Do({
			BoxTakesBoth, GroupHoldsBoth, ClickSelectsOther, LeavesItsTeam, ComesHome, TrainsForNobody, LeavesTakenOver,
			BuildsNothing
		}, function(scene) scene() end)
	end)
end
