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

namespace OpenRA.Mods.YR.Missions
{
	[Desc("Stands for an event that the mission player can't play yet, and is never met.")]
	public sealed class NotPlayedEvent : MissionEvent
	{
		[FieldLoader.Require]
		[Desc("The name of the event, without `Event`.")]
		public readonly string Name = null;

		bool isReported;

		public override bool IsMet(MissionTrigger trigger, in MissionMoment moment)
		{
			if (!isReported)
				trigger.State.ReportNotPlayed(Name + "Event");

			isReported = true;
			return false;
		}
	}

	[Desc("Stands for an action that the mission player can't play yet, and does nothing.")]
	public sealed class NotPlayedAction : MissionAction
	{
		[FieldLoader.Require]
		[Desc("The name of the action, without `Action`.")]
		public readonly string Name = null;

		public override void Run(MissionTrigger trigger)
		{
			trigger.State.ReportNotPlayed(Name + "Action");
		}
	}

	[Desc("Stands for a step that the mission player can't play yet: the team goes on to the next.")]
	public sealed class NotPlayedStep : MissionStep
	{
		[FieldLoader.Require]
		[Desc("The name of the step, without `Step`.")]
		public readonly string Name = null;

		public override void Begin(MissionTeam team)
		{
			team.State.ReportNotPlayed(Name + "Step");
		}
	}
}
