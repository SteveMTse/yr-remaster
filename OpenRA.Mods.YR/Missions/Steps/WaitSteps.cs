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

using OpenRA.Mods.Common.Activities;
using OpenRA.Mods.Common.Traits;
using OpenRA.Mods.YR.Traits;

namespace OpenRA.Mods.YR.Missions
{
	[Desc("The members stand where they are for a while.")]
	public sealed class GuardStep : MissionStep
	{
		const int SecondsInATenth = 6;

		[FieldLoader.Require]
		[Desc("For how many tenths of a minute.")]
		public readonly int Tenths = 0;

		int end;

		public override void Begin(MissionTeam team)
		{
			end = team.State.Now + MissionTime.Ticks(Tenths * SecondsInATenth);
		}

		public override bool IsDone(MissionTeam team)
		{
			return team.State.Now >= end;
		}
	}

	[Desc("Does nothing: the original has soldiers show one of their idle pictures, and ours show theirs by themselves.")]
	public sealed class IdleAnimationStep : MissionStep
	{
		[FieldLoader.Require]
		[Desc("Which of its idle pictures the original shows, of no use here.")]
		public readonly int AnimationNumber = 0;
	}

	[Desc("The step TakePosture with the posture Harvest, which MissionPosture hasn't got: the members that can harvest",
		"do so for as long as they are in the team, and the others stand. A slave is never sent.")]
	public sealed class TakePostureHarvestStep : MemberStep
	{
		// A miner stands still while it unloads, waits for its turn or finds no ore that it can reach, which isn't
		// being stuck.
		protected override bool IsPatient => true;

		// A slave works for its miner if it has one, and can't harvest if it hasn't: neither is the script's to send.
		protected override bool HasToMove(MissionTeam team, Actor member)
		{
			return member.Info.HasTraitInfo<HarvesterInfo>() && !member.Info.HasTraitInfo<SlaveChildInfo>();
		}

		protected override void Act(MissionTeam team, Actor member)
		{
			if (HasToMove(team, member))
				member.QueueActivity(false, new FindAndDeliverResources(member));
		}

		// One whose harvest was broken off begins anew.
		protected override bool IsThrough(MissionTeam team, Actor member)
		{
			return false;
		}
	}

	[Desc("The members flash.")]
	public sealed class FlashStep : MissionStep
	{
		[FieldLoader.Require]
		[Desc("For how many ticks.")]
		public readonly int Ticks = 0;

		public override void Begin(MissionTeam team)
		{
			foreach (var member in team.Members)
				if (member.IsInWorld)
					team.Teams.Mission.View.Flash(member, Ticks);
		}
	}

	[Desc("The members vanish, and whoever is aboard them.")]
	public sealed class DeleteTeamStep : MissionStep
	{
		public override void Begin(MissionTeam team)
		{
			foreach (var member in team.Members)
				member.Trait<MissionActor>().Vanish();

			team.End();
		}
	}

	[Desc("The team goes over to another house with all its members, and goes on as that house's.")]
	public sealed class ChangeHouseStep : MissionStep
	{
		[FieldLoader.Require]
		[MissionReference(MissionPart.House)]
		[Desc("The house.")]
		public readonly string House = null;

		public override void Begin(MissionTeam team)
		{
			team.GoOverTo(team.Teams.Mission.House(House));
		}
	}

	[Desc("The team goes on at another line of its script.")]
	public sealed class JumpToLineStep : MissionStep
	{
		[FieldLoader.Require]
		[Desc("The line, of which the first is 1.")]
		public readonly int Line = 0;

		public override void Begin(MissionTeam team)
		{
			team.JumpTo(Line - 1);
		}
	}

	[Desc("The team leaves its script and goes on with another.")]
	public sealed class ChangeScriptStep : MissionStep
	{
		[FieldLoader.Require]
		[MissionReference(MissionPart.Script)]
		[Desc("The script.")]
		public readonly string Script = null;

		public override void Begin(MissionTeam team)
		{
			team.Follow(team.Teams.Script(Script));
		}
	}

	[Desc("Sets one of the mission's own variables.")]
	public sealed class SetLocalStep : MissionStep
	{
		[FieldLoader.Require]
		[Desc("Its number.")]
		public readonly int Variable = 0;

		public override void Begin(MissionTeam team)
		{
			team.State.Locals[Variable] = true;
		}
	}

	[Desc("Clears one of the mission's own variables.")]
	public sealed class ClearLocalStep : MissionStep
	{
		[FieldLoader.Require]
		[Desc("Its number.")]
		public readonly int Variable = 0;

		public override void Begin(MissionTeam team)
		{
			team.State.Locals[Variable] = false;
		}
	}

	[Desc("Counts what the team does as a success, so that the AI trigger that had it made weighs more from then on.")]
	public sealed class RegisterSuccessStep : MissionStep
	{
		public override void Begin(MissionTeam team)
		{
			team.Succeed();
		}
	}
}
