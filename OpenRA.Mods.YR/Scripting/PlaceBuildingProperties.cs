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

		[Desc("True when a production queue of the player holds a building of the given type done, ready to place.")]
		public bool IsBuildingReady(string type)
		{
			return QueueHolding(type) != null;
		}

		[Desc("Place the building of the given type that a production queue of the player holds done, its top left",
			"corner at the cell, as a player's click does: a wall is built as a line to the player's walls in line with",
			"it. Returns false, and gives no order, when no queue holds one done or when the building may not stand",
			"there, where a click is refused too. A plug isn't placed this way.")]
		public bool PlaceBuilding(string type, CPos topLeft)
		{
			var world = Player.World;
			if (!world.Map.Rules.Actors.TryGetValue(type, out var actorInfo))
				throw new LuaException($"Unknown actor type '{type}'.");

			var buildingInfo = actorInfo.TraitInfoOrDefault<BuildingInfo>();
			if (buildingInfo == null || actorInfo.HasTraitInfo<PlugInfo>())
				throw new LuaException($"'{type}' isn't a building that a click places.");

			var queue = QueueHolding(type);
			if (queue == null)
				return false;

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

		ProductionQueue QueueHolding(string type)
		{
			return Player.World.ActorsWithTrait<ProductionQueue>()
				.Where(p => p.Actor.Owner == Player)
				.Select(p => p.Trait)
				.FirstOrDefault(q => q.AllQueued().Any(i => i.Done && i.Item == type));
		}
	}
}
