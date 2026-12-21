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

using OpenRA.GameRules;
using OpenRA.Mods.Common.Traits;
using OpenRA.Mods.Common.Warheads;

namespace OpenRA.Mods.YR.Warheads
{
	[Desc("Damages every actor in the cell it lands in, and no other, each by Damage scaled by the damage modifiers and",
		"by Versus against the armour of its enabled hit shape nearest the impact, so that a puff of gas hurts whatever",
		"stands in its cell, wherever in the cell. Where a high bridge crosses the cell, it damages those on the deck or",
		"those under it, whichever the impact is nearer to.")]
	public class CellDamageWarhead : DamageWarhead
	{
		protected override void DoImpact(WPos pos, Actor firedBy, WarheadArgs args)
		{
			foreach (var victim in Surface.ActorsAt(firedBy.World, pos))
			{
				if (!IsValidAgainst(victim, firedBy))
					continue;

				HitShape nearestShape = null;
				var nearestDistance = int.MaxValue;
				foreach (var shape in victim.EnabledTargetablePositions)
				{
					if (shape is not HitShape hitShape)
						continue;

					var distance = hitShape.DistanceFromEdge(victim, pos).Length;
					if (distance < nearestDistance)
					{
						nearestDistance = distance;
						nearestShape = hitShape;
					}
				}

				if (nearestShape == null)
					continue;

				InflictDamage(victim, firedBy, nearestShape, args);
			}
		}
	}
}
