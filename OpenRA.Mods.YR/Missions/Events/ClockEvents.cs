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
	/// <summary>An event that is met once so much time has gone by since the trigger's clock started.</summary>
	public abstract class ClockEvent : MissionEvent
	{
		int due;

		/// <summary>The ticks that have to go by this time.</summary>
		protected abstract int Delay(MissionState state);

		public override void StartClock(MissionState state)
		{
			due = state.Now + Delay(state);
		}

		public override bool IsMet(MissionTrigger trigger, in MissionMoment moment)
		{
			return trigger.State.Now >= due;
		}
	}

	[Desc("So much time has gone by since the trigger was enabled, or since it last sprang.")]
	public sealed class TimeElapsedEvent : ClockEvent
	{
		[FieldLoader.Require]
		[Desc("How many seconds.")]
		public readonly int Seconds = 0;

		protected override int Delay(MissionState state)
		{
			return MissionTime.Ticks(Seconds);
		}
	}

	[Desc("A time has gone by since the trigger was enabled, or since it last sprang, that is drawn anew for each: from half",
		"of the ticks given to one and a half times as many.")]
	public sealed class RandomDelayEvent : ClockEvent
	{
		[FieldLoader.Require]
		[Desc("How many ticks.")]
		public readonly int Ticks = 0;

		protected override int Delay(MissionState state)
		{
			return state.Random.Next(Ticks / 2, Ticks + Ticks / 2 + 1);
		}
	}

	[Desc("It never is: such a trigger is there to be forced.")]
	public sealed class NeverEvent : MissionEvent
	{
		public override bool IsMet(MissionTrigger trigger, in MissionMoment moment)
		{
			return false;
		}
	}

	[Desc("It is always met.")]
	public sealed class AtOnceEvent : MissionEvent
	{
		public override bool IsMet(MissionTrigger trigger, in MissionMoment moment)
		{
			return true;
		}
	}

	[Desc("The mission has lasted so long.")]
	public sealed class MissionTimeElapsedEvent : MissionEvent
	{
		[FieldLoader.Require]
		[Desc("How many seconds.")]
		public readonly int Seconds = 0;

		public override bool IsMet(MissionTrigger trigger, in MissionMoment moment)
		{
			return trigger.State.Now >= MissionTime.Ticks(Seconds);
		}
	}

	[Desc("The countdown ran out.")]
	public sealed class MissionTimerExpiredEvent : MissionEvent
	{
		public override Occurrence ListensTo => Occurrence.CountdownOver;

		public override bool IsMet(MissionTrigger trigger, in MissionMoment moment)
		{
			return true;
		}
	}
}
