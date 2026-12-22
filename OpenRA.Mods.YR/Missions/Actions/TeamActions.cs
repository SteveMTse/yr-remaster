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

		/// <summary>
		/// Whose team the action makes: its type's own house's, or the trigger's for a type of none. A trigger may name
		/// another house than the type's.
		/// </summary>
		protected Player HouseOf(MissionTrigger trigger)
		{
			var own = trigger.Mission.Teams.Type(Team).House;
			return own == null ? trigger.House : trigger.Mission.House(own);
		}
	}

	[Desc("The team type's house, or the trigger's if it has none, makes a team, of the units that it has first.")]
	public sealed class CreateTeamAction : TeamAction
	{
		public override void Run(MissionTrigger trigger)
		{
			trigger.Mission.Teams.Create(Team, HouseOf(trigger));
		}
	}

	[Desc("Every team of the type breaks up. Its members stay.")]
	public sealed class DestroyTeamAction : TeamAction
	{
		public override void Run(MissionTrigger trigger)
		{
			trigger.Mission.Teams.Destroy(Team);
		}
	}

	[Desc("A whole team arrives at its own waypoint, for its type's house, or for the trigger's if that has none.")]
	public sealed class ReinforceAction : TeamAction
	{
		public override void Run(MissionTrigger trigger)
		{
			trigger.Mission.Teams.Reinforce(Team, HouseOf(trigger));
		}
	}

	/// <summary>An action that brings a whole team to a waypoint of its own.</summary>
	public abstract class ReinforceWaypointAction : TeamAction
	{
		[FieldLoader.Require]
		[MissionReference(MissionPart.Waypoint)]
		[Desc("Where the team arrives.")]
		public readonly int Waypoint = 0;

		/// <summary>Whether the team comes by chronosphere.</summary>
		protected abstract bool ByChronosphere { get; }

		public override void Run(MissionTrigger trigger)
		{
			var mission = trigger.Mission;
			mission.Teams.Reinforce(Team, HouseOf(trigger), mission.Waypoint(Waypoint), ByChronosphere);
		}
	}

	[Desc("A whole team arrives at a waypoint, for the same house as with Reinforce.")]
	public sealed class ReinforceAtAction : ReinforceWaypointAction
	{
		protected override bool ByChronosphere => false;
	}

	[Desc("A whole team arrives at a waypoint in the chronosphere's flash, for the same house as with Reinforce.")]
	public sealed class ReinforceByChronosphereAction : ReinforceWaypointAction
	{
		protected override bool ByChronosphere => true;
	}

	[Desc("The members of every team of the type flash.")]
	public sealed class FlashTeamAction : TeamAction
	{
		[FieldLoader.Require]
		[Desc("For how many ticks.")]
		public readonly int Ticks = 0;

		public override void Run(MissionTrigger trigger)
		{
			foreach (var team in trigger.Mission.Teams.Teams)
				if (team.Info.Id == Team)
					foreach (var member in team.Members)
						if (member.IsInWorld)
							trigger.Mission.View.Flash(member, Ticks);
		}
	}
}
