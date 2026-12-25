--[[
   The menu's base (docs/design/ios-layouts.md, "The menu's base"): the map behind main menu 2's preview, which
   centres its view on the waypoint MenuFocus. Its patrols go round their loops for as long as the menu stays open,
   and the refinery's miner works by itself. The base's player and the convoy's are allies, so nothing fights.
   The test map menu-base plays it under the menu with this script.
]]

Base = Player.GetPlayer("Base")
Convoy = Player.GetPlayer("Convoy")

-- Round the base, and back past the ore field.
TankLoop = {
	CPos.New(80, 27), CPos.New(86, 27), CPos.New(86, 13), CPos.New(78, 11), CPos.New(70, 17), CPos.New(71, 27)
}

-- Between the barracks and the yard.
SquadLoop = { CPos.New(84, 25), CPos.New(80, 21) }

-- Along the far side of the ore field.
ConvoyLoop = { CPos.New(104, 10), CPos.New(95, 26) }

-- How long a patrol rests at each waypoint.
Rest = DateTime.Seconds(2)

SendRound = function(units, loop)
	Utils.Do(units, function(unit)
		unit.Patrol(loop, true, Rest)
	end)
end

WorldLoaded = function()
	SendRound(Base.GetActorsByType("mtnk"), TankLoop)
	SendRound(Base.GetActorsByType("e1"), SquadLoop)
	SendRound(Convoy.GetActorsByType("mtnk"), ConvoyLoop)
end
