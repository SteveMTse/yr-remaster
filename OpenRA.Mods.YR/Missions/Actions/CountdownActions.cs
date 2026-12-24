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
	[Desc("Gives the countdown a new time and starts it.")]
	public sealed class SetTimerAction : MissionAction
	{
		[FieldLoader.Require]
		[Desc("How many seconds it counts down.")]
		public readonly int Seconds = 0;

		public override void Run(MissionTrigger trigger)
		{
			trigger.State.Countdown.Set(Seconds);
		}
	}

	[Desc("Has the countdown run on.")]
	public sealed class StartTimerAction : MissionAction
	{
		public override void Run(MissionTrigger trigger)
		{
			trigger.State.Countdown.Start();
		}
	}

	[Desc("Stops the countdown where it is.")]
	public sealed class StopTimerAction : MissionAction
	{
		public override void Run(MissionTrigger trigger)
		{
			trigger.State.Countdown.Stop();
		}
	}

	[Desc("Sets the text that stands beside the countdown on the player's screen.")]
	public sealed class TimerTextAction : MissionAction
	{
		[FieldLoader.Require]
		[MissionReference(MissionPart.Text)]
		[Desc("Its key.")]
		public readonly string Text = null;

		public override void Run(MissionTrigger trigger)
		{
			trigger.Mission.View.CountdownText = Text;
		}
	}

	[Desc("Adds time to the countdown.")]
	public sealed class ExtendTimerAction : MissionAction
	{
		[FieldLoader.Require]
		[Desc("How many seconds to add. Fewer than none take time away, but never more than is left.")]
		public readonly int Seconds = 0;

		public override void Run(MissionTrigger trigger)
		{
			trigger.State.Countdown.Extend(Seconds);
		}
	}
}
