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
	/// What an actor that guards an area measures, for a mission's posture and a player's guard area alike: how far it
	/// looks for enemies, whether it fights one, and whether it has followed one too far from its post.
	/// </summary>
	public static class GuardPost
	{
		/// <summary>Within so many cells of its post an actor has come home: others may stand on it.</summary>
		public const int HomeRange = 2;

		/// <summary>As far as the actor looks for enemies by itself.</summary>
		public static WDist GuardRange(AutoTarget autoTarget, IReadOnlyList<AttackBase> attacks)
		{
			if (autoTarget != null && autoTarget.Info.ScanRadius > 0)
				return WDist.FromCells(autoTarget.Info.ScanRadius);

			var range = WDist.Zero;
			foreach (var attack in attacks)
				if (!attack.IsTraitDisabled && attack.GetMaximumRange() > range)
					range = attack.GetMaximumRange();

			return range;
		}

		/// <summary>Whether the actor fights: every attack of the engine's, and no other activity, has to hear how it is to stand.</summary>
		public static bool IsAttacking(Actor self)
		{
			if (self.CurrentActivity == null)
				return false;

			foreach (var _ in self.CurrentActivity.ActivitiesImplementing<IActivityNotifyStanceChanged>())
				return true;

			return false;
		}

		/// <summary>Whether the actor stands farther from its post than it looks for enemies and the leash beyond.</summary>
		public static bool IsTooFar(Actor self, CPos post, WDist guardRange, WDist leash)
		{
			var away = self.CenterPosition - self.World.Map.CenterOfCell(post);
			return away.HorizontalLengthSquared > (guardRange + leash).LengthSquared;
		}

		/// <summary>Whether the actor stands outside the cells around its post where it has come home.</summary>
		public static bool IsAwayFrom(Actor self, CPos post)
		{
			return (self.Location - post).LengthSquared > HomeRange * HomeRange;
		}
	}
}
