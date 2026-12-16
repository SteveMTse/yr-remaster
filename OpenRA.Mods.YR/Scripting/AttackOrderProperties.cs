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

using OpenRA.Mods.Common.Traits;
using OpenRA.Scripting;
using OpenRA.Traits;

namespace OpenRA.Mods.YR.Scripting
{
	// A script's Attack queues the attack straight on the actor's attack traits, with no order line; the psychic sensor
	// shows only attacks a player ordered, which carry one (D-097).
	[ScriptPropertyGroup("Combat")]
	public class AttackOrderProperties : ScriptActorProperties, Requires<AttackBaseInfo>
	{
		public AttackOrderProperties(ScriptContext context, Actor self)
			: base(context, self) { }

		[Desc("Give the actor a player's order to attack the target, resolved by its traits as the engine resolves an order",
			"it has checked: the attack replaces what the actor was doing and carries its order line. The checks a",
			"player's cursor makes on the target are left out, as for every order a script gives.")]
		public void OrderAttack(Actor target)
		{
			Self.ResolveOrder(new Order("Attack", Self, Target.FromActor(target), false));
		}
	}
}
