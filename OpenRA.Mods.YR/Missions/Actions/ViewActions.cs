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
using OpenRA.Mods.Common.Traits;
using OpenRA.Mods.YR.Traits;
using OpenRA.Traits;

namespace OpenRA.Mods.YR.Missions
{
	[Desc("The player sees the whole map.")]
	public sealed class RevealMapAction : MissionAction
	{
		public override void Run(MissionTrigger trigger, in MissionMoment moment)
		{
			trigger.Mission.Human.Shroud.ExploreAll();
		}
	}

	[Desc("The player sees no more of the map than what their units and buildings see.")]
	public sealed class ReshroudMapAction : MissionAction
	{
		public override void Run(MissionTrigger trigger, in MissionMoment moment)
		{
			trigger.Mission.Human.Shroud.ResetExploration();
		}
	}

	/// <summary>An action that has to do with a place on the map.</summary>
	public abstract class PlaceAction : MissionAction
	{
		[FieldLoader.Require]
		[MissionReference(MissionPart.Waypoint)]
		[Desc("The place.")]
		public readonly int Waypoint = 0;

		public sealed override void Run(MissionTrigger trigger, in MissionMoment moment)
		{
			Act(trigger.Mission.Waypoint(Waypoint), trigger.Mission);
		}

		protected abstract void Act(CPos cell, MissionTriggers mission);
	}

	[Desc("The player sees the map around a waypoint.")]
	public sealed class RevealAroundAction : PlaceAction
	{
		protected override void Act(CPos cell, MissionTriggers mission)
		{
			mission.Human.Shroud.ExploreProjectedCells(
				Shroud.ProjectedCellsInRange(mission.World.Map, cell, mission.Info.RevealRadius));
		}
	}

	[Desc("The player sees every cell that can be reached from a waypoint by ground.")]
	public sealed class RevealZoneOfAction : PlaceAction
	{
		protected override void Act(CPos cell, MissionTriggers mission)
		{
			var map = mission.World.Map;
			var paths = mission.World.WorldActor.Trait<IPathFinder>();
			var locomotor = mission.World.WorldActor.TraitsImplementing<Locomotor>()
				.First(l => l.Info.Name == mission.Info.ZoneLocomotor);

			mission.Human.Shroud.ExploreProjectedCells(map.AllCells
				.Where(c => map.Contains(c) && paths.PathExistsForLocomotor(locomotor, cell, c))
				.SelectMany(c => map.ProjectedCellsCovering(c.ToMPos(map))));
		}
	}

	[Desc("The camera glides to a waypoint.")]
	public sealed class MoveCameraAction : PlaceAction
	{
		[Desc("How fast: 0 is the slowest.")]
		public readonly int Speed = 0;

		protected override void Act(CPos cell, MissionTriggers mission)
		{
			mission.View.GlideTo(cell, Speed);
		}
	}

	[Desc("The camera is at a waypoint at once.")]
	public sealed class JumpCameraAction : PlaceAction
	{
		protected override void Act(CPos cell, MissionTriggers mission)
		{
			mission.View.JumpTo(cell);
		}
	}

	[Desc("The player can only watch from now on.")]
	public sealed class LockInputAction : MissionAction
	{
		public override void Run(MissionTrigger trigger, in MissionMoment moment)
		{
			trigger.Mission.View.LockInput();
		}
	}

	[Desc("The player can play again.")]
	public sealed class UnlockInputAction : MissionAction
	{
		public override void Run(MissionTrigger trigger, in MissionMoment moment)
		{
			trigger.Mission.View.UnlockInput();
		}
	}

	[Desc("Every building of a type flashes, whoever's it is.")]
	public sealed class FlashBuildingsAction : MissionAction
	{
		[FieldLoader.Require]
		[MissionReference(MissionPart.Building)]
		[Desc("The type.")]
		public readonly string Type = null;

		[FieldLoader.Require]
		[Desc("For how many ticks.")]
		public readonly int Ticks = 0;

		public override void Run(MissionTrigger trigger, in MissionMoment moment)
		{
			foreach (var building in trigger.Mission.World.ActorsHavingTrait<MissionActor>())
				if (building.Info.Name == Type && building.IsInWorld)
					trigger.Mission.View.Flash(building, Ticks);
		}
	}

	[Desc("The radar shows the player a waypoint.")]
	public sealed class RadarEventAction : PlaceAction
	{
		protected override void Act(CPos cell, MissionTriggers mission)
		{
			mission.View.PointOut(cell);
		}
	}

	[Desc("The player's radar is dark for a while.")]
	public sealed class BlackoutRadarAction : MissionAction
	{
		[FieldLoader.Require]
		[Desc("For how many ticks.")]
		public readonly int Ticks = 0;

		public override void Run(MissionTrigger trigger, in MissionMoment moment)
		{
			trigger.Mission.View.BlackOutRadar(Ticks);
		}
	}

	[Desc("The player's view of the world loses its colour, as by a chronosphere, and gets it back by and by.")]
	public sealed class ChronoScreenAction : MissionAction
	{
		[FieldLoader.Require]
		[Desc("After how many ticks it has it back.")]
		public readonly int Ticks = 0;

		public override void Run(MissionTrigger trigger, in MissionMoment moment)
		{
			trigger.Mission.World.WorldActor.Trait<ChronoScreen>().Play(Ticks);
		}
	}
}
