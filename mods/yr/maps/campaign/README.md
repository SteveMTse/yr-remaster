# The campaign's missions

`make missions` builds a map folder here for each mission of `tools/import/missions.toml`, from the player's own copy of
the game. Git ignores all of them. This note is here so that the folder always exists: the engine's check of the mod's
YAML looks into every folder of maps that `mod.yaml` names, and stops at a missing one, even if it is optional.
