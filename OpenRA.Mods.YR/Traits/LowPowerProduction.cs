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
using OpenRA.Traits;

namespace OpenRA.Mods.YR.Traits
{
	[TraitLocation(SystemActors.Player)]
	[Desc("Slows the player's production while its power is low by how short of power it is, as the original does",
		"(docs/design/original-mechanics.md, D-411), in place of each queue's LowPowerModifier: the build speed loses the",
		"share of power missing times PenaltyModifier, and is then held between MinimumSpeed and MaximumSpeed.")]
	public class LowPowerProductionInfo : TraitInfo, Requires<PowerManagerInfo>, IRulesetLoaded
	{
		[Desc("The percentage of the build speed lost for each percent of the power drained that is not provided.")]
		public readonly int PenaltyModifier = 100;

		[Desc("The slowest build speed while power is low, as a percentage of the normal one.")]
		public readonly int MinimumSpeed = 50;

		[Desc("The fastest build speed while power is low, as a percentage of the normal one.")]
		public readonly int MaximumSpeed = 100;

		public void RulesetLoaded(Ruleset rules, ActorInfo ai)
		{
			if (PenaltyModifier < 0)
				throw new YamlException($"{nameof(LowPowerProduction)}: {nameof(PenaltyModifier)} must be at least 0, but was {PenaltyModifier}.");

			if (MinimumSpeed < 1 || MinimumSpeed > MaximumSpeed || MaximumSpeed > 100)
				throw new YamlException($"{nameof(LowPowerProduction)}: the speeds must keep 1 <= {nameof(MinimumSpeed)} <= " +
					$"{nameof(MaximumSpeed)} <= 100, but were {MinimumSpeed} and {MaximumSpeed}.");
		}

		public override object Create(ActorInitializer init) { return new LowPowerProduction(init.Self, this); }
	}

	public class LowPowerProduction : IProductionLowPowerModifier
	{
		readonly LowPowerProductionInfo info;
		readonly PowerManager power;

		public LowPowerProduction(Actor self, LowPowerProductionInfo info)
		{
			this.info = info;
			power = self.Trait<PowerManager>();
		}

		/// <summary>The build speed, as a percentage of the normal one, of a player who provides <paramref name="provided"/>
		/// power and drains <paramref name="drained"/>. A player not short of power builds at the normal speed.</summary>
		public static int Speed(int provided, int drained, int penaltyModifier, int minimumSpeed, int maximumSpeed)
		{
			if (provided >= drained)
				return 100;

			var providedPercent = provided <= 0 ? 0 : provided * 100 / drained;
			var speed = 100 - (100 - providedPercent) * penaltyModifier / 100;
			return speed.Clamp(minimumSpeed, maximumSpeed);
		}

		/// <summary>The percentage a build time is multiplied with at <paramref name="speed"/> percent of the normal speed.</summary>
		public static int BuildTimeModifier(int speed)
		{
			return 100 * 100 / speed;
		}

		int IProductionLowPowerModifier.LowPowerModifier(ProductionQueueInfo queue)
		{
			return BuildTimeModifier(Speed(power.PowerProvided, power.PowerDrained, info.PenaltyModifier, info.MinimumSpeed, info.MaximumSpeed));
		}
	}
}
