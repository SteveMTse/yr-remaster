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
	/// <summary>
	/// One of the things that a trigger waits for. Its fields are loaded from the mission's rules, and each game gives each
	/// trigger copies of its own, which may keep what they like.
	/// </summary>
	public abstract class MissionEvent
	{
		/// <summary>
		/// What has to happen for this to be met, after which the trigger remembers that it was; None for an event that can
		/// be looked at any time, and is met while it holds.
		/// </summary>
		public virtual Occurrence ListensTo => Occurrence.None;

		/// <summary>Whether this asks for a variable: while one such isn't met, none of the trigger's others count.</summary>
		public virtual bool IsCondition => false;

		/// <summary>Called as the trigger's clock starts: when it is enabled, and each time it starts over.</summary>
		public virtual void StartClock(MissionState state) { }

		/// <summary>
		/// Called once for each trigger of the map as the game begins, whether or not it is enabled then: an event that may be
		/// asked about what happened before its trigger was enabled has the world look out for that from the start. A trigger
		/// that its tag makes anew later doesn't call it again, so an event keeps nothing of its own here.
		/// </summary>
		public virtual void WatchFromStart(MissionTrigger trigger) { }

		/// <summary>
		/// Whether the event is met. One that listens is asked only about a <paramref name="moment"/> with something it
		/// listens for.
		/// </summary>
		public abstract bool IsMet(MissionTrigger trigger, in MissionMoment moment);

		/// <summary>A copy for one game, as what the rules hold outlives it.</summary>
		public MissionEvent Copy()
		{
			return (MissionEvent)MemberwiseClone();
		}
	}
}
