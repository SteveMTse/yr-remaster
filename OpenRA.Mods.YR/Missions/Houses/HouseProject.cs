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
	/// Something that a computer's house builds. It takes the time and the money that it would take a person, who pays as
	/// the work goes on: it slows down while the power is low, and waits while there is nothing to pay with.
	/// </summary>
	public sealed class HouseProject : IHouseProject
	{
		public readonly ActorInfo Type;
		public readonly ProductionQueue Queue;

		readonly PlayerResources resources;
		readonly ProductionItem item;

		/// <summary>Begins to build a type in a queue that takes it.</summary>
		public HouseProject(ActorInfo type, ProductionQueue queue)
		{
			Type = type;
			Queue = queue;

			var actor = queue.Actor;
			resources = actor.Trait<PlayerResources>();
			item = new ProductionItem(
				queue, type.Name, queue.GetProductionCost(type), actor.TraitOrDefault<PowerManager>(), null);
		}

		public int Cost => item.TotalCost;

		public bool IsDone => item.Done;

		/// <summary>
		/// Lets a tick go by. Returns false once the house has no factory for the project any more, and gives it its money
		/// back.
		/// </summary>
		public bool Tick()
		{
			if (!Queue.Enabled)
			{
				Cancel();
				return false;
			}

			item.Tick(resources);
			return true;
		}

		/// <summary>Has the project stand still while each factory for it does, as under a temporal beam.</summary>
		public void Look()
		{
			item.Pause(Queue.MostLikelyProducer().Trait?.IsTraitPaused ?? true);
		}

		/// <summary>Gives the house back what it paid.</summary>
		public void Cancel()
		{
			resources.GiveResources(item.ResourcesPaid);
			resources.GiveCash(item.TotalCost - item.RemainingCost - item.ResourcesPaid);
		}
	}
}
