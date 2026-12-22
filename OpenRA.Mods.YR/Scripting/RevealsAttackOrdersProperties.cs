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

using System.Collections.Generic;
using OpenRA.Mods.YR.Traits;
using OpenRA.Scripting;
using OpenRA.Traits;

namespace OpenRA.Mods.YR.Scripting
{
	[ScriptPropertyGroup("General")]
	public class RevealsAttackOrdersProperties : ScriptActorProperties, Requires<RevealsAttackOrdersInfo>
	{
		readonly RevealsAttackOrders revealer;

		public RevealsAttackOrdersProperties(ScriptContext context, Actor self)
			: base(context, self)
		{
			revealer = self.Trait<RevealsAttackOrders>();
		}

		[Desc("The enemy units whose attack orders the actor shows its owner now, each once, in the order the world finds",
			"them. None while it is disabled, as by a lack of power.")]
		public Actor[] RevealedAttackers
		{
			get
			{
				var orders = new List<(Actor Attacker, Target Target)>();
				revealer.CollectOrders(Self, orders);

				var attackers = new List<Actor>();
				foreach (var (attacker, _) in orders)
					if (!attackers.Contains(attacker))
						attackers.Add(attacker);

				return attackers.ToArray();
			}
		}
	}
}
