--[[
   What the test maps with a high bridge share: units on its deck. A map lays a deck by its rules alone, which draw
   nothing, here one of seven cells along X, three rows wide, four steps above the ground:
     World:
       ElevatedBridgeLayer:
       ElevatedBridgePlaceholder:
         Location: x,y
         Orientation: X
         Length: 6
         Height: 4
   A unit crosses between the deck and the ground only at the deck's first and last cells. Each map lists this script
   after the drone's, whose CreateHoldingFire it uses:
     LuaScript:
       Scripts: yr|scripts/test-map.lua, yr|scripts/drone-test.lua, yr|scripts/bridge-test.lua, <map>.lua
]]

-- The engine's number for the layer of cells that high bridges' decks are on.
DeckLayer = 4

-- The cell on the deck above the cell given.
OnDeck = function(cell)
	return CPos.NewWithLayer(cell.X, cell.Y, DeckLayer)
end

-- Creates a unit that holds its fire on the deck's cell above the one given.
CreateOnDeck = function(type, owner, cell)
	return CreateHoldingFire(type, owner, OnDeck(cell))
end
