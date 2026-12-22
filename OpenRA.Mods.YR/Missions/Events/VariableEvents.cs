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
	/// <summary>An event that asks for one of the mission's variables.</summary>
	public abstract class VariableEvent : MissionEvent
	{
		[FieldLoader.Require]
		[Desc("The variable's number.")]
		public readonly int Variable = 0;

		public override bool IsCondition => true;
	}

	[Desc("A variable of this mission is on.")]
	public sealed class LocalSetEvent : VariableEvent
	{
		public override bool IsMet(MissionTrigger trigger, in MissionMoment moment)
		{
			return trigger.State.Locals[Variable];
		}
	}

	[Desc("A variable of this mission is off.")]
	public sealed class LocalClearEvent : VariableEvent
	{
		public override bool IsMet(MissionTrigger trigger, in MissionMoment moment)
		{
			return !trigger.State.Locals[Variable];
		}
	}

	[Desc("A variable that the campaign's missions share is on.")]
	public sealed class GlobalSetEvent : VariableEvent
	{
		public override bool IsMet(MissionTrigger trigger, in MissionMoment moment)
		{
			return trigger.State.Globals[Variable];
		}
	}

	[Desc("A variable that the campaign's missions share is off.")]
	public sealed class GlobalClearEvent : VariableEvent
	{
		public override bool IsMet(MissionTrigger trigger, in MissionMoment moment)
		{
			return !trigger.State.Globals[Variable];
		}
	}
}
