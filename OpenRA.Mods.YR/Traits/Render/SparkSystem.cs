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

using System;
using OpenRA.Primitives;
using OpenRA.Traits;

namespace OpenRA.Mods.YR.Traits.Render
{
	[Desc("Throws sparks from the actor's place, as a particle system of the original's that behaves like sparks. Only who sees",
		"a spark's place sees the spark. The actor is removed when its SpawnTicks are over.")]
	public class SparkSystemInfo : TraitInfo, IParticleSystemInfo
	{
		[FieldLoader.Require]
		[Desc("Ticks for which it throws sparks, after which the actor is removed.")]
		public readonly int SpawnTicks = 0;

		[Desc("The chance of a spark in each of those ticks, in percent.")]
		public readonly int Chance = 100;

		[FieldLoader.Require]
		[Desc("The most sparks that are out at once.")]
		public readonly int Limit = 0;

		[Desc("A spark's greatest speed along the map's first cell axis, per tick, in WDist of the original's leptons: each spark",
			"draws its own, from minus this to this.")]
		public readonly WDist CellSpeedX = WDist.Zero;

		[Desc("The same along the second cell axis.")]
		public readonly WDist CellSpeedY = WDist.Zero;

		[Desc("A spark's upward speed at first, per tick, before a random change of up to UpSpeedRange either way.")]
		public readonly WDist UpSpeed = WDist.Zero;

		[Desc("How far a spark's first upward speed may be from UpSpeed.")]
		public readonly WDist UpSpeedRange = WDist.Zero;

		[Desc("The upward speed that a spark loses in each tick.")]
		public readonly WDist Gravity = WDist.Zero;

		[FieldLoader.Require]
		[Desc("The colours that a spark takes one after another; it keeps the last.")]
		public readonly Color[] Colors = null;

		[Desc("How much of the way to its next colour a spark goes in each tick, in thousandths.")]
		public readonly int ColorSpeed = 0;

		[FieldLoader.Require]
		[Desc("Ticks that a spark lasts, to which each adds a random bonus of one to as many again. It ends sooner where it",
			"reaches the ground.")]
		public readonly int SparkLifetime = 0;

		[Desc("How wide a spark is drawn: about a pixel.")]
		public readonly WDist Width = new(24);

		public override object Create(ActorInitializer init) { return new SparkSystem(this); }
	}

	public class SparkSystem : ITick
	{
		public SparkSystem(SparkSystemInfo info) { }

		void ITick.Tick(Actor self)
		{
			throw new NotImplementedException();
		}
	}
}
