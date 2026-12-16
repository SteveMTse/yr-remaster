--[[
   The combat map's duels, one per line, in the one form tools/fidelity/combat.py reads: a case gives
   its Name (<attacker>_vs_<target>), Attacker and Target types and Distance in cells, in that order.
   The attacker fires its first weapon. Case i plays in arena i (combat.lua), so a case added at the
   end leaves every other arena where it was.
   Only direct fire whose damage lands on the target alone: the harness's formula models nothing else
   (docs/design/fidelity-harness.md).
   The robot tank waits for a second set: it fires only while a powered control centre of its owner
   stands.
]]

CombatCases = {
	{ Name = "e1_vs_e2", Attacker = "e1", Target = "e2", Distance = 3 },
	{ Name = "e1_vs_e1", Attacker = "e1", Target = "e1", Distance = 3 },
	{ Name = "e1_vs_slav", Attacker = "e1", Target = "slav", Distance = 3 },
	{ Name = "e2_vs_e1", Attacker = "e2", Target = "e1", Distance = 3 },
	{ Name = "e2_vs_e2", Attacker = "e2", Target = "e2", Distance = 3 },
	{ Name = "e2_vs_init", Attacker = "e2", Target = "init", Distance = 3 },
	{ Name = "ggi_vs_e2", Attacker = "ggi", Target = "e2", Distance = 3 },
	{ Name = "ggi_vs_e1", Attacker = "ggi", Target = "e1", Distance = 3 },
	{ Name = "snipe_vs_e2", Attacker = "snipe", Target = "e2", Distance = 3 },
	{ Name = "snipe_vs_e1", Attacker = "snipe", Target = "e1", Distance = 3 },
	{ Name = "snipe_vs_init", Attacker = "snipe", Target = "init", Distance = 3 },
	{ Name = "tany_vs_e2", Attacker = "tany", Target = "e2", Distance = 3 },
	{ Name = "tany_vs_e1", Attacker = "tany", Target = "e1", Distance = 3 },
	{ Name = "boris_vs_e1", Attacker = "boris", Target = "e1", Distance = 3 },
	{ Name = "boris_vs_e2", Attacker = "boris", Target = "e2", Distance = 3 },
	{ Name = "ghost_vs_e2", Attacker = "ghost", Target = "e2", Distance = 3 },
	{ Name = "adog_vs_e2", Attacker = "adog", Target = "e2", Distance = 3 },
	{ Name = "dog_vs_e1", Attacker = "dog", Target = "e1", Distance = 3 },
	{ Name = "mtnk_vs_htnk", Attacker = "mtnk", Target = "htnk", Distance = 3 },
	{ Name = "mtnk_vs_mtnk", Attacker = "mtnk", Target = "mtnk", Distance = 3 },
	{ Name = "mtnk_vs_ltnk", Attacker = "mtnk", Target = "ltnk", Distance = 3 },
	{ Name = "htnk_vs_mtnk", Attacker = "htnk", Target = "mtnk", Distance = 3 },
	{ Name = "htnk_vs_htnk", Attacker = "htnk", Target = "htnk", Distance = 3 },
	{ Name = "htnk_vs_ltnk", Attacker = "htnk", Target = "ltnk", Distance = 3 },
	{ Name = "ltnk_vs_mtnk", Attacker = "ltnk", Target = "mtnk", Distance = 3 },
	{ Name = "ltnk_vs_ltnk", Attacker = "ltnk", Target = "ltnk", Distance = 3 },
	{ Name = "tnkd_vs_htnk", Attacker = "tnkd", Target = "htnk", Distance = 3 },
	{ Name = "tnkd_vs_mtnk", Attacker = "tnkd", Target = "mtnk", Distance = 3 },
	{ Name = "apoc_vs_htnk", Attacker = "apoc", Target = "htnk", Distance = 3 },
	{ Name = "apoc_vs_mtnk", Attacker = "apoc", Target = "mtnk", Distance = 3 },
	{ Name = "mgtk_vs_htnk", Attacker = "mgtk", Target = "htnk", Distance = 3 },
	{ Name = "ttnk_vs_mtnk", Attacker = "ttnk", Target = "mtnk", Distance = 3 },
	{ Name = "harv_vs_e1", Attacker = "harv", Target = "e1", Distance = 3 },
	{ Name = "smin_vs_e2", Attacker = "smin", Target = "e2", Distance = 3 },
	{ Name = "mtnk_vs_e1", Attacker = "mtnk", Target = "e1", Distance = 3 },
	{ Name = "htnk_vs_e2", Attacker = "htnk", Target = "e2", Distance = 3 },
	{ Name = "htnk_vs_gapowr", Attacker = "htnk", Target = "gapowr", Distance = 3 },
	{ Name = "mtnk_vs_napowr", Attacker = "mtnk", Target = "napowr", Distance = 3 },
	{ Name = "apoc_vs_gapile", Attacker = "apoc", Target = "gapile", Distance = 3 },
	{ Name = "htnk_vs_nahand", Attacker = "htnk", Target = "nahand", Distance = 3 },
	{ Name = "htnk_vs_gapill", Attacker = "htnk", Target = "gapill", Distance = 3 },
	{ Name = "mtnk_vs_nalasr", Attacker = "mtnk", Target = "nalasr", Distance = 3 },
	{ Name = "gapill_vs_e2", Attacker = "gapill", Target = "e2", Distance = 3 },
	{ Name = "gapill_vs_e1", Attacker = "gapill", Target = "e1", Distance = 3 },
	{ Name = "nalasr_vs_e1", Attacker = "nalasr", Target = "e1", Distance = 3 },
	{ Name = "nalasr_vs_e2", Attacker = "nalasr", Target = "e2", Distance = 3 },
}
