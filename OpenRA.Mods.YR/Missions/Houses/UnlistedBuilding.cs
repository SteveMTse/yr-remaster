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

using OpenRA.Mods.Common.Traits;

namespace OpenRA.Mods.YR.Missions
{
	/// <summary>
	/// A building in a computer's base plan that nobody builds otherwise, so that no queue lists it, as the original's
	/// plans may have (D-207). It takes the time and the money that the engine would give it with a buildable's defaults,
	/// pays as the work goes on and slows down in low power, as a listed one does.
	/// </summary>
	public sealed class UnlistedBuilding : IHouseProject
	{
		static readonly BuildableInfo Defaults = new();

		readonly ActorInfo type;
		readonly ProductionQueue queue;
		readonly PlayerResources resources;
		readonly PowerManager power;
		readonly int cost;

		// Set by the first tick, as the engine sets a listed one's.
		int totalTime;
		int remainingTime;

		// How far the work is from its next step while the power is low, as the engine counts it.
		int slowdown;

		int cashPaid;
		int resourcesPaid;
		bool isPaused;

		/// <summary>Begins to build a type that has no <see cref="BuildableInfo"/> in a queue of its house's yard.</summary>
		public UnlistedBuilding(ActorInfo type, ProductionQueue queue)
		{
			this.type = type;
			this.queue = queue;
			resources = queue.Actor.Trait<PlayerResources>();
			power = queue.Actor.TraitOrDefault<PowerManager>();
			cost = queue.GetProductionCost(type);
		}

		public bool IsDone => totalTime > 0 && remainingTime == 0;

		public bool Tick()
		{
			if (!queue.Enabled)
			{
				Cancel();
				return false;
			}

			if (totalTime == 0)
			{
				var time = queue.GetBuildTime(type, Defaults);
				totalTime = remainingTime = time > 0 ? time : 1;
			}

			// Low power holds the work back only while it goes on at all, as the engine counts it: last.
			if (isPaused || IsDone || IsHeldBack())
				return true;

			// What is left to pay once this tick is over falls in step with the time that is left, as the engine has it.
			var left = remainingTime == 1 ? 0 : cost * remainingTime / totalTime;
			var due = cost - cashPaid - resourcesPaid - left;
			if (due > 0)
			{
				var fromResources = resources.Resources < due ? resources.Resources : due;
				if (!resources.TakeCash(due))
					return true;

				resourcesPaid += fromResources;
				cashPaid += due - fromResources;
			}

			remainingTime--;
			return true;
		}

		public void Look()
		{
			isPaused = queue.MostLikelyProducer().Trait?.IsTraitPaused ?? true;
		}

		public void Cancel()
		{
			resources.GiveResources(resourcesPaid);
			resources.GiveCash(cashPaid);
			resourcesPaid = cashPaid = 0;
		}

		bool IsHeldBack()
		{
			if (power == null || power.PowerState == PowerState.Normal)
				return false;

			slowdown -= 100;
			if (slowdown >= 0)
				return true;

			slowdown += queue.Info.LowPowerModifier;
			return false;
		}
	}
}
