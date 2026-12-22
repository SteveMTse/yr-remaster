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

namespace OpenRA.Mods.YR
{
	/// <summary>
	/// Where a puff of gas is, and when it hurts what is under it. The puff moves by the same step on every tick of its
	/// life, and pulses on every <see cref="PulseInterval"/>th tick of it, the first that many ticks after it starts.
	/// Its life ends after <see cref="Lifetime"/> ticks.
	/// </summary>
	public sealed class GasPuffMotion
	{
		/// <summary>A puff at <paramref name="start"/> that has yet to live its first tick.</summary>
		/// <param name="start">Where the puff starts.</param>
		/// <param name="step">How far the puff moves on each tick: the wind's step and its own.</param>
		/// <param name="lifetime">Ticks the puff lives: at least 1.</param>
		/// <param name="pulseInterval">Ticks between the puff's pulses: at least 1.</param>
		public GasPuffMotion(WPos start, WVec step, int lifetime, int pulseInterval)
		{
			if (lifetime < 1)
				throw new ArgumentOutOfRangeException(nameof(lifetime), lifetime, "A puff must live at least one tick.");

			if (pulseInterval < 1)
				throw new ArgumentOutOfRangeException(nameof(pulseInterval), pulseInterval, "A puff must wait at least one tick between pulses.");

			Position = start;
			Step = step;
			Lifetime = lifetime;
			PulseInterval = pulseInterval;
		}

		/// <summary>Where the puff is.</summary>
		public WPos Position { get; private set; }

		/// <summary>How far the puff moves on each tick.</summary>
		public WVec Step { get; }

		/// <summary>Ticks the puff lives.</summary>
		public int Lifetime { get; }

		/// <summary>Ticks between the puff's pulses.</summary>
		public int PulseInterval { get; }

		/// <summary>Ticks the puff has lived.</summary>
		public int Age { get; private set; }

		/// <summary>Whether the puff has lived all its ticks.</summary>
		public bool IsOver => Age >= Lifetime;

		/// <summary>
		/// Lives one tick of the puff: moves it by its step, then says whether it pulses on that tick. A puff that is over
		/// neither moves nor pulses.
		/// </summary>
		/// <returns>Whether the puff pulses on this tick.</returns>
		public bool Tick()
		{
			if (IsOver)
				return false;

			Age++;
			Position += Step;
			return Age % PulseInterval == 0;
		}
	}
}
