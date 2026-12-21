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
using OpenRA.Mods.Common;
using OpenRA.Mods.Common.Traits;
using OpenRA.Mods.YR.Activities;
using OpenRA.Primitives;

namespace OpenRA.Mods.YR.Missions
{
	/// <summary>The planes that a team's reinforcements jump from.</summary>
	public static class TeamPlanes
	{
		// So far one plane flies behind another.
		static readonly WDist Gap = WDist.FromCells(8);

		/// <summary>Whether an actor can jump from a plane.</summary>
		public static bool CanJump(ActorInfo actor)
		{
			return actor.HasTraitInfo<ParachutableInfo>() && actor.HasTraitInfo<PassengerInfo>();
		}

		/// <summary>
		/// Sends as many planes as members of a team need that aren't in the world yet, one behind the other, to drop them at
		/// a cell. They come from over the waypoint that the team's type names, or else from their house's side of the map.
		/// </summary>
		public static void Send(MissionTeam team, IEnumerable<Actor> jumpers, CPos cell)
		{
			var world = team.Teams.World;
			var type = team.Teams.Info.Plane;
			var altitude = new WVec(0, 0, world.Map.Rules.Actors[type].TraitInfo<AircraftInfo>().CruiseAltitude.Length);
			var place = world.Map.CenterOfCell(cell) + altitude;
			var way = WayTo(team, world.Map.CenterOfCell(cell));
			var distance = (world.Map.DistanceToEdge(place, -way) + DropPassengers.Cordon).Length;

			Actor plane = null;
			foreach (var jumper in jumpers)
			{
				if (plane == null || !plane.Trait<Cargo>().CanLoad(jumper))
				{
					plane = world.CreateActor(type, new TypeDictionary
					{
						new OwnerInit(team.Owner),
						new CenterPositionInit(place - distance * way / 1024),
						new FacingInit(way.Yaw)
					});

					// Where no cell below is free, nobody jumps.
					plane.Trait<ParaDrop>().SetLZ(cell, true);
					plane.QueueActivity(new DropPassengers(plane, place));
					distance += Gap.Length;
				}

				plane.Trait<Cargo>().Load(plane, jumper);
			}
		}

		/// <summary>The direction in which a team's planes come to a place, 1024 long.</summary>
		static WVec WayTo(MissionTeam team, WPos place)
		{
			var mission = team.Teams.Mission;
			if (team.Info.TransportWaypoint is int waypoint)
			{
				var way = place - team.Teams.World.Map.CenterOfCell(mission.Waypoint(waypoint));
				if (way.HorizontalLength > 0)
					return new WVec(way.X, way.Y, 0) * 1024 / way.HorizontalLength;
			}

			return mission.Houses.Of(team.Owner).Info.Edge switch
			{
				MapEdge.East => new WVec(-1024, 0, 0),
				MapEdge.South => new WVec(0, -1024, 0),
				MapEdge.West => new WVec(1024, 0, 0),
				_ => new WVec(0, 1024, 0)
			};
		}
	}
}
