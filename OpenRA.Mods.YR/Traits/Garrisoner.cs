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
using System.Linq;
using OpenRA.Mods.Common.Orders;
using OpenRA.Mods.Common.Traits;
using OpenRA.Mods.YR.Activities;
using OpenRA.Primitives;
using OpenRA.Traits;

namespace OpenRA.Mods.YR.Traits
{
	[Desc("Lets this soldier occupy buildings whose Garrisonable takes his cargo type, a neutral one included, which a",
		"passenger's own order doesn't reach (docs/design/civilian-garrisons.md).")]
	public class GarrisonerInfo : TraitInfo, Requires<PassengerInfo>, Requires<IMoveInfo>
	{
		[GrantedConditionReference]
		[Desc("The condition to grant while inside such a building.")]
		public readonly string Condition = null;

		[Desc("The armament he fires from inside, whose reach the building decides.")]
		public readonly string Armament = "garrison";

		[Desc("How far beyond the building's walls he reaches with it.")]
		public readonly WDist Reach = WDist.FromCells(5);

		[Desc("Image of the flash that shows on the building where he fires from it. None shows without one.")]
		public readonly string MuzzleImage = null;

		[SequenceReference(nameof(MuzzleImage), allowNullImage: true)]
		[Desc("Sequence of the flash.")]
		public readonly string MuzzleSequence = "idle";

		[VoiceReference]
		[Desc("Voice phrase when told to go into a building.")]
		public readonly string Voice = "Action";

		[Desc("Color to use for the target line.")]
		public readonly Color TargetLineColor = Color.Green;

		[CursorReference]
		[Desc("Cursor to display when able to go into the target building.")]
		public readonly string EnterCursor = "enter";

		[CursorReference]
		[Desc("Cursor to display when the target building is full or too damaged to go into.")]
		public readonly string EnterBlockedCursor = "enter-blocked";

		public override object Create(ActorInitializer init) { return new Garrisoner(init.Self, this); }
	}

	public class Garrisoner : IIssueOrder, IResolveOrder, IOrderVoice, IRangeModifier,
		INotifyCreated, INotifyEnteredCargo, INotifyExitedCargo, INotifyOwnerChanged
	{
		public const string GarrisonOrder = "Garrison";

		public readonly GarrisonerInfo Info;
		readonly string cargoType;
		int conditionToken = Actor.InvalidConditionToken;

		// The building he is in.
		Actor garrison;
		Armament[] garrisonArmaments;
		CVec dimensions;

		/// <summary>
		/// How far his port is from the building's centre, set while he fires from it. It adds to his reach, which is the
		/// building's.
		/// </summary>
		public WDist PortDistance { private get; set; }

		public Garrisoner(Actor self, GarrisonerInfo info)
		{
			Info = info;
			cargoType = self.Info.TraitInfo<PassengerInfo>().CargoType;
		}

		void INotifyCreated.Created(Actor self)
		{
			garrisonArmaments = self.TraitsImplementing<Armament>().Where(a => a.Info.Name == Info.Armament).ToArray();
		}

		IEnumerable<IOrderTargeter> IIssueOrder.Orders
		{
			get { yield return new GarrisonOrderTargeter(this); }
		}

		Order IIssueOrder.IssueOrder(Actor self, IOrderTargeter order, in Target target, bool queued)
		{
			return order.OrderID == GarrisonOrder ? new Order(order.OrderID, self, target, queued) : null;
		}

		void IResolveOrder.ResolveOrder(Actor self, Order order)
		{
			if (order.OrderString != GarrisonOrder || !CanGarrison(self, order.Target))
				return;

			self.QueueActivity(order.Queued, new EnterGarrison(self, order.Target, Info.TargetLineColor));
			self.ShowTargetLines();
		}

		string IOrderVoice.VoicePhraseForOrder(Actor self, Order order)
		{
			return order.OrderString == GarrisonOrder && CanGarrison(self, order.Target) && self.AcceptsOrder(GarrisonOrder)
				? Info.Voice : null;
		}

		void INotifyEnteredCargo.OnEnteredCargo(Actor self, Actor cargo)
		{
			if (garrison != null || !cargo.Info.HasTraitInfo<GarrisonableInfo>())
				return;

			garrison = cargo;
			conditionToken = self.GrantCondition(Info.Condition);
			dimensions = cargo.Info.TraitInfo<BuildingInfo>().Dimensions;
		}

		void INotifyExitedCargo.OnExitedCargo(Actor self, Actor cargo)
		{
			if (garrison == null)
				return;

			garrison = null;
			if (conditionToken != Actor.InvalidConditionToken)
				conditionToken = self.RevokeCondition(conditionToken);
		}

		int IRangeModifier.GetRangeModifier()
		{
			if (garrison == null)
				return 100;

			// Worked out each time, since a promotion inside gives him another weapon.
			foreach (var armament in garrisonArmaments)
				if (!armament.IsTraitDisabled)
					return GarrisonReach.PercentOf(armament.Weapon.Range, Info.Reach, dimensions)
						+ GarrisonReach.PercentToAdd(armament.Weapon.Range.Length, PortDistance);

			return 100;
		}

		void INotifyOwnerChanged.OnOwnerChanged(Actor self, Player oldOwner, Player newOwner)
		{
			if (garrison == null)
				return;

			// A soldier who was under control and is so no longer leaves his controller's building. One whose building
			// has changed hands goes with it.
			var building = garrison;
			self.World.AddFrameEndTask(_ =>
			{
				if (garrison == building && !self.IsDead && !building.IsDead && building.Owner != self.Owner)
					building.Trait<Garrisonable>().TurnOut(building, self, building);
			});
		}

		/// <summary>
		/// Whether the soldier can go into the target now, as far as his owner can tell: a building under the fog is as it
		/// was last seen.
		/// </summary>
		public bool CanGarrison(Actor self, in Target target)
		{
			switch (target.Type)
			{
				case TargetType.Actor:
					return Takes(target.Actor.Info) && target.Actor.Trait<Garrisonable>().CanTake(target.Actor, self);

				case TargetType.FrozenActor:
					var frozen = target.FrozenActor;
					return frozen.IsValid && Takes(frozen.Info) && Garrisonable.IsOpenTo(frozen.Owner, self.Owner)
						&& frozen.DamageState < frozen.Info.TraitInfo<GarrisonableInfo>().ClosesAt;

				default:
					return false;
			}
		}

		bool Takes(ActorInfo building)
		{
			return building.TraitInfoOrDefault<GarrisonableInfo>()?.Types.Contains(cargoType) == true;
		}

		sealed class GarrisonOrderTargeter : UnitOrderTargeter
		{
			readonly Garrisoner garrisoner;

			public GarrisonOrderTargeter(Garrisoner garrisoner)
				: base(GarrisonOrder, 5, garrisoner.Info.EnterCursor, true, true)
			{
				this.garrisoner = garrisoner;
				ForceAttack = false;
			}

			public override bool CanTargetActor(Actor self, Actor target, TargetModifiers modifiers, ref string cursor)
			{
				return CanTarget(self, Target.FromActor(target), target.Info, target.Owner, modifiers, ref cursor);
			}

			public override bool CanTargetFrozenActor(Actor self, FrozenActor target, TargetModifiers modifiers, ref string cursor)
			{
				return CanTarget(self, Target.FromFrozenActor(target), target.Info, target.Owner, modifiers, ref cursor);
			}

			bool CanTarget(Actor self, in Target target, ActorInfo building, Player owner, TargetModifiers modifiers,
				ref string cursor)
			{
				if (modifiers.HasModifier(TargetModifiers.ForceMove) || !garrisoner.Takes(building)
					|| !Garrisonable.IsOpenTo(owner, self.Owner))
					return false;

				if (!garrisoner.CanGarrison(self, target))
					cursor = garrisoner.Info.EnterBlockedCursor;

				// The world turns the order away from one who rejects it, as a deployed GI does, so the cursor mustn't offer
				// it. Asked last, since the engine's check allocates.
				return self.AcceptsOrder(GarrisonOrder);
			}
		}
	}
}
