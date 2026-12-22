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

using System.Linq;
using OpenRA.Mods.Common;
using OpenRA.Mods.Common.Traits;
using OpenRA.Mods.YR.Traits;
using OpenRA.Primitives;

namespace OpenRA.Mods.YR.Missions
{
	/// <summary>Where a computer's house builds: the engine's production queues, each while a factory for it stands.</summary>
	public sealed class HouseFactories
	{
		/// <summary>What the mod's rules ask for where nobody is to build a type. A mission's rules ask for another that only
		/// begins with this where its player alone isn't to (WITHHELD in tools/import/mission_rules.py).</summary>
		const string Unbuildable = "~disabled";

		readonly Player player;
		readonly MissionCensus<Player> census;
		readonly ProductionQueue[] queues;
		readonly MissionTechLevels techLevels;

		public HouseFactories(Player player, MissionCensus<Player> census)
		{
			this.player = player;
			this.census = census;
			queues = player.PlayerActor.TraitsImplementing<ProductionQueue>().ToArray();
			techLevels = player.PlayerActor.Trait<MissionTechLevels>();
		}

		/// <summary>
		/// The queue in which the house can build a type now, or null. The house needs a factory, though not what a person
		/// would need beside it, and it keeps to the type's limit.
		/// </summary>
		public ProductionQueue QueueFor(ActorInfo type)
		{
			var buildable = type.TraitInfoOrDefault<BuildableInfo>();
			if (buildable == null || buildable.Prerequisites.Contains(Unbuildable) || !techLevels.Allows(type.Name)
				|| HasAllItMay(type.Name, buildable.BuildLimit))
				return null;

			return queues.FirstOrDefault(q => q.Enabled && buildable.Queue.Contains(q.Info.Type));
		}

		/// <summary>Has a finished unit leave a factory. Returns false while no factory has an exit free.</summary>
		public bool TrySendOut(HouseProject unit)
		{
			var kind = unit.Type.TraitInfo<BuildableInfo>().BuildAtProductionType ?? unit.Queue.Info.Type;
			foreach (var factory in player.World.ActorsWithTrait<Production>())
			{
				if (factory.Actor.Owner != player || !factory.Trait.Info.Produces.Contains(kind))
					continue;

				var inits = new TypeDictionary
				{
					new OwnerInit(player),
					new FactionInit(BuildableInfo.GetInitialFaction(unit.Type, factory.Trait.Faction)),
				};

				if (factory.Trait.Produce(factory.Actor, unit.Type, kind, inits, unit.Cost))
					return true;
			}

			return false;
		}

		bool HasAllItMay(string type, int limit)
		{
			return limit > 0 && census.CountType(player, type) >= limit;
		}
	}
}
