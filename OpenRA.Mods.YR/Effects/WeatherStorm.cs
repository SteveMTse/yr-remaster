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
using System.Linq;
using OpenRA.Effects;
using OpenRA.Graphics;
using OpenRA.Mods.RA2.Traits;
using OpenRA.Mods.RA2.Traits.SupportPowers;
using OpenRA.Traits;

namespace OpenRA.Mods.YR.Effects
{
	/// <summary>
	/// The weather device's lightning storm over a place, for a mission whose triggers bring it though nobody has the
	/// device. Its numbers are all the device's, and it counts them as the device does: on each of its ticks and
	/// one more, the place itself is struck once in every <c>HitDelay</c> + 1 ticks, and <c>ScatterCount</c> bolts
	/// strike at random offsets within <c>OffsetsX</c> and <c>OffsetsY</c> once in every <c>ScatterDelay</c> + 1.
	/// Like the device, it darkens the sky as it begins.
	/// </summary>
	public sealed class WeatherStorm : IEffect
	{
		readonly WeatherControlSupportPowerInfo power;
		readonly WPos center;
		int ticksLeft;
		int hitDelay;
		int scatterDelay;

		WeatherStorm(WeatherControlSupportPowerInfo power, WPos center, int ticks, World world)
		{
			this.power = power;
			this.center = center;
			ticksLeft = ticks;
			hitDelay = power.HitDelay;
			scatterDelay = power.ScatterDelay;

			if (string.IsNullOrEmpty(power.PaletteEffectType))
				return;

			foreach (var effect in world.WorldActor.TraitsImplementing<WeatherPaletteEffect>())
				if (effect.Info.Type == power.PaletteEffectType)
					effect.Enable(-1);
		}

		/// <summary>
		/// Begins a storm over a place for so many ticks. It comes into the world at the end of the tick, as the
		/// device's own does, since a trigger may spring while the world goes through its effects.
		/// </summary>
		public static void Begin(WeatherControlSupportPowerInfo power, WPos center, int ticks, World world)
		{
			world.AddFrameEndTask(w => w.Add(new WeatherStorm(power, center, ticks, w)));
		}

		/// <summary>One bolt of the device's lightning at a place, fired by nobody, like a trigger's blast.</summary>
		public static void Strike(WeatherControlSupportPowerInfo power, WPos place, World world)
		{
			power.WeaponInfo.Impact(Target.FromPos(place), world.WorldActor);
		}

		public void Tick(World world)
		{
			// The device's storm still strikes on the tick that ends it.
			var isOver = --ticksLeft < 0;

			if (--hitDelay < 0)
			{
				hitDelay = power.HitDelay;
				Strike(power, center, world);
			}

			if (--scatterDelay < 0)
			{
				scatterDelay = power.ScatterDelay;
				for (var i = 0; i < power.ScatterCount; i++)
				{
					var x = world.SharedRandom.Next(power.OffsetsX.X, power.OffsetsX.Y);
					var y = world.SharedRandom.Next(power.OffsetsY.X, power.OffsetsY.Y);
					Strike(power, center + new WVec(x, y, 0), world);
				}
			}

			if (isOver)
				world.AddFrameEndTask(w => w.Remove(this));
		}

		public IEnumerable<IRenderable> Render(WorldRenderer wr)
		{
			return Enumerable.Empty<IRenderable>();
		}
	}
}
