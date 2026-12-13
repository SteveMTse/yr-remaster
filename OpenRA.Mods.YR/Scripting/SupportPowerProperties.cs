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
	[ScriptPropertyGroup("Support Powers")]
	public class SupportPowerProperties : ScriptPlayerProperties, Requires<SupportPowerManagerInfo>
	{
		readonly SupportPowerManager supportPowers;

		public SupportPowerProperties(ScriptContext context, Player player)
			: base(context, player)
		{
			supportPowers = player.PlayerActor.Trait<SupportPowerManager>();
		}

		[Desc("True when the player's support power with this order name is charged and ready to use.")]
		public bool IsSupportPowerReady(string orderName)
		{
			return supportPowers.Powers.TryGetValue(orderName, out var power) && power.Ready;
		}

		// The engine's scripting fires a support power straight from its building, past its charge and the
		// player's order; a test should go through both, as a player's order does. Only the checks a player's
		// click makes on the target are left out: they belong to the order generator, not the order.
		[Desc("Use the player's support power with this order name on a cell, through its charge as a player's order",
			"does: nothing happens unless the power is charged. The cell isn't checked as a click's is, so a script",
			"can use a power where a player's click would be refused.",
			"extraLocation is the second cell of a power that takes two: the chronosphere moves the units around it",
			"to the same places around target.")]
		public void OrderSupportPower(string orderName, CPos target, CPos? extraLocation = null)
		{
			var order = new Order(orderName, Player.PlayerActor, Target.FromCell(Player.World, target), false)
			{
				ExtraLocation = extraLocation ?? CPos.Zero
			};

			supportPowers.ResolveOrder(Player.PlayerActor, order);
		}
	}
}
