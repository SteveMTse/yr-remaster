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
using OpenRA.Traits;

namespace OpenRA.Mods.YR.Traits.Render
{
	[Desc("Puts out smoke around the actor's place, as a particle system of the original's that behaves like smoke. Only who",
		"sees a particle's place sees the particle. The actor is removed when its Lifetime is over.")]
	public class SmokeSystemInfo : TraitInfo, IParticleSystemInfo
	{
		[FieldLoader.Require]
		[Desc("Ticks from one particle to the next.")]
		public readonly int SpawnInterval = 0;

		[Desc("How far from the actor's place a particle may start.")]
		public readonly WDist SpawnRadius = WDist.Zero;

		[FieldLoader.Require]
		[Desc("The most particles that are out at once.")]
		public readonly int Limit = 0;

		[Desc("Ticks for which it puts particles out, after which the actor is removed; -1 is for ever.")]
		public readonly int Lifetime = -1;

		[FieldLoader.Require]
		[Desc("The image of a particle.")]
		public readonly string Image = null;

		[SequenceReference(nameof(Image))]
		[Desc("The sequence whose frames a particle shows one after another, at its own pace.")]
		public readonly string Sequence = "idle";

		[PaletteReference]
		[Desc("The palette that a particle is drawn with.")]
		public readonly string Palette = "effect";

		[Desc("Whether a particle ends once it has shown the last frame of its sequence, rather than when its lifetime is over.")]
		public readonly bool EndsWithLastFrame = false;

		[Desc("Ticks that a particle lasts unless it ends with its last frame, to which each adds a random bonus of one to as",
			"many again.")]
		public readonly int ParticleLifetime = 0;

		[Desc("How far above the ground a particle starts.")]
		public readonly WDist Height = new(20);

		[Desc("How far a particle rises in its first tick.")]
		public readonly WDist RiseSpeed = WDist.Zero;

		[Desc("The share of its speed that a particle loses in each tick, in thousandths.")]
		public readonly int Slowing = 0;

		[Desc("How see-through a particle is, in percent.")]
		public readonly int Translucency = 0;

		public override object Create(ActorInitializer init) { return new SmokeSystem(this); }
	}

	public class SmokeSystem : ITick
	{
		public SmokeSystem(SmokeSystemInfo info) { }

		void ITick.Tick(Actor self)
		{
			throw new NotImplementedException();
		}
	}
}
