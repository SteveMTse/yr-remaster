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
using OpenRA.Traits;

namespace OpenRA.Mods.YR
{
	/// <summary>
	/// The orders that a player's clicks give, for those that play without one, such as a mission's teams and the test maps'
	/// scripts. Which order a click picks depends on the world alone, never on who sits at the machine.
	/// </summary>
	public static class ClickOrders
	{
		/// <summary>
		/// Gives <paramref name="self"/> the order that a click on <paramref name="target"/> would give it, resolved as the
		/// world resolves a player's, and returns its name; null, giving nothing, if there is none or the actor refuses it.
		/// </summary>
		public static string Give(Actor self, in Target target, bool queued = false)
		{
			var targeter = Pick(self, target, queued ? TargetModifiers.ForceQueue : TargetModifiers.None, out var issuer);
			var order = targeter != null ? issuer.IssueOrder(self, targeter, target, queued) : null;
			if (order == null || !self.AcceptsOrder(order.OrderString))
				return null;

			self.ResolveOrder(order);
			return order.OrderString;
		}

		/// <summary>
		/// Of the orders that can target the target, the one of highest priority, or the first of those of equal priority. Null
		/// if there is none, or if the actor can't make the target out.
		/// </summary>
		public static IOrderTargeter Pick(
			Actor self, in Target target, TargetModifiers clickModifiers, out IIssueOrder pickedIssuer)
		{
			IOrderTargeter picked = null;
			pickedIssuer = null;
			if (!target.IsValidFor(self))
				return null;

			foreach (var issuer in self.TraitsImplementing<IIssueOrder>())
			{
				foreach (var order in issuer.Orders)
				{
					if (picked != null && order.OrderPriority <= picked.OrderPriority)
						continue;

					var modifiers = clickModifiers;
					string cursor = null;
					if (order.CanTarget(self, target, ref modifiers, ref cursor))
					{
						picked = order;
						pickedIssuer = issuer;
					}
				}
			}

			return picked;
		}
	}
}
