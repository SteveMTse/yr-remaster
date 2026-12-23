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

using OpenRA.Mods.YR.Effects;
using OpenRA.Mods.YR.Traits;

namespace OpenRA.Mods.YR.Missions
{
	/// <summary>An action that brings the lightning of the mission's storm device, which nobody need have.</summary>
	public interface IStormAction { }

	[Desc("A lightning storm at a waypoint, for as long as the storm device's own lasts.")]
	public sealed class LightningStormAction : PlaceAction, IStormAction
	{
		protected override void Act(CPos cell, MissionTriggers mission)
		{
			var power = mission.Info.StormPower;
			WeatherStorm.Begin(power, mission.World.Map.CenterOfCell(cell), power.Duration, mission.World);
		}
	}

	[Desc("A lightning storm over a random cell of the map.")]
	public sealed class StartStormAction : MissionAction, IStormAction
	{
		[FieldLoader.Require]
		[Desc("How many ticks the storm lasts.")]
		public readonly int Ticks = 0;

		public override void Run(MissionTrigger trigger)
		{
			var world = trigger.Mission.World;
			var cell = world.Map.ChooseRandomCell(world.SharedRandom);
			WeatherStorm.Begin(trigger.Mission.Info.StormPower, world.Map.CenterOfCell(cell), Ticks, world);
		}
	}

	[Desc("One bolt of the storm device's lightning strikes a waypoint.")]
	public sealed class LightningStrikeAction : PlaceAction, IStormAction
	{
		protected override void Act(CPos cell, MissionTriggers mission)
		{
			WeatherStorm.Strike(mission.Info.StormPower, mission.World.Map.CenterOfCell(cell), mission.World);
		}
	}
}
