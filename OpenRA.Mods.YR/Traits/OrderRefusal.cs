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
using OpenRA.Mods.Common.Traits;

namespace OpenRA.Mods.YR.Traits
{
	/// <summary>
	/// Whether an actor takes an order, by the engine's rule for <see cref="RejectsOrders"/>, for traits that ask each
	/// tick, which cache the actor's RejectsOrders: the engine's AcceptsOrder looks the traits up and filters them
	/// through LINQ at each call. A trait that acts on its own, as a guard walking home, asks before it acts, so that a
	/// unit refusing the player's orders, as a berserk one, does not go on following the player's last.
	/// </summary>
	public static class OrderRefusal
	{
		public static bool Accepts(IReadOnlyList<RejectsOrders> rejects, string order)
		{
			var anyEnabled = false;
			foreach (var trait in rejects)
			{
				if (trait.IsTraitDisabled)
					continue;

				anyEnabled = true;
				if (trait.Except.Contains(order))
					return true;
			}

			if (!anyEnabled)
				return true;

			// An enabled trait with no list rejects every order it doesn't except.
			var anyRejects = false;
			foreach (var trait in rejects)
			{
				if (trait.IsTraitDisabled)
					continue;

				anyRejects = anyRejects || trait.Reject.Count > 0;
				if (trait.Reject.Contains(order))
					return false;
			}

			return anyRejects;
		}
	}
}
