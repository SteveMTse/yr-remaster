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
	/// <summary>An action on one of the mission's variables.</summary>
	public abstract class VariableAction : MissionAction
	{
		[FieldLoader.Require]
		[Desc("The variable's number.")]
		public readonly int Variable = 0;
	}

	[Desc("Turns a variable of this mission on.")]
	public sealed class SetLocalAction : VariableAction
	{
		public override void Run(MissionTrigger trigger, in MissionMoment moment)
		{
			trigger.State.Locals[Variable] = true;
		}
	}

	[Desc("Turns a variable of this mission off.")]
	public sealed class ClearLocalAction : VariableAction
	{
		public override void Run(MissionTrigger trigger, in MissionMoment moment)
		{
			trigger.State.Locals[Variable] = false;
		}
	}

	[Desc("Turns a variable that the campaign's missions share on.")]
	public sealed class SetGlobalAction : VariableAction
	{
		public override void Run(MissionTrigger trigger, in MissionMoment moment)
		{
			trigger.State.Globals[Variable] = true;
		}
	}
}
