--[[
   Regression test for what the player discovers by their own means (docs/design/mission-player.md, "What the player
   discovers"); mission-later-events has the rest of the discovery events.

   It plays itself. Run
     tools/testmaps/run_test_map.py mission-discovery
   which starts the game on this map and prints the "TEST mission-discovery" lines of the lua log.
   triggers.yaml holds the triggers. This script springs those that have no events and counts how often the others
   spring. The map is black but for what the player's soldiers and radar, and those of the house that they command, see.
   The case plays its steps one after the other, as a satellite of the player's shows them the whole map in the end:
     discovers-by-own-means  a house is discovered at once whose car a soldier of a house that the player commands sees,
                             but not a lamp farther off that he shows only to others. A lamp beside a soldier of the
                             player's who comes with his eyes closed isn't discovered either, nor ever one that a
                             soldier of theirs sees outside the map's bounds. Once a soldier has walked past where
                             neither of his ends sees, a car that comes there is discovered, but not one that comes just
                             farther off. A car beside a soldier whose eyes are closed is discovered once the script
                             opens them, and a helicopter that hovers above a cell that the player hasn't explored once
                             they see where it is. Once a spy of another house's has got into a radar of the player's, a
                             car of an ally's isn't discovered where a soldier of theirs stood before he walked; nor,
                             once a spy of theirs has got into the other house's radar, a lamp that only its map shows
                             them, but a car of the ally's is where that spy set out. A lamp is discovered beside a
                             soldier of theirs who comes with open eyes, but once his eyes have closed and the map has
                             gone dark at the end of the next tick, a car of an ally's isn't where he saw. A lamp is
                             discovered beside a soldier of the house that they command where a trigger teleports him as
                             his eyes open, but a car of the ally's isn't where he stood before. A satellite of the
                             player's shows them nothing without power and all of the map with power, also once the map
                             has gone dark; and once every house that a trigger waits for has been discovered, a soldier
                             whom a trigger waits for is discovered all the same as he gets out of a transport.
]]

-- The actors that the map places by name.
-- luacheck: read globals Walker Watchman Hideaway HideawayTransport TesterRadar SnoopRadar

Tester = Player.GetPlayer("Tester")
Lurker = Player.GetPlayer("Lurker")
Far = Player.GetPlayer("Far")
Floater = Player.GetPlayer("Floater")
Latecomer = Player.GetPlayer("Latecomer")
Friend = Player.GetPlayer("Friend")
Snoop = Player.GetPlayer("Snoop")
Pal = Player.GetPlayer("Pal")
Runner = Player.GetPlayer("Runner")

-- The soldier walks along a row from one end to the other. Neither end sees the cell beside its middle, which he sees
-- from five cells of the row, nor the next cell farther off, which he sees from none.
WalkEnd = CPos.New(52, 20)
PassedBy = CPos.New(48, 18)
JustBeyond = CPos.New(50, 16)

-- The helicopter hovers above a cell that nothing of the player's sees, at a height at which the shroud finds it two
-- cells farther up, which a soldier of theirs sees.
Hovered = CPos.New(110, 20)

-- Beside a lamp, where a soldier of the player's with closed eyes comes.
DozersPlace = CPos.New(100, 40)

-- Where the soldier stood before he walked, which nothing of the player's sees afterwards.
WhereHeStood = CPos.New(41, 19)

-- Where the spies set out: the other house's beside the player's radar, and the player's farther from the other's than
-- he sees from its door, and on the side away from the lamp that only its map shows. A spy goes in only once he sees
-- the radar, which he doesn't in the tick in which he comes, and the player's only from where he stops.
SnoopsStart = CPos.New(104, -40)
SpysStart = CPos.New(142, -89)
SpysStop = CPos.New(135, -89)
WhereTheSpySetOut = CPos.New(144, -88)

-- Where a soldier of the player's comes with open eyes, beside a lamp, where nothing else of theirs sees; and a cell
-- that he sees.
SentrysPlace = CPos.New(150, -50)
WhereTheSentrySaw = CPos.New(148, -50)

-- Where a soldier of the house that the player commands stands with closed eyes, where nothing of theirs sees, and a
-- cell that he would see from there; and waypoint 1, where a trigger teleports him, beside a lamp.
RunnersPlace = CPos.New(105, -75)
BesideRunnersPlace = CPos.New(105, -73)
RunnersLanding = CPos.New(170, -50)

SatelliteCell = CPos.New(70, 10)
FarOff = CPos.New(120, 0)

-- How often each trigger should have sprung after a step: that of a house whose car a soldier of the house that the
-- player commands sees from the start, and once each of those named. Never the one for the lamp outside the bounds.
local function Seen(...)
	local seen = {
		["neighbour-seen"] = 1, ["lurker-seen"] = 0, ["far-seen"] = 0, ["sleeper-seen"] = 0, ["floater-seen"] = 0,
		["latecomer-seen"] = 0, ["friend-seen"] = 0, ["edge-lamp-seen"] = 0, ["others-lamp-seen"] = 0,
		["doze-lamp-seen"] = 0, ["snoop-lamp-seen"] = 0, ["hideaway-seen"] = 0, ["sentry-lamp-seen"] = 0,
		["pal-seen"] = 0, ["landing-lamp-seen"] = 0
	}
	for _, name in ipairs({ ... }) do
		seen[name] = 1
	end
	return seen
end

Watch("neighbour-seen", "lurker-seen", "far-seen", "sleeper-seen", "floater-seen", "latecomer-seen", "friend-seen",
	"edge-lamp-seen", "others-lamp-seen", "doze-lamp-seen", "snoop-lamp-seen", "hideaway-seen", "sentry-lamp-seen",
	"pal-seen", "landing-lamp-seen")
DiscoversByOwnMeans = function()
	Hideaway.EnterTransport(HideawayTransport)
	Actor.Create("watchman", true, { Owner = Tester, Location = DozersPlace })

	local satellite, snoop, spy, sentry, sentrysEyes, runner
	PlaySteps("discovers-by-own-means", {
		{
			After = "the player's soldiers had stood for a moment, one with closed eyes had come, and a soldier had "
				.. "got into a transport",
			Until = function() return not Hideaway.IsInWorld end,
			Sprang = Seen()
		},
		{
			After = "a soldier of the player's had walked along the row",
			Act = function() Walker.Move(WalkEnd) end,
			Until = function() return Walker.Location == WalkEnd end,
			Sprang = Seen()
		},
		{
			After = "a car had come where he saw only on his way, and another just farther off",
			Act = function()
				Actor.Create("taxi", true, { Owner = Lurker, Location = PassedBy })
				Actor.Create("taxi", true, { Owner = Far, Location = JustBeyond })
			end,
			Sprang = Seen("lurker-seen")
		},
		{
			After = "the script had opened the eyes of a soldier beside a car",
			Act = function() Watchman.GrantCondition("eyes-open") end,
			Sprang = Seen("lurker-seen", "sleeper-seen")
		},
		{
			After = "a helicopter had come to hover above a cell that the player hasn't explored",
			Act = function()
				local above = Map.CenterOfCell(Hovered) + WVec.New(0, 0, Actor.CruiseAltitude("hoverer"))
				Actor.Create("hoverer", true, { Owner = Floater, CenterPosition = above, Facing = Angle.East })
			end,
			Sprang = Seen("lurker-seen", "sleeper-seen", "floater-seen")
		},
		{
			After = "a spy of another house's had come beside a radar of the player's",
			Act = function() snoop = Actor.Create("spy", true, { Owner = Snoop, Location = SnoopsStart }) end,
			Sprang = Seen("lurker-seen", "sleeper-seen", "floater-seen")
		},
		{
			After = "he had got into it",
			Act = function() snoop.Infiltrate(TesterRadar) end,
			Until = function() return snoop.IsDead end,
			Sprang = Seen("lurker-seen", "sleeper-seen", "floater-seen")
		},
		{
			After = "a car of an ally's had come where the soldier had stood before he walked",
			Act = function() Actor.Create("taxi", true, { Owner = Friend, Location = WhereHeStood }) end,
			Sprang = Seen("lurker-seen", "sleeper-seen", "floater-seen")
		},
		{
			After = "a spy of the player's had walked up to the other house's radar",
			Act = function()
				spy = Actor.Create("spy", true, { Owner = Tester, Location = SpysStart })
				spy.Move(SpysStop)
			end,
			Until = function() return spy.Location == SpysStop end,
			Sprang = Seen("lurker-seen", "sleeper-seen", "floater-seen")
		},
		{
			After = "he had got into it",
			Act = function() spy.Infiltrate(SnoopRadar) end,
			Until = function() return spy.IsDead end,
			Sprang = Seen("lurker-seen", "sleeper-seen", "floater-seen")
		},
		{
			After = "another car of the ally's had come where the spy had set out",
			Act = function() Actor.Create("taxi", true, { Owner = Friend, Location = WhereTheSpySetOut }) end,
			Sprang = Seen("lurker-seen", "sleeper-seen", "floater-seen", "friend-seen")
		},
		{
			After = "a soldier of the player's had come with open eyes beside a lamp",
			Act = function()
				sentry = Actor.Create("watchman", true, { Owner = Tester, Location = SentrysPlace })
				sentrysEyes = sentry.GrantCondition("eyes-open")
			end,
			Sprang = Seen("lurker-seen", "sleeper-seen", "floater-seen", "friend-seen", "sentry-lamp-seen")
		},
		{
			-- The script acts at the end of a tick. In the next, his own tick closes his sight after the mission's tick
			-- has looked, and a delayed action darkens the map at the end of it.
			After = "his eyes had closed, and the map had gone dark at the end of the next tick",
			Act = function()
				sentry.RevokeCondition(sentrysEyes)
				Trigger.AfterDelay(1, function() Mission.Force("darkens-all") end)
			end,
			Sprang = Seen("lurker-seen", "sleeper-seen", "floater-seen", "friend-seen", "sentry-lamp-seen")
		},
		{
			After = "a car of an ally's had come where he saw",
			Act = function() Actor.Create("taxi", true, { Owner = Pal, Location = WhereTheSentrySaw }) end,
			Sprang = Seen("lurker-seen", "sleeper-seen", "floater-seen", "friend-seen", "sentry-lamp-seen")
		},
		{
			After = "a soldier of the house that the player commands had come with closed eyes",
			Act = function() runner = Actor.Create("watchman", true, { Owner = Runner, Location = RunnersPlace }) end,
			Sprang = Seen("lurker-seen", "sleeper-seen", "floater-seen", "friend-seen", "sentry-lamp-seen")
		},
		{
			-- He jumps in the mission's tick, after the record has looked in it, and his sight opens in his own tick.
			After = "a trigger had teleported him beside a lamp as his eyes opened",
			Act = function()
				runner.GrantCondition("eyes-open")
				Mission.Force("teleports-runner")
			end,
			Until = function() return runner.Location == RunnersLanding end,
			Sprang = Seen("lurker-seen", "sleeper-seen", "floater-seen", "friend-seen", "sentry-lamp-seen",
				"landing-lamp-seen")
		},
		{
			After = "a car of the ally's had come where he had stood",
			Act = function() Actor.Create("taxi", true, { Owner = Pal, Location = BesideRunnersPlace }) end,
			Sprang = Seen("lurker-seen", "sleeper-seen", "floater-seen", "friend-seen", "sentry-lamp-seen",
				"landing-lamp-seen")
		},
		{
			After = "a satellite of the player's without power had come",
			Act = function()
				satellite = Actor.Create("satellite", true, { Owner = Tester, Location = SatelliteCell })
			end,
			Sprang = Seen("lurker-seen", "sleeper-seen", "floater-seen", "friend-seen", "sentry-lamp-seen",
				"landing-lamp-seen")
		},
		{
			After = "it had power",
			Act = function() satellite.GrantCondition("powered") end,
			Sprang = Seen("lurker-seen", "sleeper-seen", "floater-seen", "friend-seen", "sentry-lamp-seen",
				"landing-lamp-seen", "far-seen", "others-lamp-seen", "doze-lamp-seen", "snoop-lamp-seen", "pal-seen")
		},
		{
			After = "a trigger had darkened the whole map, and a car had come far off",
			Act = function()
				Mission.Force("darkens-all")
				Actor.Create("taxi", true, { Owner = Latecomer, Location = FarOff })
			end,
			Sprang = Seen("lurker-seen", "sleeper-seen", "floater-seen", "friend-seen", "sentry-lamp-seen",
				"landing-lamp-seen", "far-seen", "others-lamp-seen", "doze-lamp-seen", "snoop-lamp-seen", "pal-seen",
				"latecomer-seen")
		},
		{
			After = "the soldier had got out of the transport",
			Act = function() HideawayTransport.UnloadPassengers() end,
			Until = function() return Hideaway.IsInWorld end,
			Sprang = Seen("lurker-seen", "sleeper-seen", "floater-seen", "friend-seen", "sentry-lamp-seen",
				"landing-lamp-seen", "far-seen", "others-lamp-seen", "doze-lamp-seen", "snoop-lamp-seen", "pal-seen",
				"latecomer-seen", "hideaway-seen")
		}
	})
end

WorldLoaded = function()
	TestMap.Start("mission-discovery", { "discovers-by-own-means" })
	TestMap.Look(PassedBy)

	-- The mission begins in the tick after the one that loads the script.
	Trigger.AfterDelay(1, DiscoversByOwnMeans)
end
