--[[
   Pictures of the low bridges (D-169): a concrete one whose pieces run along y and a wooden one whose pieces run
   along x, each between its two ramps. Four tanks stand on each, facing eight ways between them, with a soldier
   among them and one on either side, and a crater lies on a ramp of the one and a scorch on a ramp of the other. Look
   at the map in each of the display settings' Artwork styles, which take effect at the next map. In every style both
   decks and their ramps hide the ground beneath them, the smudges included; the units on a deck are drawn whole over
   it, and the soldiers beside one are drawn whole. The script only puts the camera on the bridges, and reports
   nothing.
]]

WorldLoaded = function()
	Camera.Position = Map.CenterOfCell(CPos.New(56, 33))
end
