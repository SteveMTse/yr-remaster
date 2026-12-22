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
	[Desc("Does nothing.")]
	public sealed class NothingAction : MissionAction
	{
		public override void Run(MissionTrigger trigger) { }
	}

	/// <summary>
	/// An action on a trigger, its own or another. One that the mission's difficulty doesn't have is let be.
	/// </summary>
	public abstract class TriggerAction : MissionAction
	{
		[FieldLoader.Require]
		[MissionReference(MissionPart.Trigger)]
		[Desc("The trigger.")]
		public readonly string Trigger = null;

		public override void Run(MissionTrigger trigger)
		{
			var target = trigger.State.Trigger(Trigger);
			if (target != null)
				Change(target);
		}

		protected abstract void Change(MissionTrigger target);
	}

	[Desc("Has a trigger look at its events from now on, with nothing met yet and its clock at zero.")]
	public sealed class EnableTriggerAction : TriggerAction
	{
		protected override void Change(MissionTrigger target)
		{
			target.Enable();
		}
	}

	[Desc("Has a trigger look at nothing until it is enabled again.")]
	public sealed class DisableTriggerAction : TriggerAction
	{
		protected override void Change(MissionTrigger target)
		{
			target.Disable();
		}
	}

	[Desc("Takes a trigger out of the game.")]
	public sealed class DestroyTriggerAction : TriggerAction
	{
		protected override void Change(MissionTrigger target)
		{
			target.Destroy();
		}
	}

	[Desc("Springs a trigger at once, whatever its events say and even if it is disabled.")]
	public sealed class ForceTriggerAction : TriggerAction
	{
		protected override void Change(MissionTrigger target)
		{
			target.Tag.Force(target);
		}
	}

	[Desc("Destroys a tag, and every trigger that it carries.")]
	public sealed class DestroyTagAction : MissionAction
	{
		[FieldLoader.Require]
		[MissionReference(MissionPart.Tag)]
		[Desc("The tag.")]
		public readonly string Tag = null;

		public override void Run(MissionTrigger trigger)
		{
			trigger.State.Tag(Tag).Destroy();
		}
	}
}
