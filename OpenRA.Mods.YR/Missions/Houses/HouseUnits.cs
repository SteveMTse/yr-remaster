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
using OpenRA.Mods.Common.Traits;
using OpenRA.Mods.YR.Traits;

namespace OpenRA.Mods.YR.Missions
{
	/// <summary>Has a computer's house build the units that its teams lack and the miners that it lost.</summary>
	public sealed class HouseUnits
	{
		readonly MissionHouse house;
		readonly HouseFactories factories;
		readonly MissionTeams teams;
		readonly PlayerResources resources;

		// One for each queue at most.
		readonly List<HouseProject> projects = new();

		public HouseUnits(MissionHouse house, HouseFactories factories, MissionTeams teams)
		{
			this.house = house;
			this.factories = factories;
			this.teams = teams;
			resources = house.Player.PlayerActor.Trait<PlayerResources>();
		}

		/// <summary>Lets a tick go by for the units under way.</summary>
		public void Tick()
		{
			projects.RemoveAll(p => !p.Tick());
		}

		/// <summary>Begins what the house wants most in each queue that is free, and sends out what is finished.</summary>
		public void Look()
		{
			foreach (var project in projects)
				project.Look();

			foreach (var type in Wanted())
			{
				var queue = factories.QueueFor(type);
				if (queue != null && projects.All(p => p.Queue != queue) && CanPay(queue.GetProductionCost(type)))
					projects.Add(new HouseProject(type, queue));
			}

			// Last, as a unit joins its team only at the end of the tick: until then the team still seems to lack it.
			projects.RemoveAll(p => p.IsDone && factories.TrySendOut(p));
		}

		bool CanPay(int cost)
		{
			return cost <= resources.GetCashAndResources();
		}

		/// <summary>What the house would build, the most wanted first: its miners, then what its oldest team lacks.</summary>
		IEnumerable<ActorInfo> Wanted()
		{
			var lost = house.Info.ReplacesMiners ? LostMiners() : Enumerable.Empty<string>();
			var lacking = teams.Teams.Where(t => t.Owner == house.Player && !t.IsOver).SelectMany(t => t.Lacking);
			return lost.Concat(lacking).Distinct().Select(t => house.Player.World.Map.Rules.Actors[t]).ToList();
		}

		/// <summary>The miners of which the house has fewer than refineries that come with one.</summary>
		IEnumerable<string> LostMiners()
		{
			var mission = teams.Mission;
			var actors = house.Player.World.Map.Rules.Actors;
			return mission.Houses.Forces(house.Player, MissionForces.Buildings)
				.SelectMany(b => b.Actor.Info.TraitInfos<FreeActorInfo>())
				.Select(f => f.Actor.ToLowerInvariant())
				.Where(a => actors[a].HasTraitInfo<HarvesterInfo>())
				.GroupBy(a => a)
				.Where(g => g.Count() > mission.Census.CountType(house.Player, g.Key))
				.Select(g => g.Key);
		}
	}
}
