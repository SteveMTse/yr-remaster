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

using OpenRA.Graphics;
using OpenRA.Mods.YR.Effects;
using OpenRA.Traits;

namespace OpenRA.Mods.YR.Traits.Render
{
	[Desc("Puts out smoke around the actor's place, as a particle system of the original's that behaves like smoke. Only who",
		"sees a particle's place sees the particle. The actor is removed when its Lifetime is over.")]
	public class SmokeSystemInfo : TraitInfo, IParticleSystemInfo, IRulesetLoaded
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

		public void RulesetLoaded(Ruleset rules, ActorInfo ai)
		{
			if (SpawnInterval < 1)
				throw new YamlException($"{ai.Name}: {nameof(SpawnInterval)} can't be below 1, but was {SpawnInterval}.");

			if (Limit < 1)
				throw new YamlException($"{ai.Name}: {nameof(Limit)} can't be below 1, but was {Limit}.");

			if (Lifetime != -1 && Lifetime < 1)
				throw new YamlException($"{ai.Name}: {nameof(Lifetime)} must be -1 or at least 1, but was {Lifetime}.");

			if (SpawnRadius.Length < 0)
				throw new YamlException($"{ai.Name}: {nameof(SpawnRadius)} can't be negative, but was {SpawnRadius}.");

			if (Height.Length < 0)
				throw new YamlException($"{ai.Name}: {nameof(Height)} can't be negative, but was {Height}.");

			if (RiseSpeed.Length < 0)
				throw new YamlException($"{ai.Name}: {nameof(RiseSpeed)} can't be negative, but was {RiseSpeed}.");

			if (Slowing < 0 || Slowing > 1000)
				throw new YamlException($"{ai.Name}: {nameof(Slowing)} must be from 0 to 1000, but was {Slowing}.");

			if (Translucency != 0 && Translucency != 25 && Translucency != 50 && Translucency != 75)
				throw new YamlException($"{ai.Name}: {nameof(Translucency)} must be 0, 25, 50 or 75, but was {Translucency}.");

			if (!EndsWithLastFrame && ParticleLifetime < 1)
				throw new YamlException($"{ai.Name}: {nameof(ParticleLifetime)} must be at least 1 when {nameof(EndsWithLastFrame)} "
					+ $"is false, but was {ParticleLifetime}.");
		}

		public override object Create(ActorInitializer init) { return new SmokeSystem(this); }
	}

	public class SmokeSystem : ITick
	{
		readonly SmokeSystemInfo info;
		int ticks;
		int particleCount;

		public SmokeSystem(SmokeSystemInfo info)
		{
			this.info = info;
		}

		/// <summary>Called by each of its particles when it ends, which may be after the actor is gone.</summary>
		public void ParticleEnded()
		{
			--particleCount;
		}

		void ITick.Tick(Actor self)
		{
			++ticks;
			if ((ticks - 1) % info.SpawnInterval == 0 && particleCount < info.Limit)
				SpawnParticle(self);

			if (ticks == info.Lifetime)
				self.World.AddFrameEndTask(_ => self.Dispose());
		}

		void SpawnParticle(Actor self)
		{
			// A particle changes nothing in the game, so its chances come from the local random, as upstream's FloatingSprite's.
			var random = self.World.LocalRandom;
			var distance = random.Next(0, info.SpawnRadius.Length + 1);
			var facing = new WAngle(random.Next(0, 1024));
			var start = self.CenterPosition
				+ new WVec(0, -distance, 0).Rotate(WRot.FromYaw(facing))
				+ new WVec(0, 0, info.Height.Length);

			var lifetime = info.EndsWithLastFrame ? -1 : info.ParticleLifetime + random.Next(1, info.ParticleLifetime + 1);
			self.World.Add(new SmokeParticle(self.World, this, info, start, lifetime));
			particleCount++;
		}
	}
}
