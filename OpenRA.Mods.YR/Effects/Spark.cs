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
using OpenRA.Mods.Common.Graphics;
using OpenRA.Mods.YR.Traits.Render;

namespace OpenRA.Mods.YR.Effects
{
	/// <summary>
	/// A spark that a <see cref="SparkSystem"/> threw. It flies as its <see cref="SparkMotion"/> says and fades through its
	/// <see cref="SparkColors"/>, drawn as a short line from where it was a tick before, until its lifetime is over or it
	/// reaches the ground. It changes nothing in the game, so nothing of it is synced.
	/// </summary>
	public class Spark : IEffect
	{
		readonly SparkSystem system;
		readonly WDist width;
		readonly SparkMotion motion;
		readonly SparkColors colors;
		readonly WPos start;
		readonly int lifetime;

		WPos pos;
		WPos before;
		int ticks;

		/// <summary>A spark of <paramref name="system"/> that starts at <paramref name="start"/> with
		/// <paramref name="speed"/> and lives at most <paramref name="lifetime"/> ticks.</summary>
		public Spark(SparkSystem system, SparkSystemInfo info, WPos start, WVec speed, int lifetime)
		{
			this.system = system;
			width = info.Width;
			motion = new SparkMotion(speed, info.Gravity);
			colors = new SparkColors(info.Colors, info.ColorSpeed);
			this.start = start;
			this.lifetime = lifetime;
			pos = before = start;
		}

		public void Tick(World world)
		{
			motion.Tick();
			colors.Tick();
			before = pos;
			pos = start + motion.Offset;

			if (++ticks == lifetime || world.Map.DistanceAboveTerrain(pos).Length <= 0)
			{
				world.AddFrameEndTask(w =>
				{
					w.Remove(this);
					system.SparkEnded();
				});
			}
		}

		public IEnumerable<IRenderable> Render(WorldRenderer wr)
		{
			if (wr.World.FogObscures(pos))
				return SpriteRenderable.None;

			return Line();
		}

		IEnumerable<IRenderable> Line()
		{
			yield return new BeamRenderable(before, 0, pos - before, BeamRenderableShape.Cylindrical, width, colors.Current);
		}
	}
}
