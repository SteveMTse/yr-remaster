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
		/// <summary>A spark of the first of <paramref name="colors"/> that has yet to live its first tick.</summary>
		/// <param name="colors">Its colours, in turn: at least one.</param>
		/// <param name="speed">The share of the way to the next colour that it goes on each tick, in thousandths: not below
		/// zero.</param>
		public SparkColors(Color[] colors, int speed)
		{
			throw new NotImplementedException();
		}

		/// <summary>Its colour: the one it comes from, and of the next, the share of the way that it has gone.</summary>
		public Color Current => throw new NotImplementedException();

		/// <summary>Lives one tick: goes its share of the way.</summary>
		public void Tick()
		{
			throw new NotImplementedException();
		}
	}
}
