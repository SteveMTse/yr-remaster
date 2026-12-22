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

namespace OpenRA.Mods.YR
{
	/// <summary>
	/// The colour of a spark, which goes from each of its colours to the next and keeps the last. On each tick it goes a
	/// share of the way, and what goes past the next colour counts towards the one after it.
	/// </summary>
	public sealed class SparkColors
	{
		readonly Color[] colors;
		readonly int speed;
		int from;
		int progress;

		/// <summary>A spark of the first of <paramref name="colors"/> that has yet to live its first tick.</summary>
		/// <param name="colors">Its colours, in turn: at least one.</param>
		/// <param name="speed">The share of the way to the next colour that it goes on each tick, in thousandths: not below
		/// zero.</param>
		public SparkColors(Color[] colors, int speed)
		{
			if (colors == null || colors.Length == 0)
				throw new ArgumentException("A spark needs at least one colour.", nameof(colors));

			if (speed < 0)
				throw new ArgumentOutOfRangeException(nameof(speed), speed, "A spark's colours don't go back.");

			this.colors = colors;
			this.speed = speed;
		}

		/// <summary>Its colour: the one it comes from, and of the next, the share of the way that it has gone.</summary>
		public Color Current
		{
			get
			{
				var a = colors[from];
				if (progress == 0)
					return a;

				var b = colors[from + 1];
				return Color.FromArgb(Towards(a.R, b.R), Towards(a.G, b.G), Towards(a.B, b.B));
			}
		}

		/// <summary>Lives one tick: goes its share of the way.</summary>
		public void Tick()
		{
			var last = colors.Length - 1;
			if (from == last)
				return;

			// Long, so that a speed near int.MaxValue can't wrap the progress round.
			var gone = (long)progress + speed;
			while (gone >= 1000 && from < last)
			{
				gone -= 1000;
				from++;
			}

			progress = from == last ? 0 : (int)gone;
		}

		int Towards(byte a, byte b)
		{
			return a + (b - a) * progress / 1000;
		}
	}
}
