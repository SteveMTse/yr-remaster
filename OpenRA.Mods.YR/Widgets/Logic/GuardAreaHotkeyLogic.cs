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
using OpenRA.Mods.Common.Lint;
using OpenRA.Mods.Common.Widgets.Logic;
using OpenRA.Mods.YR.Traits;
using OpenRA.Traits;
using OpenRA.Widgets;

namespace OpenRA.Mods.YR.Widgets.Logic
{
	/// <summary>The original's guard area key: each selected unit that can guard an area guards the cell where it stands.</summary>
	[ChromeLogicArgsHotkeys("GuardAreaKey")]
	public class GuardAreaHotkeyLogic : SingleHotkeyBaseLogic
	{
		readonly World world;

		[ObjectCreator.UseCtor]
		public GuardAreaHotkeyLogic(Widget widget, ModData modData, World world, Dictionary<string, MiniYaml> logicArgs)
			: base(widget, modData, "GuardAreaKey", "WORLD_KEYHANDLER", logicArgs)
		{
			this.world = world;
		}

		protected override bool OnHotkeyActivated(KeyInput e)
		{
			var orders = new List<Order>();
			foreach (var actor in world.Selection.Actors)
			{
				if (!actor.IsInWorld || actor.IsDead || !actor.Owner.IsCommandedBy(world.LocalPlayer)
					|| !actor.Info.HasTraitInfo<AreaGuardInfo>())
					continue;

				orders.Add(new Order(AreaGuard.OrderName, actor, Target.FromCell(world, actor.Location), false));
			}

			// As the command bar's orders: the units answer, once for the selection.
			orders.ToArray().PlayVoiceForOrders();
			foreach (var order in orders)
				world.IssueOrder(order);

			return orders.Count > 0;
		}
	}
}
