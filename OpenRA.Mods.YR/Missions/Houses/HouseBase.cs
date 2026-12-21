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
using OpenRA.Mods.Common.Traits;
using OpenRA.Mods.YR.Traits;

namespace OpenRA.Mods.YR.Missions
{
	/// <summary>Has a computer's house put up what its plan's base lacks, one building at a time.</summary>
	public sealed class HouseBase
	{
		/// <summary>For how many looks a finished building waits for the house's own units to leave its place.</summary>
		const int Patience = 10;

		readonly MissionHouse house;
		readonly HouseFactories factories;
		readonly MissionTriggers mission;

		// What the house put up, not always where its plan has it. It may be gone since.
		readonly Dictionary<PlannedBuilding, Actor> built = new();

		// What found no place once it was finished, since the rest of the plan last had its turn.
		readonly HashSet<PlannedBuilding> givenUp = new();

		// Both or neither.
		PlannedBuilding next;
		HouseProject project;

		int looksWaited;

		public HouseBase(MissionHouse house, HouseFactories factories, MissionTriggers mission)
		{
			this.house = house;
			this.factories = factories;
			this.mission = mission;
		}

		/// <summary>Lets a tick go by for the building under way.</summary>
		public void Tick()
		{
			if (project != null && !project.Tick())
				project = null;
		}

		/// <summary>Begins the first building that is missing, or puts up the one that is finished.</summary>
		public void Look()
		{
			if (project == null)
				Begin();
			else if (Stands(next))
				Drop(); // A trigger has put it up since.
			else if (project.IsDone)
				PutUp();
			else
				project.Look();
		}

		void Begin()
		{
			looksWaited = 0;
			foreach (var planned in house.Info.Base)
			{
				var type = house.Player.World.Map.Rules.Actors[planned.Type];
				if (givenUp.Contains(planned) || Stands(planned) || PlaceFor(planned) == null)
					continue;

				var queue = factories.QueueFor(type);
				if (queue == null)
					continue;

				next = planned;
				project = new HouseProject(type, queue);
				return;
			}

			givenUp.Clear();
		}

		void PutUp()
		{
			var place = PlaceFor(next);
			if (place == null)
			{
				givenUp.Add(next);
				Drop();
				return;
			}

			looksWaited++;
			if (!house.Buildings.TryClear(next.Type, place.Value))
				return;

			var planned = next;
			house.Buildings.PutUp(planned.Type, place.Value, building =>
			{
				built[planned] = building;
				mission.ReportBuilt(building);

				// Until then it is the house's to put up elsewhere: something else may take the ground first.
				project = null;
			});
		}

		void Drop()
		{
			project.Cancel();
			project = null;
		}

		/// <summary>Whether a planned building is there, in its own place or where the house found room for it.</summary>
		bool Stands(PlannedBuilding planned)
		{
			return (built.TryGetValue(planned, out var building) && building.IsInWorld)
				|| house.Buildings.Stands(planned.Type, planned.Cell);
		}

		/// <summary>
		/// The cell at which a planned building goes up: its own, or the nearest with room if something stands in its place
		/// and stays there. Null if there is none near, and for a wall, which is of no use elsewhere.
		/// </summary>
		CPos? PlaceFor(PlannedBuilding planned)
		{
			if (looksWaited < Patience && house.Buildings.MayClear(planned.Type, planned.Cell))
				return planned.Cell;

			var isWall = house.Player.World.Map.Rules.Actors[planned.Type].HasTraitInfo<LineBuildInfo>();
			return isWall ? null : house.Buildings.NearestPlace(planned.Type, planned.Cell);
		}
	}
}
