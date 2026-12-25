--[[
render-parity.lua

Script of the render-parity test map: one fixed scene, staged once and left alone, so that two
renderers can be compared on identical frames. tools/testmaps/render_parity.py runs this map with each
renderer and diffs the screenshots it saves; the script only stages the scene and never reports
anything itself.

The map's rules carry a CaptureFrames trait that freezes the game, writes a screenshot and quits at
world ticks 50, 200, 330, 400 and 460:

	50   - the staged scene at rest, before any order has been issued
	200  - both armies closing on each other, Tesla Coil arcing, Kirov crossing overhead
	330  - the fight late, with whatever it left behind
	400  - the Nuke flash (Lighting.Flash at tick 395) over the middle of the scene
	460  - the shadows of voxel models on open ground, staged at tick 405 far from the fight

Every event is scheduled by Trigger.AfterDelay with a tick count, and nothing is random or
time-based, so both runs see the same events on the same ticks.
]]

Tester = Player.GetPlayer("Tester")	-- blue, allied: base, ground units, props-free side of the fight
Enemy = Player.GetPlayer("Enemy")	-- red, soviet: Tesla Coil, armour and the Kirov
Neutral = Player.GetPlayer("Neutral")	-- owns nothing but the scenery, which needs an owner to be drawn

-- What the camera looks at for the whole run.
View = CPos.New(83, 23)

-- Top-left cell of the map's 7x7 ore field; the chrono miner starts on it.
OreTopLeft = CPos.New(90, 20)

-- Open ground above the fight, too far from it for the camera to see both, where it looks for the
-- last capture.
Shadows = CPos.New(40, 0)

-- An airship made in the air at the height it cruises at, where it hovers with no orders.
local function airship(cell, offset)
	local above = Map.CenterOfCell(cell) + offset + WVec.New(0, 0, Actor.CruiseAltitude("zep"))
	return Actor.Create("zep", true, { Owner = Tester, CenterPosition = above, Facing = Angle.East })
end

-- Shadows of voxel models (D-264, D-265): an airship alone, two that overlap, eight on top of one
-- another and two tanks on the ground. At a Retina display's scale they are more models than one
-- sheet of the model renderer holds, so that a model's sprite and its shadow's may fall on two.
local function stageShadows()
	Camera.Position = Map.CenterOfCell(Shadows)
	airship(Shadows + CVec.New(-6, -4), WVec.New(0, 0, 0))
	airship(Shadows + CVec.New(-1, -4), WVec.New(0, 0, 0))
	airship(Shadows + CVec.New(-1, -4), WVec.New(384, 0, 0))
	for i = 0, 7 do
		airship(Shadows + CVec.New(5, -4), WVec.New(64 * (i % 4), 64 * math.floor(i / 4), 0))
	end

	Actor.Create("htnk", true, { Owner = Tester, Location = Shadows + CVec.New(-2, 3), Facing = Angle.South })
	Actor.Create("htnk", true, { Owner = Tester, Location = Shadows + CVec.New(-1, 3), Facing = Angle.East })
end

WorldLoaded = function()
	Camera.Position = Map.CenterOfCell(View)

	-- Tester's base, west of View. The pile is there for its smoke and idle animation.
	Actor.Create("gacnst", true, { Owner = Tester, Location = View + CVec.New(-12, -6) })
	Actor.Create("gapowr", true, { Owner = Tester, Location = View + CVec.New(-6, -10) })
	Actor.Create("garefn", true, { Owner = Tester, Location = View + CVec.New(-7, 3) })
	Actor.Create("gapile", true, { Owner = Tester, Location = View + CVec.New(-12, 2) })

	-- Enemy's base, east of View. The Tesla Coil is the scene's only self-firing weapon.
	Actor.Create("napowr", true, { Owner = Enemy, Location = View + CVec.New(9, -10) })
	Actor.Create("tesla", true, { Owner = Enemy, Location = View + CVec.New(8, -4) })

	-- The units that fight at tick 60 are kept here in creation order, so the trigger needs no
	-- lookup and both runs walk the same list.
	local testerAttackers = {
		Actor.Create("mtnk", true, { Owner = Tester, Location = View + CVec.New(-2, 2) }),
		Actor.Create("mtnk", true, { Owner = Tester, Location = View + CVec.New(-1, 4) }),
		Actor.Create("mtnk", true, { Owner = Tester, Location = View + CVec.New(0, 6) }),
		Actor.Create("fv", true, { Owner = Tester, Location = View + CVec.New(-4, 5) }),
		Actor.Create("e1", true, { Owner = Tester, Location = View + CVec.New(-4, -1) }),
		Actor.Create("e1", true, { Owner = Tester, Location = View + CVec.New(-3, -1) }),
		Actor.Create("e1", true, { Owner = Tester, Location = View + CVec.New(-2, -1) }),
		Actor.Create("e1", true, { Owner = Tester, Location = View + CVec.New(-4, 0) }),
		Actor.Create("e1", true, { Owner = Tester, Location = View + CVec.New(-3, 0) }),
		Actor.Create("dog", true, { Owner = Tester, Location = View + CVec.New(-5, 1) }),
	}

	local enemyAttackers = {
		Actor.Create("htnk", true, { Owner = Enemy, Location = View + CVec.New(6, 4) }),
		Actor.Create("htnk", true, { Owner = Enemy, Location = View + CVec.New(7, 6) }),
		Actor.Create("e2", true, { Owner = Enemy, Location = View + CVec.New(5, 0) }),
		Actor.Create("e2", true, { Owner = Enemy, Location = View + CVec.New(6, 0) }),
		Actor.Create("e2", true, { Owner = Enemy, Location = View + CVec.New(5, 1) }),
		Actor.Create("e2", true, { Owner = Enemy, Location = View + CVec.New(6, 1) }),
	}

	-- Ordered to harvest immediately: the miner's movement and the ore it strips are part of what
	-- is being compared.
	local miner = Actor.Create("cmin", true, { Owner = Tester, Location = OreTopLeft })
	miner.FindResources()

	-- Scenery south of View, for props that sit on open ground rather than on a foundation.
	Actor.Create("camisc01", true, { Owner = Neutral, Location = View + CVec.New(-9, 8) })
	Actor.Create("capark01", true, { Owner = Neutral, Location = View + CVec.New(-6, 9) })
	Actor.Create("sign01", true, { Owner = Neutral, Location = View + CVec.New(-3, 9) })

	-- Ordered the moment it spawns so the Kirov is in motion for the whole run and crosses the
	-- scene in the air.
	local kirov = Actor.Create("zep", true, { Owner = Enemy, Location = View + CVec.New(12, -14) })
	kirov.Move(View + CVec.New(-4, -4))

	-- Tick 60: both sides attack-move towards the middle of the scene instead of grinding against
	-- each other's buildings, so the fighting happens on camera.
	Trigger.AfterDelay(60, function()
		for _, attacker in ipairs(testerAttackers) do
			attacker.AttackMove(View + CVec.New(5, 2))
		end

		for _, enemy in ipairs(enemyAttackers) do
			enemy.AttackMove(View + CVec.New(-3, 2))
		end
	end)

	-- Five ticks before the last capture at 400, so that flash is on screen in it.
	Trigger.AfterDelay(395, function()
		Lighting.Flash("Nuke", 10)
	end)

	-- Once the flash is over.
	Trigger.AfterDelay(405, stageShadows)
end
