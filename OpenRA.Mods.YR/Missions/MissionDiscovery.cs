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
using OpenRA.Mods.YR.Traits;

namespace OpenRA.Mods.YR.Missions
{
	/// <summary>
	/// What the player discovers: what stands where they have explored the map by their own means. Those are what reveals
	/// the map to them of what they command, now or since the place last went dark, and what the mission shows them. What
	/// the engine shows them of another house's doesn't count, as an ally's sight, a superweapon's that everybody sees,
	/// or a thing of an ally's wherever it is (docs/design/mission-player.md, "What the player discovers").
	/// </summary>
	public sealed class MissionDiscovery
	{
		readonly MissionTriggers mission;

		// The eyes of what the player commands on the map, in the order in which it came there. An actor changes hands only
		// by leaving the world and coming back, so whose it was as it came is whose it is.
		readonly List<ActorEyes> eyes = new();

		// What of the mission's counts for its house and is on the map, in the order in which it came there, while a
		// trigger may ask about a house. Whoever is aboard something is not on the map.
		readonly List<MissionActor> present = new();

		// What carries a tag with a trigger that waits for its discovery, until the player has discovered it.
		readonly List<MissionActor> awaited = new();

		// The houses that a trigger may ask about, of which the player has discovered nothing yet.
		readonly List<MissionHouse> unseen = new();

		// Where the player has explored the map by their own means, while a trigger may ask what they have discovered.
		ExplorationRecord record;

		// Whether a trigger waits for the discovery of whatever carries its tag. A tag may come to a new carrier at any time,
		// a team's or a reinforcement's, and what the player explored before counts, so the record is then kept to the end.
		bool awaitsCarriers;

		// Whether what comes onto the map and leaves it is followed. That begins with the first tick, once every trigger
		// that may ask has said what about.
		bool isFollowing;

		public MissionDiscovery(MissionTriggers mission)
		{
			this.mission = mission;
		}

		/// <summary>
		/// Keeps track from now on, to the end of the mission, of where the player explores the map by their own means, for
		/// a trigger that waits for the discovery of whatever carries its tag. Each has this done as the game begins, as what
		/// the player explores before it is enabled counts as well.
		/// </summary>
		public void AwaitCarriers()
		{
			awaitsCarriers = true;
			Begin();
		}

		/// <summary>Tells the triggers of what carries a tag once the player has discovered it.</summary>
		public void Await(MissionActor carrier)
		{
			AwaitCarriers();
			if (!awaited.Contains(carrier))
				awaited.Add(carrier);
		}

		/// <summary>Notes once the player has discovered something of a house's.</summary>
		public void Watch(MissionHouse house)
		{
			Begin();
			if (!house.IsDiscovered && !unseen.Contains(house))
				unseen.Add(house);
		}

		/// <summary>Marks cells that the mission shows the player as explored by them.</summary>
		public void Show(PPos[] cells)
		{
			record?.Explore(cells);
		}

		/// <summary>
		/// Marks cells that go dark for the player as unexplored by them, but for what their things revealed at their last
		/// looks, which the engine leaves explored.
		/// </summary>
		public void Darken(PPos[] cells)
		{
			if (record == null)
				return;

			// The engine leaves explored what each sight covers as the map goes dark: since the mission's tick looked, a
			// teleport may have moved a thing, and where the map goes dark at the end of a tick, the things' own ticks may
			// have stopped one or changed a sight.
			LookNow();
			record.Forget(cells);
			foreach (var e in eyes)
				e.LookAgain(record);
		}

		/// <summary>Marks what the player's things reveal now, and raises what they have discovered.</summary>
		public void Tick()
		{
			if (record == null)
				return;

			if (!awaitsCarriers && unseen.Count == 0)
			{
				Stop();
				return;
			}

			if (!isFollowing)
				Follow();

			LookNow();

			// What was awaited first is raised first.
			var player = mission.Human;
			var kept = 0;
			for (var i = 0; i < awaited.Count; i++)
			{
				var carrier = awaited[i];
				if (!carrier.TryDiscover(player, record))
					awaited[kept++] = carrier;
			}

			awaited.RemoveRange(kept, awaited.Count - kept);
			if (unseen.Count > 0)
				LookForHouses(player);
		}

		/// <summary>
		/// Marks what the player's things have revealed since the record last looked, where the engine's sights revealed it:
		/// at once where a thing moved, as by a teleport, and in its own tick where it stopped or a sight of it changed.
		/// </summary>
		public void LookNow()
		{
			if (record == null)
				return;

			foreach (var e in eyes)
				e.LookAround(record);
		}

		void Begin()
		{
			record ??= new ExplorationRecord(mission.World.Map);
		}

		void Follow()
		{
			isFollowing = true;
			var world = mission.World;
			world.ActorAdded += Arrive;
			world.ActorRemoved += Leave;

			// The world gives its actors in the order of their IDs, which is the same in every game.
			foreach (var actor in world.Actors)
				Arrive(actor);
		}

		// Once no trigger may ask any more, nothing need be measured.
		void Stop()
		{
			if (isFollowing)
			{
				mission.World.ActorAdded -= Arrive;
				mission.World.ActorRemoved -= Leave;
				isFollowing = false;
			}

			eyes.Clear();
			present.Clear();
			record = null;
		}

		void Arrive(Actor actor)
		{
			var player = mission.Human;
			if (actor.Owner.IsCommandedBy(player))
			{
				var own = ActorEyes.Of(actor, player);
				if (own != null)
				{
					own.LookOnArrival(record);
					eyes.Add(own);
				}
			}

			if (unseen.Count == 0)
				return;

			// What counts for nothing, such as a lamp, only carries tags: a map gives it to any house, and everyone sees it
			// from the start.
			var thing = actor.TraitOrDefault<MissionActor>();
			if (thing != null && thing.Forces != MissionForces.None)
				present.Add(thing);
		}

		void Leave(Actor actor)
		{
			for (var i = 0; i < eyes.Count; i++)
			{
				if (eyes[i].Actor == actor)
				{
					eyes.RemoveAt(i);
					break;
				}
			}

			if (present.Count > 0)
			{
				var thing = actor.TraitOrDefault<MissionActor>();
				if (thing != null)
					present.Remove(thing);
			}
		}

		void LookForHouses(Player player)
		{
			// A thing counts for the house that owns it now, however it came to be the house's, and whatever it looks like.
			foreach (var thing in present)
			{
				var house = UnseenHouse(thing.Owner);
				if (house == null || !thing.Place.IsSeenBy(player, record))
					continue;

				house.IsDiscovered = true;
				unseen.Remove(house);
				if (unseen.Count == 0)
					break;
			}

			if (unseen.Count == 0)
				present.Clear();
		}

		MissionHouse UnseenHouse(Player owner)
		{
			foreach (var house in unseen)
				if (house.Player == owner)
					return house;

			return null;
		}
	}
}
