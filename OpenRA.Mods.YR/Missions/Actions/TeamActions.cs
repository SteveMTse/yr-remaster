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
	/// <summary>An action that has to do with the teams of one type.</summary>
	public abstract class TeamAction : MissionAction
	{
		[FieldLoader.Require]
		[MissionReference(MissionPart.Team)]
		[Desc("The team type.")]
		public readonly string Team = null;
	}

	[Desc("The trigger's house makes a team, of the units that it has first.")]
	public sealed class CreateTeamAction : TeamAction
	{
		public override void Run(MissionTrigger trigger, in MissionMoment moment)
		{
			trigger.Mission.Teams.Create(Team, trigger.House);
		}
	}

	[Desc("Every team of the type breaks up. Its members stay.")]
	public sealed class DestroyTeamAction : TeamAction
	{
		public override void Run(MissionTrigger trigger, in MissionMoment moment)
		{
			trigger.Mission.Teams.Destroy(Team);
		}
	}

	[Desc("A whole team arrives for its own house, at its own waypoint.")]
	public sealed class ReinforceAction : TeamAction
	{
		public override void Run(MissionTrigger trigger, in MissionMoment moment)
		{
			trigger.Mission.Teams.Reinforce(Team);
		}
	}

	/// <summary>An action that brings the trigger's house a whole team.</summary>
	public abstract class ReinforceHouseAction : TeamAction
	{
		[FieldLoader.Require]
		[MissionReference(MissionPart.Waypoint)]
		[Desc("Where the team arrives.")]
		public readonly int Waypoint = 0;

		/// <summary>Whether the team comes by chronosphere.</summary>
		protected abstract bool ByChronosphere { get; }

		public override void Run(MissionTrigger trigger, in MissionMoment moment)
		{
			var mission = trigger.Mission;
			mission.Teams.Reinforce(Team, trigger.House, mission.Waypoint(Waypoint), ByChronosphere);
		}
	}

	[Desc("A whole team arrives for the trigger's house.")]
	public sealed class ReinforceAtAction : ReinforceHouseAction
	{
		protected override bool ByChronosphere => false;
	}

	[Desc("A whole team arrives for the trigger's house, in the chronosphere's flash.")]
	public sealed class ReinforceByChronosphereAction : ReinforceHouseAction
	{
		protected override bool ByChronosphere => true;
	}

	[Desc("The members of every team of the type flash.")]
	public sealed class FlashTeamAction : TeamAction
	{
		[FieldLoader.Require]
		[Desc("For how many ticks.")]
		public readonly int Ticks = 0;

		public override void Run(MissionTrigger trigger, in MissionMoment moment)
		{
			foreach (var team in trigger.Mission.Teams.Teams)
				if (team.Info.Id == Team)
					foreach (var member in team.Members)
						if (member.IsInWorld)
							trigger.Mission.View.Flash(member, Ticks);
		}
	}
}
