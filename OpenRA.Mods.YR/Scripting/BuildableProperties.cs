#region Copyright & License Information
/*
 * Copyright (c) The OpenRA Developers and Contributors
 * This file is part of OpenRA, which is free software. It is made
 * available to you under the terms of the GNU General Public License
 * as published by the Free Software Foundation, either version 3 of
 * the License, or (at your option) any later version. For more
 * information, see COPYING.
 */
#endregion

using System.Linq;
using Eluant;
using OpenRA.Mods.Common.Traits;
using OpenRA.Scripting;

namespace OpenRA.Mods.YR.Scripting
{
	// The engine's scripting can start production but can't say what a player's sidebar offers: a queue drops an
	// order for a type it doesn't offer without a word. A test of a side's build list asks this instead.
	[ScriptPropertyGroup("Production")]
	public class BuildableProperties : ScriptPlayerProperties
	{
		public BuildableProperties(ScriptContext context, Player player)
			: base(context, player) { }

		[Desc("True when one of the player's production queues offers the given type now, as its sidebar would show it",
			"ready to start: the player has its prerequisites and a queue of its kind. A build limit that is reached hides",
			"it, and so does a queue that pays up front and finds the player short of its cost; the all-tech cheat offers",
			"every type its queues can make.")]
		public bool CanBuild(string type)
		{
			if (!Player.World.Map.Rules.Actors.ContainsKey(type))
				throw new LuaException($"Unknown actor type '{type}'.");

			return Player.World.ActorsWithTrait<ProductionQueue>()
				.Any(p => p.Actor.Owner == Player && p.Trait.BuildableItems().Any(i => i.Name == type));
		}
	}
}
