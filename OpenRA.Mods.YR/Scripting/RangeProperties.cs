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
using OpenRA.Mods.Common.Traits;
using OpenRA.Scripting;
using OpenRA.Traits;

namespace OpenRA.Mods.YR.Scripting
{
	// The engine's scripting can order an attack but can't say how far an actor reaches: a test of a unit whose reach
	// a multiplier changes compares it with its kind's through this.
	[ScriptPropertyGroup("Combat")]
	public class RangeProperties : ScriptActorProperties, Requires<AttackBaseInfo>
	{
		readonly AttackBase[] attacks;

		public RangeProperties(ScriptContext context, Actor self)
			: base(context, self)
		{
			attacks = self.TraitsImplementing<AttackBase>().ToArray();
		}

		[Desc("How far the actor's farthest-reaching weapon reaches now, in world units, with its range multipliers;",
			"zero while every attack and armament of its own is disabled or paused.")]
		public int MaxRange
		{
			get
			{
				var max = 0;
				foreach (var attack in attacks)
				{
					var range = attack.GetMaximumRange().Length;
					if (range > max)
						max = range;
				}

				return max;
			}
		}
	}
}
