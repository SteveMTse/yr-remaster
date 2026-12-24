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

using System;
using System.Collections.Generic;
using System.Linq;
using OpenRA.Mods.Common.Activities;
using OpenRA.Mods.Common.Traits;
using OpenRA.Mods.YR.Traits;

namespace OpenRA.Mods.YR.Missions
{
	/// <summary>
	/// Has units vanish where they are and stand elsewhere at once. What a unit can't break off, such as a step to the next
	/// cell or the way out of a transport, would put it back where it was, so it jumps only once that is over.
	/// </summary>
	public sealed class MissionTeleports
	{
		sealed class Jumper
		{
			public readonly Actor Unit;
			public readonly CPos Cell;

			/// <summary>Whether it is a miner at work, which nothing else would send out again.</summary>
			public readonly bool IsMining;

			// Whether the player has seen by it, where it was, since it was sent.
			bool hasLit;

			int ticksWaited;
			int ticksAway;

			/// <summary>
			/// Sends a unit near a cell. If it was sent elsewhere and has yet to jump, <paramref name="earlier"/> knows what it
			/// did and whom it served as that happened: it has dropped its work since, and may have changed hands.
			/// </summary>
			public Jumper(Actor unit, CPos cell, Jumper earlier)
			{
				Unit = unit;
				Cell = cell;
				IsMining = earlier?.IsMining == true || (unit.Info.HasTraitInfo<HarvesterInfo>()
					&& (unit.IsBusyWith<FindAndDeliverResources>() || unit.IsBusyWith<MoveToDock>()));
				hasLit = earlier?.hasLit == true;
			}

			public bool HasJumped { get; set; }

			public MissionTeam Team => Unit.Trait<MissionActor>().Team;

			/// <summary>Lets a tick go by.</summary>
			public void Wait(Player human)
			{
				ticksAway = Unit.IsInWorld ? 0 : ticksAway + 1;
				if (HasJumped)
					return;

				ticksWaited++;
				hasLit |= IsLightFor(human);
			}

			/// <summary>Whether the player has seen by it, where it was, and doesn't any more.</summary>
			public bool HasLeftLight(Player human)
			{
				return hasLit && (HasJumped || !IsLightFor(human));
			}

			bool IsLightFor(Player human)
			{
				return Unit.IsInWorld && Unit.Owner.IsAlliedWith(human);
			}

			/// <summary>
			/// Whether the unit is still one of those that jump. Whoever is aboard something goes where that goes.
			/// </summary>
			public bool StillComes(int patience)
			{
				// Who has just climbed out of a transport is in the world only by the next tick, and who has just died lights up
				// its place until then.
				return !Unit.Disposed && ticksAway < 2 && ticksWaited <= patience;
			}
		}

		readonly MissionTeams teams;

		// Who has yet to jump, and who has and waits for the others of its team.
		readonly List<Jumper> jumpers = new();

		// What has shown the player some of the map or darkened it since the first of them was sent.
		readonly List<Action> explorations = new();

		public MissionTeleports(MissionTeams teams)
		{
			this.teams = teams;
		}

		/// <summary>Has a unit that goes by ground or water drop what it does, and stand near a cell if there is room.</summary>
		public void Send(Actor unit, CPos cell)
		{
			// One that has yet to jump elsewhere goes here instead.
			var earlier = jumpers.Find(j => j.Unit == unit);
			jumpers.Remove(earlier);
			jumpers.Add(new Jumper(unit, cell, earlier));
		}

		/// <summary>
		/// Shows the player some of the map or darkens it, and does so again whenever a unit that the player sees by and that has
		/// yet to jump is gone from its old place: until then it lights up what is around that.
		/// </summary>
		public void ChangeExplored(Action change)
		{
			change();
			if (jumpers.Count > 0)
				explorations.Add(change);
		}

		/// <summary>
		/// Whether a team has to wait for a member that is yet to jump. Its script would take the one who dropped its part for
		/// one who did it.
		/// </summary>
		public bool HoldsUp(MissionTeam team)
		{
			foreach (var jumper in jumpers)
				if (!jumper.HasJumped && jumper.Team == team)
					return true;

			return false;
		}

		/// <summary>Has those jump who can by now, and go on from there.</summary>
		public void Tick()
		{
			if (jumpers.Count == 0)
				return;

			// Whoever lands may crush somebody, and a script that is told so may send others at once.
			var hasJumped = false;
			var hasLeftLight = false;
			foreach (var jumper in jumpers.ToArray())
			{
				jumper.Wait(teams.Mission.Human);
				var isLost = !jumper.StillComes(teams.Info.TeleportPatience);
				if (isLost)
					jumpers.Remove(jumper);

				if (jumper.HasJumped || (!isLost && !TryJump(jumper)))
					continue;

				SendOut(jumper);
				hasJumped |= jumper.HasJumped;
				hasLeftLight |= jumper.HasLeftLight(teams.Mission.Human);
			}

			// The engine's sights look anew as soon as their units have jumped, and so does the record of what the player
			// explores, so that what the units' own ticks change after this counts from where they landed.
			if (hasJumped)
				teams.Mission.Discovery.LookNow();

			if (hasLeftLight)
				foreach (var change in explorations)
					change();

			// What a member is to do may hang on where the others of its team are.
			var through = jumpers.Where(j => j.HasJumped && j.Unit.IsInWorld && (j.Team == null || !HoldsUp(j.Team))).ToArray();
			foreach (var jumper in through)
			{
				jumpers.Remove(jumper);
				jumper.Team?.SetToWork(jumper.Unit);
			}

			if (jumpers.Count == 0)
				explorations.Clear();
		}

		bool TryJump(Jumper jumper)
		{
			var unit = jumper.Unit;
			if (!unit.IsInWorld || unit.IsDead)
				return false;

			// What anybody has told it to do meanwhile goes too, before it begins.
			unit.StopActing();
			if (!unit.IsIdle)
				return false;

			Jump(unit, jumper.Cell);
			jumper.HasJumped = true;
			return true;
		}

		void Jump(Actor unit, CPos cell)
		{
			var start = unit.CenterPosition;
			if (!teams.SetDown(unit, cell))
				return;

			teams.ShowChronosphere(start);
			teams.ShowChronosphere(unit.CenterPosition);

			// Whoever was after the unit has lost it, as with every teleport of the engine's.
			unit.Generation++;

			// What it guards from now on is the place where it stands.
			var posture = unit.TraitOrDefault<MissionPosture>();
			posture?.Take(posture.Posture);
		}

		/// <summary>Has a miner that was at work look for ore around where it is now.</summary>
		static void SendOut(Jumper jumper)
		{
			// Told no cell, it would look around the refinery that it was last at.
			var unit = jumper.Unit;
			if (jumper.IsMining && !unit.IsDead)
				unit.QueueActivity(new FindAndDeliverResources(unit, unit.Location));
		}
	}
}
