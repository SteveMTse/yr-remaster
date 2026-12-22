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
	/// <summary>An action that says how the mission ends for one house, and with that for the player.</summary>
	public abstract class OutcomeAction : MissionAction
	{
		[FieldLoader.Require]
		[MissionReference(MissionPart.House)]
		[Desc("The house.")]
		public readonly string House = null;

		/// <summary>Whether the house wins.</summary>
		protected abstract bool IsWon { get; }

		public override void Run(MissionTrigger trigger, in MissionMoment moment)
		{
			// What another house wins, the player loses.
			var isPlayers = trigger.Mission.House(House) == trigger.Mission.Human;
			trigger.Mission.Goals.End(IsWon == isPlayers);
		}
	}

	[Desc("Ends the mission: the house has won it.")]
	public sealed class WinAction : OutcomeAction
	{
		protected override bool IsWon => true;
	}

	[Desc("Ends the mission: the house has lost it.")]
	public sealed class LoseAction : OutcomeAction
	{
		protected override bool IsWon => false;
	}

	[Desc("Ends the mission: the player has lost it.")]
	public sealed class AnnounceLoseAction : MissionAction
	{
		public override void Run(MissionTrigger trigger, in MissionMoment moment)
		{
			trigger.Mission.Goals.End(false);
		}
	}
}
