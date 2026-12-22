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

using System.Linq;
using OpenRA.Mods.Common.Traits;
using OpenRA.Traits;

namespace OpenRA.Mods.YR.Missions
{
	/// <summary>
	/// What of an actor's reveals the map to its owner: its sights, as the engine's shroud measures them, and a reveal of
	/// the whole map, as a spy satellite's. The engine keeps the cells that each sight reveals to itself, so this measures
	/// them again in the same way, from the same places, at the moments that the engine does as near as the mission's
	/// tick can tell them.
	/// </summary>
	public sealed class ActorEyes
	{
		/// <summary>How a sight looks anew in its actor's own tick, as the engine's does.</summary>
		public enum OwnLook
		{
			/// <summary>It doesn't.</summary>
			None,

			/// <summary>
			/// Its range has changed: it reveals that far from where the actor stands, but still measures how far the actor
			/// has moved from where it last looked.
			/// </summary>
			NewRange,

			/// <summary>A move has ended: it looks from where the actor stopped.</summary>
			Stop
		}

		// Where the actor stood, as the engine's sights measure from: its centre, and for a unit on the ground the cells
		// that it came from and goes to. Anything else takes up the same cells as long as it is on the map.
		readonly struct Stand
		{
			public readonly WPos Position;
			public readonly CPos From;
			public readonly CPos To;

			public Stand(WPos position, CPos from, CPos to)
			{
				Position = position;
				From = from;
				To = to;
			}
		}

		// What the engine keeps of a sight: where it last looked from, by which it looks anew as the actor moves, and its
		// range as of the actor's last tick; and where and how far it last revealed, which the engine leaves explored
		// where the map goes dark.
		struct Look
		{
			public CPos Location;
			public WPos Position;
			public WDist Range;
			public Stand RevealedFrom;
			public WDist RevealedRange;
		}

		readonly Map map;
		readonly IMove move;
		readonly Mobile mobile;
		readonly bool sharesCell;
		readonly RevealsShroud[] sights;
		readonly RevealsMap[] mapReveals;
		readonly Look[] looks;

		// Where the actor stood at the last look-around, and whether it was moving then, as its own tick last had it.
		Stand lastStand;
		bool wasMoving;

		ActorEyes(Actor self, RevealsShroud[] sights, RevealsMap[] mapReveals)
		{
			Actor = self;
			this.sights = sights;
			this.mapReveals = mapReveals;
			map = self.World.Map;
			move = self.TraitOrDefault<IMove>();
			mobile = self.TraitOrDefault<Mobile>();
			sharesCell = mobile != null && mobile.Info.LocomotorInfo.SharesCell;
			looks = new Look[sights.Length];
		}

		/// <summary>
		/// The eyes of an actor for <paramref name="player"/>, who commands it, or null if nothing of it reveals the map to
		/// them.
		/// </summary>
		public static ActorEyes Of(Actor actor, Player player)
		{
			if (!actor.Info.HasTraitInfo<RevealsShroudInfo>() && !actor.Info.HasTraitInfo<RevealsMapInfo>())
				return null;

			// As the engine, by how its owner stands to the player. A sight or reveal that only others see by, as a
			// superweapon's that everybody sees, is none of the owner's.
			var relationship = actor.Owner.RelationshipWith(player);
			var sights = actor.TraitsImplementing<RevealsShroud>()
				.Where(s => ((RevealsShroudInfo)s.Info).ValidRelationships.HasRelationship(relationship))
				.ToArray();
			var mapReveals = actor.TraitsImplementing<RevealsMap>()
				.Where(r => r.Info.ValidRelationships.HasRelationship(relationship))
				.ToArray();
			return sights.Length > 0 || mapReveals.Length > 0 ? new ActorEyes(actor, sights, mapReveals) : null;
		}

		/// <summary>
		/// Whether a sight that last looked from <paramref name="lastPosition"/>, in <paramref name="lastLocation"/>, looks
		/// anew from <paramref name="position"/>, in <paramref name="location"/>, as the engine's has it: once the actor has
		/// come into another cell of the shroud, or moved farther than <paramref name="threshold"/> within one, where that
		/// is above zero.
		/// </summary>
		public static bool LooksAgain(CPos lastLocation, WPos lastPosition, CPos location, WPos position, WDist threshold)
		{
			return location != lastLocation
				|| (threshold.Length > 0 && (position - lastPosition).LengthSquared > threshold.LengthSquared);
		}

		/// <summary>
		/// How a sight looked anew in its actor's own tick, as the engine's: from where the actor stands once a move of it
		/// has ended, and otherwise where its range has changed from <paramref name="lastRange"/>.
		/// </summary>
		public static OwnLook LooksInOwnTick(bool wasMoving, bool isMoving, WDist range, WDist lastRange)
		{
			if (wasMoving && !isMoving)
				return OwnLook.Stop;

			return range != lastRange ? OwnLook.NewRange : OwnLook.None;
		}

		/// <summary>The actor whose eyes these are.</summary>
		public Actor Actor { get; }

		/// <summary>
		/// Marks on <paramref name="record"/> what the actor reveals as it comes onto the map, which is when the engine
		/// first measures it.
		/// </summary>
		public void LookOnArrival(ExplorationRecord record)
		{
			RevealMap(record);
			if (sights.Length == 0)
				return;

			wasMoving = IsMoving();
			lastStand = StandNow();
			var location = LocationOf(lastStand.Position);
			for (var i = 0; i < sights.Length; i++)
			{
				ref var look = ref looks[i];
				look.Location = location;
				look.Position = lastStand.Position;

				// The engine has a sight take its state only as it adds the actor to the map, which is after this.
				var sight = sights[i];
				Reveal(i, lastStand, sight.IsTraitDisabled ? WDist.Zero : sight.Range, record);
			}
		}

		/// <summary>
		/// Marks on <paramref name="record"/> what the actor has revealed since it last looked around, where the engine
		/// revealed it anew. Each look takes in only what has happened since the one before, so it may come at any moment
		/// of a tick. The whole map counts as revealed as long as a reveal of it stands, as the engine has it.
		/// </summary>
		public void LookAround(ExplorationRecord record)
		{
			RevealMap(record);
			if (sights.Length == 0)
				return;

			// Only the actor's own tick stops it and changes how far its sights reach, but for a range multiplier, which the
			// engine reads at once and no rule has; and they looked then from where it stood at the last look-around, as the
			// mission's tick comes before the actor's, and what moves it between the two, a jump, looks around at once. One
			// that has just come onto the map takes its range here; the engine's does so in the actor's first tick if it is
			// new, from where it stands by then, which differs only for one that sets out at once, and only until it looks
			// anew.
			var isMoving = IsMoving();
			for (var i = 0; i < sights.Length; i++)
			{
				ref var look = ref looks[i];
				var range = sights[i].Range;
				var ownLook = LooksInOwnTick(wasMoving, isMoving, range, look.Range);
				if (ownLook == OwnLook.None)
					continue;

				if (ownLook == OwnLook.Stop)
				{
					look.Location = LocationOf(lastStand.Position);
					look.Position = lastStand.Position;
				}

				look.Range = range;
				Reveal(i, lastStand, range, record);
			}

			wasMoving = isMoving;
			LookWhereMoved(record);
		}

		/// <summary>
		/// Marks on <paramref name="record"/> again what the actor revealed at the last look of each sight, which the
		/// engine leaves explored where the map goes dark.
		/// </summary>
		public void LookAgain(ExplorationRecord record)
		{
			RevealMap(record);
			for (var i = 0; i < sights.Length; i++)
				Explore(sights[i].Info, looks[i].RevealedFrom, looks[i].RevealedRange, record);
		}

		// What the actor has revealed as it moved since its sights last looked: the engine's look anew as soon as it has
		// gone far enough, by a step or by a jump.
		void LookWhereMoved(ExplorationRecord record)
		{
			var stand = StandNow();
			var location = LocationOf(stand.Position);
			for (var i = 0; i < sights.Length; i++)
			{
				ref var look = ref looks[i];
				var sight = sights[i];
				if (!LooksAgain(look.Location, look.Position, location, stand.Position, sight.Info.MoveRecalculationThreshold))
					continue;

				look.Location = location;
				look.Position = stand.Position;
				Reveal(i, stand, sight.Range, record);
			}

			lastStand = stand;
		}

		bool IsMoving()
		{
			return move != null && move.CurrentMovementTypes != MovementType.None;
		}

		Stand StandNow()
		{
			return mobile != null
				? new Stand(Actor.CenterPosition, mobile.FromCell, mobile.ToCell)
				: new Stand(Actor.CenterPosition, Actor.Location, Actor.Location);
		}

		// The cell of the shroud above which the actor is, as the engine's sight finds it.
		CPos LocationOf(WPos position)
		{
			return map.CellContaining(position - new WVec(0, position.Z, position.Z));
		}

		void RevealMap(ExplorationRecord record)
		{
			foreach (var reveal in mapReveals)
			{
				if (!reveal.IsTraitDisabled)
				{
					record.ExploreAll();
					return;
				}
			}
		}

		void Reveal(int index, in Stand stand, WDist range, ExplorationRecord record)
		{
			ref var look = ref looks[index];
			look.RevealedFrom = stand;
			look.RevealedRange = range;
			Explore(sights[index].Info, stand, range, record);
		}

		void Explore(AffectsShroudInfo sight, in Stand stand, WDist range, ExplorationRecord record)
		{
			if (range <= sight.MinRange)
				return;

			if (sight.Type != VisibilityType.Footprint)
			{
				var from = ActorPlace.MeasuredAt(map, stand.Position, sight.Type);
				record.Explore(Shroud.ProjectedCellsInRange(map, from, sight.MinRange, range, sight.MaxHeightDelta));
				return;
			}

			// A building doesn't move, and an aircraft's sights measure from its centre, so anything else that measures from
			// its cells still takes up those that it last looked from.
			if (mobile == null)
			{
				foreach (var (cell, _) in Actor.OccupiesSpace.OccupiedCells())
					ExploreAround(sight, cell, range, record);

				return;
			}

			ExploreAround(sight, stand.To, range, record);
			if (ActorPlace.TakesUpCellBehind(stand.From, stand.To, sharesCell))
				ExploreAround(sight, stand.From, range, record);
		}

		void ExploreAround(AffectsShroudInfo sight, CPos cell, WDist range, ExplorationRecord record)
		{
			record.Explore(Shroud.ProjectedCellsInRange(map, map.CenterOfCell(cell), sight.MinRange, range, sight.MaxHeightDelta));
		}
	}
}
