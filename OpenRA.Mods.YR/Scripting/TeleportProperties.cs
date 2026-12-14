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

using OpenRA.Scripting;
using OpenRA.Traits;

namespace OpenRA.Mods.YR.Scripting
{
	[ScriptPropertyGroup("Movement")]
	public class TeleportProperties : ScriptActorProperties, Requires<IMoveInfo>
	{
		public TeleportProperties(ScriptContext context, Actor self)
			: base(context, self) { }

		// The engine's scripting can't order a teleport with an actor's own chrono, whose trait the engine keeps to
		// itself, so the order goes by its name to the actor's traits; a test should teleport as a player does.
		[ScriptActorPropertyActivity]
		[Desc("Order the actor to teleport to the cell with its portable chrono, as a player's queued order does: after the",
			"actor's current activities. Nothing happens if the actor has no portable chrono.")]
		public void OrderTeleport(CPos cell)
		{
			Self.ResolveOrder(new Order("PortableChronoTeleport", Self, Target.FromCell(Self.World, cell), true));
		}
	}
}
