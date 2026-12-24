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
using OpenRA.Effects;
using OpenRA.Graphics;
using OpenRA.Mods.YR.Traits.Render;

namespace OpenRA.Mods.YR.Effects
{
	/// <summary>
	/// A puff of smoke that a <see cref="SmokeSystem"/> put out. It rises as its <see cref="SmokeMotion"/> says, plays its
	/// sequence once and then holds the last frame, and is drawn where its viewer sees through the fog. It changes nothing
	/// in the game, so nothing of it is synced.
	/// </summary>
	public class SmokeParticle : IEffect, ISpatiallyPartitionable
	{
		readonly World world;
		readonly SmokeSystem system;
		readonly SmokeMotion motion;
		readonly Animation anim;
		readonly WPos start;
		readonly string palette;
		readonly float alpha;

		WPos pos;
		bool initialized;
		bool sequencePlayed;
		bool ended;

		// Ticks left to live, for a particle that doesn't end with the last frame of its sequence.
		int ticksLeft;

		/// <summary>A particle of <paramref name="system"/> that starts at <paramref name="start"/> and lives
		/// <paramref name="lifetime"/> ticks, or until its sequence has played when the system's particles end with their last
		/// frame.</summary>
		public SmokeParticle(World world, SmokeSystem system, SmokeSystemInfo info, WPos start, int lifetime)
		{
			this.world = world;
			this.system = system;
			this.start = start;
			motion = new SmokeMotion(info.RiseSpeed, info.Slowing);
			anim = new Animation(world, info.Image);
			anim.PlayThen(info.Sequence, () => sequencePlayed = true);
			palette = info.Palette;
			alpha = (100 - info.Translucency) / 100f;
			ticksLeft = info.EndsWithLastFrame ? -1 : lifetime;
			pos = start;
		}

		public void Tick(World world)
		{
			if (ended)
				return;

			if (!initialized)
			{
				world.ScreenMap.Add(this, pos, anim.Image);
				initialized = true;
			}

			anim.Tick();
			motion.Tick();
			pos = start + new WVec(0, 0, motion.Height.Length);
			world.ScreenMap.Update(this, pos, anim.Image);

			if (ticksLeft < 0 ? sequencePlayed : --ticksLeft == 0)
				End();
		}

		public IEnumerable<IRenderable> Render(WorldRenderer wr)
		{
			if (!initialized || world.FogObscures(pos))
				return SpriteRenderable.None;

			var renderables = anim.Render(pos, wr.Palette(palette));
			return alpha < 1 ? Translucent(renderables) : renderables;
		}

		IEnumerable<IRenderable> Translucent(IEnumerable<IRenderable> renderables)
		{
			foreach (var r in renderables)
				yield return r is IModifyableRenderable modifyable ? modifyable.WithAlpha(modifyable.Alpha * alpha) : r;
		}

		void End()
		{
			ended = true;
			world.AddFrameEndTask(w =>
			{
				w.Remove(this);
				w.ScreenMap.Remove(this);
				system.ParticleEnded();
			});
		}
	}
}
