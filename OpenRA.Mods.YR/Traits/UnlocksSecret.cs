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
using System.Linq;
using OpenRA.Mods.Common.Traits;
using OpenRA.Traits;

namespace OpenRA.Mods.YR.Traits
{
	[Desc("Holds one of the items, picked at random when the building is created. Whoever owns the building can build that",
		"item wherever he can build its kind, whatever else it asks for (docs/design/tech-buildings.md).")]
	public class UnlocksSecretInfo : TraitInfo
	{
		[ActorReference(typeof(BuildableInfo))]
		[Desc("The items one is picked from. No two buildings hold the same one, so with more buildings than items some hold",
			"none.")]
		public readonly string[] Items = Array.Empty<string>();

		public override object Create(ActorInitializer init) { return new UnlocksSecret(this); }
	}

	public class UnlocksSecret : INotifyCreated, INotifyAddedToWorld, INotifyRemovedFromWorld
	{
		static readonly string[] NoPrerequisites = Array.Empty<string>();

		readonly UnlocksSecretInfo info;

		string item;

		public UnlocksSecret(UnlocksSecretInfo info)
		{
			this.info = info;
		}

		void INotifyCreated.Created(Actor self)
		{
			var taken = self.World.ActorsWithTrait<UnlocksSecret>().Select(other => other.Trait.item).ToHashSet();
			item = info.Items.Where(candidate => !taken.Contains(candidate)).RandomOrDefault(self.World.SharedRandom);
		}

		// The engine takes a building out of the world while it changes hands, so these two see each owner come and go.
		void INotifyAddedToWorld.AddedToWorld(Actor self)
		{
			AskFor(self.Owner, NoPrerequisites);
		}

		void INotifyRemovedFromWorld.RemovedFromWorld(Actor self)
		{
			if (item != null)
				AskFor(self.Owner, Buildable(self.World).Prerequisites);
		}

		BuildableInfo Buildable(World world)
		{
			return world.Map.Rules.Actors[item].TraitInfo<BuildableInfo>();
		}

		// Puts the item back into the player's tech tree, for each of his queues that builds its kind, with these to ask for.
		void AskFor(Player player, string[] prerequisites)
		{
			if (item == null)
				return;

			var buildable = Buildable(player.World);
			var techTree = player.PlayerActor.Trait<TechTree>();
			techTree.Remove(item);
			foreach (var queue in player.PlayerActor.TraitsImplementing<ProductionQueue>())
				if (queue.IsValidFaction && buildable.Queue.Contains(queue.Info.Type))
					techTree.Add(item, prerequisites, buildable.BuildLimit, queue);

			techTree.Update();
		}
	}
}
