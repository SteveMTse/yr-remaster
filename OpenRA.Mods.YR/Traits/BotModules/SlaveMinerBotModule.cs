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
using OpenRA.Mods.Common;
using OpenRA.Mods.Common.Traits;
using OpenRA.Traits;

namespace OpenRA.Mods.YR.Traits
{
	[TraitLocation(SystemActors.Player)]
	[Desc("Trains a bot more slave miners while it has too few, if it can. A slave miner is one actor while it drives and another once it is",
		"deployed, so neither the unit builder's limits nor the harvester module can count them.")]
	public class SlaveMinerBotModuleInfo : ConditionalTraitInfo
	{
		[FieldLoader.Require]
		[ActorReference]
		[Desc("Every form of the slave miner, driving and deployed.")]
		public readonly HashSet<string> MinerTypes = new();

		[FieldLoader.Require]
		[ActorReference]
		[Desc("The form a war factory builds.")]
		public readonly string BuildType = null;

		[Desc("How many the bot trains up to.")]
		public readonly int Count = 1;

		[Desc("Ticks between two counts.")]
		public readonly int ScanInterval = 125;

		public override void RulesetLoaded(Ruleset rules, ActorInfo ai)
		{
			base.RulesetLoaded(rules, ai);

			if (Count < 0)
				throw new YamlException($"{ai.Name}: {nameof(Count)} must be at least 0, but was {Count}.");

			if (ScanInterval < 1)
				throw new YamlException($"{ai.Name}: {nameof(ScanInterval)} must be at least 1, but was {ScanInterval}.");

			if (!MinerTypes.Contains(BuildType))
				throw new YamlException($"{ai.Name}: {nameof(BuildType)} must be one of {nameof(MinerTypes)}, but was {BuildType}.");
		}

		public override object Create(ActorInitializer init) { return new SlaveMinerBotModule(init.Self, this); }
	}

	public class SlaveMinerBotModule : ConditionalTrait<SlaveMinerBotModuleInfo>, IBotTick, INotifyActorDisposing
	{
		readonly ActorIndex.OwnerAndNames miners;
		readonly World world;
		readonly Player player;
		IBotRequestUnitProduction[] requestUnitProduction;
		int scanTicks;
		bool wasMissing;

		public SlaveMinerBotModule(Actor self, SlaveMinerBotModuleInfo info)
			: base(info)
		{
			world = self.World;
			player = self.Owner;
			miners = new ActorIndex.OwnerAndNames(world, info.MinerTypes, player);
		}

		protected override void Created(Actor self)
		{
			requestUnitProduction = self.Owner.PlayerActor.TraitsImplementing<IBotRequestUnitProduction>().ToArray();
			base.Created(self);
		}

		protected override void TraitEnabled(Actor self)
		{
			// Bots that all looked on the same tick would slow that tick down.
			scanTicks = world.LocalRandom.Next(Info.ScanInterval);
		}

		void IBotTick.BotTick(IBot bot)
		{
			if (--scanTicks > 0)
				return;

			scanTicks = Info.ScanInterval;

			var unitBuilder = requestUnitProduction.FirstEnabledTraitOrDefault();
			if (unitBuilder == null)
				return;

			var expected = LivingMiners() + MinersInProduction() + unitBuilder.RequestedProductionCount(bot, Info.BuildType);
			var isMissing = expected < Info.Count && CanBuildMiner();

			// The unit builder forgets a request as it gives the order, and the queue holds the miner only once the order
			// has gone round, so a single look may be one short.
			if (isMissing && wasMissing)
			{
				unitBuilder.RequestUnitProduction(bot, Info.BuildType);
				isMissing = false;
			}

			wasMissing = isMissing;
		}

		// The unit builder passes on any request, so without this a bot of another side would order miners all game long.
		bool CanBuildMiner()
		{
			foreach (var pair in world.ActorsWithTrait<ProductionQueue>())
			{
				if (pair.Actor.Owner != player || !pair.Trait.Enabled)
					continue;

				foreach (var item in pair.Trait.BuildableItems())
					if (item.Name == Info.BuildType)
						return true;
			}

			return false;
		}

		int LivingMiners()
		{
			var count = 0;
			foreach (var actor in miners.Actors)
				if (!actor.IsDead)
					count++;

			return count;
		}

		int MinersInProduction()
		{
			var count = 0;
			foreach (var pair in world.ActorsWithTrait<ProductionQueue>())
			{
				if (pair.Actor.Owner != player || !pair.Trait.Enabled)
					continue;

				foreach (var item in pair.Trait.AllQueued())
					if (item.Item == Info.BuildType)
						count++;
			}

			return count;
		}

		void INotifyActorDisposing.Disposing(Actor self)
		{
			miners.Dispose();
		}
	}
}
