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
using Eluant;
using OpenRA.Mods.Common.Traits;
using OpenRA.Scripting;
using OpenRA.Traits;

namespace OpenRA.Mods.YR.Scripting
{
	// The engine's scripting has no way to place what a queue has built: a mission creates its buildings outright. A
	// test of what a player may build where should go through the queue and the checks a player's click makes, as
	// these do.
	[ScriptPropertyGroup("Production")]
	public class PlaceBuildingProperties : ScriptPlayerProperties, Requires<PlaceBuildingInfo>
	{
		readonly IResolveOrder placeBuilding;

		public PlaceBuildingProperties(ScriptContext context, Player player)
			: base(context, player)
		{
			placeBuilding = player.PlayerActor.Trait<PlaceBuilding>();
		}

		[Desc("True when a production queue of the player that may still build the given type holds one done, ready",
			"to place.")]
		public bool IsBuildingReady(string type)
		{
			return QueueHolding(BuildingType(type)) != null;
		}

		[Desc("Place the building of the given type that a production queue of the player holds done, its top left",
			"corner at the cell, as a player's click does: a wall is built as a line to the player's walls in line with",
			"it. Returns true when it gives the order, and false, giving none, when no queue that may still build the",
			"type holds one done or when the building may not stand there, where a click is refused too. A plug isn't",
			"placed this way.")]
		public bool PlaceBuilding(string type, CPos topLeft)
		{
			var actorInfo = BuildingType(type);
			var queue = QueueHolding(actorInfo);
			if (queue == null)
				return false;

			var world = Player.World;
			var buildingInfo = actorInfo.TraitInfo<BuildingInfo>();
			if (!world.CanPlaceBuilding(topLeft, actorInfo, buildingInfo, null)
				|| !buildingInfo.IsCloseEnoughToBase(world, Player, actorInfo, topLeft))
				return false;

			var orderType = actorInfo.HasTraitInfo<LineBuildInfo>() ? "LineBuild" : "PlaceBuilding";
			placeBuilding.ResolveOrder(Player.PlayerActor, new Order(orderType, Player.PlayerActor, Target.FromCell(world, topLeft), false)
			{
				TargetString = type,
				ExtraData = queue.Actor.ActorID,
				SuppressVisualFeedback = true
			});

			return true;
		}

		ActorInfo BuildingType(string type)
		{
			if (!Player.World.Map.Rules.Actors.TryGetValue(type, out var actorInfo))
				throw new LuaException($"Unknown actor type '{type}'.");

			if (!actorInfo.HasTraitInfo<BuildingInfo>() || actorInfo.HasTraitInfo<PlugInfo>())
				throw new LuaException($"'{type}' isn't a building that a click places.");

			return actorInfo;
		}

		// The queue that the placement order goes to, chosen as the engine chooses it when the order arrives: one that
		// can build the type and holds one done. A queue that holds one but can't build it would drop the order.
		ProductionQueue QueueHolding(ActorInfo actorInfo)
		{
			return Player.World.ActorsWithTrait<ProductionQueue>()
				.Where(p => p.Actor.Owner == Player)
				.Select(p => p.Trait)
				.FirstOrDefault(q => q.CanBuild(actorInfo) && q.AllQueued().Any(i => i.Done && i.Item == actorInfo.Name));
		}
	}
}
