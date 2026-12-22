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

using System.Collections.Generic;
using OpenRA.Mods.Common.Traits;

namespace OpenRA.Mods.YR.Missions
{
	/// <summary>
	/// A step that sends members aboard something, no more of them than it has room for. The engine counts a passenger only
	/// once it stands before the door, so the step counts those who are on their way.
	/// </summary>
	public abstract class BoardingStep : MemberStep
	{
		// By member, what it was sent to.
		Dictionary<Actor, Actor> sent = new();

		public override void Begin(MissionTeam team)
		{
			sent = new Dictionary<Actor, Actor>();
			base.Begin(team);
		}

		/// <summary>Counts a member among those on their way to a place.</summary>
		protected void Expect(Actor member, Actor place)
		{
			sent[member] = place;
		}

		/// <summary>
		/// The weight of those on their way to a place whom the engine doesn't count yet. Who died on the way, gave up or is
		/// inside is on it no longer.
		/// </summary>
		protected int WeightOnTheWayTo(Actor place)
		{
			var weight = 0;
			foreach (var (member, destination) in sent)
				if (destination == place && member.IsInWorld && IsAtWork(member)
					&& member.TraitOrDefault<Passenger>()?.ReservedCargo == null)
					weight += WeightOf(member);

			return weight;
		}

		/// <summary>What a member counts as, which is one if it never rides in anything.</summary>
		protected static int WeightOf(Actor member)
		{
			return member.Info.TraitInfoOrDefault<PassengerInfo>()?.Weight ?? 1;
		}
	}
}
