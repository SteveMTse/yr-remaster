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

using OpenRA.Mods.Common.Traits;
using OpenRA.Traits;

namespace OpenRA.Mods.YR.Traits
{
	[Desc("A building that one vehicle with the Bunkerable trait can drive into: the vehicle sits at the building's",
		"centre and fires from there with the bonuses its own rules give it while inside (docs/design/tank-bunker.md).",
		"The building lets the vehicle go when it is killed or disposed of, and sends it out when it is sold or disabled",
		"or the two are no longer allies. While paused it takes no vehicle in, and the one inside keeps its place. The",
		"building may be at most two cells across one way or the other.")]
	public class TankBunkerInfo : PausableConditionalTraitInfo, Requires<BuildingInfo>
	{
		// A vehicle inside stands on the cell under the building's centre and drives out onto a cell next to it, which
		// the building's own cells all are once it is wider than this both ways.
		const int MaxCellsAcross = 2;

		[Desc("The way the body of a vehicle inside faces.")]
		public readonly WAngle Facing = new(512);

		[GrantedConditionReference]
		[Desc("The condition to grant while a vehicle is inside.")]
		public readonly string OccupiedCondition = null;

		public override void RulesetLoaded(Ruleset rules, ActorInfo ai)
		{
			base.RulesetLoaded(rules, ai);

			// A building that is missing is the lint's to report, as Requires asks for one.
			var building = ai.TraitInfoOrDefault<BuildingInfo>();
			if (building != null && building.Dimensions.X > MaxCellsAcross && building.Dimensions.Y > MaxCellsAcross)
				throw new YamlException($"Actor type `{ai.Name}`: the {nameof(TankBunker)} building is "
					+ $"{building.Dimensions.X} by {building.Dimensions.Y} cells, but may be at most {MaxCellsAcross} across "
					+ "one way or the other, or a vehicle inside can't drive out.");
		}

		public override object Create(ActorInitializer init) { return new TankBunker(this); }
	}

	public class TankBunker : PausableConditionalTrait<TankBunkerInfo>, INotifyKilled, INotifySold, INotifyOwnerChanged,
		INotifyActorDisposing
	{
		Actor reservedFor;
		bool selling;
		int occupiedToken = Actor.InvalidConditionToken;

		public TankBunker(TankBunkerInfo info)
			: base(info) { }

		/// <summary>The vehicle inside, or null.</summary>
		public Actor Occupant { get; private set; }

		/// <summary>
		/// Whether the vehicle may drive in now: the bunker is in the world, enabled, not paused and not being sold, no
		/// vehicle is inside or has yet to drive clear of it, none but this one has reserved it, and its owner is the
		/// vehicle's owner's ally.
		/// </summary>
		public bool CanTake(Actor self, Actor vehicle)
		{
			if (!self.IsInWorld || self.IsDead || IsTraitDisabled || IsTraitPaused || selling || Occupant != null)
				return false;

			// A vehicle that died on its way in frees the bunker again.
			if (reservedFor != null && reservedFor != vehicle && !reservedFor.IsDead)
				return false;

			return self.Owner.IsAlliedWith(vehicle.Owner) && !IsStillLeaving(self, vehicle);
		}

		// Whether another vehicle that has left still stands on the cell that one inside stands on.
		static bool IsStillLeaving(Actor self, Actor vehicle)
		{
			var world = self.World;
			foreach (var actor in world.ActorMap.GetActorsAt(world.Map.CellContaining(self.CenterPosition)))
				if (actor != self && actor != vehicle && actor.Info.HasTraitInfo<BunkerableInfo>())
					return true;

			return false;
		}

		/// <summary>Keeps the bunker for the vehicle on its way in; false, and nothing kept, when it can't take it.</summary>
		public bool Reserve(Actor self, Actor vehicle)
		{
			if (!CanTake(self, vehicle))
				return false;

			reservedFor = vehicle;
			return true;
		}

		/// <summary>Frees the bunker if this vehicle had reserved it.</summary>
		public void Unreserve(Actor vehicle)
		{
			if (reservedFor == vehicle)
				reservedFor = null;
		}

		/// <summary>Holds the vehicle, which has reached the bunker's centre; its Bunkerable calls this.</summary>
		public void TakeIn(Actor self, Actor vehicle)
		{
			Occupant = vehicle;
			reservedFor = null;

			if (Info.OccupiedCondition != null && occupiedToken == Actor.InvalidConditionToken)
				occupiedToken = self.GrantCondition(Info.OccupiedCondition);
		}

		/// <summary>Forgets the vehicle once it has left; its Bunkerable calls this.</summary>
		public void Release(Actor self, Actor vehicle)
		{
			if (Occupant != vehicle)
				return;

			Occupant = null;

			if (occupiedToken != Actor.InvalidConditionToken && !self.Disposed)
				occupiedToken = self.RevokeCondition(occupiedToken);
		}

		// LetGo calls back into Release, which clears the occupant, so the vehicle is read out first.
		void LetOccupantGo(Actor self, bool driveOff)
		{
			var vehicle = Occupant;
			if (vehicle == null)
				return;

			if (vehicle.IsDead)
				Release(self, vehicle);
			else
				vehicle.Trait<Bunkerable>().LetGo(vehicle, driveOff);
		}

		void INotifyKilled.Killed(Actor self, AttackInfo e)
		{
			// The building is gone at once, so the vehicle stays where it is.
			LetOccupantGo(self, false);
			reservedFor = null;
		}

		void INotifySold.Selling(Actor self)
		{
			selling = true;

			// The building stays a while, so the vehicle drives out.
			LetOccupantGo(self, true);
		}

		void INotifySold.Sold(Actor self) { }

		void INotifyOwnerChanged.OnOwnerChanged(Actor self, Player oldOwner, Player newOwner)
		{
			if (Occupant != null && !newOwner.IsAlliedWith(Occupant.Owner))
				LetOccupantGo(self, true);
		}

		void INotifyActorDisposing.Disposing(Actor self)
		{
			LetOccupantGo(self, false);
		}

		protected override void TraitDisabled(Actor self)
		{
			LetOccupantGo(self, true);
			reservedFor = null;
		}
	}
}
