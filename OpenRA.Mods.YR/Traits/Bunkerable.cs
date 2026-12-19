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
using OpenRA.Activities;
using OpenRA.Mods.Common.Orders;
using OpenRA.Mods.Common.Traits;
using OpenRA.Mods.YR.Activities;
using OpenRA.Primitives;
using OpenRA.Traits;

namespace OpenRA.Mods.YR.Traits
{
	[Desc("Lets this vehicle drive into a building with the TankBunker trait and fire from it, granting Condition while",
		"inside, which the vehicle's bonuses ask for (docs/design/tank-bunker.md). Inside, the vehicle stays put: a move",
		"is dropped, with what it was for, such as an attack on a target out of reach, unless an order of LeaveOrders",
		"came after the vehicle's latest order of StayOrders or into a bunker, or a script's LeaveBunker lets it leave;",
		"it then drives from the bunker's centre to its own cell's and moves on. It leaves the bunker when it dies or is",
		"moved off the bunker's centre by anything that bypasses the wrapper, such as a script's Move or a chronoshift,",
		"and drives out once the two are no longer allies. Must be the actor's only trait that wraps its moves.")]
	public class BunkerableInfo : ConditionalTraitInfo, Requires<MobileInfo>
	{
		[FieldLoader.Require]
		[GrantedConditionReference]
		[Desc("The condition to grant while inside a bunker.")]
		public readonly string Condition = null;

		[Desc("The orders that let the vehicle's moves take it out of its bunker.")]
		public readonly HashSet<string> LeaveOrders = new()
		{
			"Move", "AttackMove", "AssaultMove", "Scatter", "Guard", "EnterTransport", "Repair", "RepairNear", "Grind"
		};

		[Desc("The orders after which the vehicle stays in its bunker, as it does after an order into one. Orders in",
			"neither list, such as a change of stance, leave things as they are.")]
		public readonly HashSet<string> StayOrders = new() { "Attack", "ForceAttack", "Stop" };

		[VoiceReference]
		public readonly string Voice = "Action";

		[Desc("Color to use for the target line.")]
		public readonly Color TargetLineColor = Color.Green;

		[CursorReference]
		[Desc("Cursor to display when able to enter target actor.")]
		public readonly string EnterCursor = "enter";

		[CursorReference]
		[Desc("Cursor to display when unable to enter target actor.")]
		public readonly string EnterBlockedCursor = "enter-blocked";

		public override void RulesetLoaded(Ruleset rules, ActorInfo ai)
		{
			base.RulesetLoaded(rules, ai);

			// Mobile lets only its first enabled wrapper wrap a move, so one of the two would lose its moves unseen.
			if (ai.HasTraitInfo<GrantConditionOnDeployInfo>())
				throw new YamlException(
					$"{ai.Name} can't have both Bunkerable and GrantConditionOnDeploy, which both wrap its moves.");
		}

		public override object Create(ActorInitializer init) { return new Bunkerable(init.Self, this); }
	}

	public class Bunkerable : ConditionalTrait<BunkerableInfo>, IIssueOrder, IResolveOrder, IOrderVoice, IWrapMove,
		ISync, INotifyCenterPositionChanged, INotifyKilled, INotifyActorDisposing, INotifyOwnerChanged, IPreventsLift
	{
		public const string EnterBunkerOrder = "EnterBunker";

		readonly Actor self;
		Mobile mobile;
		TankBunker bunkerTrait;
		int conditionToken = Actor.InvalidConditionToken;

		public Bunkerable(Actor self, BunkerableInfo info)
			: base(info)
		{
			this.self = self;
		}

		protected override void Created(Actor self)
		{
			mobile = self.Trait<Mobile>();
			base.Created(self);
		}

		/// <summary>The bunker the vehicle is in, or null.</summary>
		[Sync]
		public Actor Bunker { get; private set; }

		/// <summary>
		/// Whether a move may take the vehicle out of its bunker: an order of LeaveOrders came after its latest order of
		/// StayOrders or into a bunker.
		/// </summary>
		[Sync]
		public bool LeaveRequested { get; private set; }

		/// <summary>Whether this vehicle can drive into the bunker now.</summary>
		public bool CanEnter(Actor bunker)
		{
			if (IsTraitDisabled || bunker == Bunker)
				return false;

			var tankBunker = bunker.TraitOrDefault<TankBunker>();
			return tankBunker != null && tankBunker.CanTake(bunker, self);
		}

		IEnumerable<IOrderTargeter> IIssueOrder.Orders
		{
			get
			{
				if (IsTraitDisabled)
					yield break;

				yield return new EnterAlliedActorTargeter<TankBunkerInfo>(EnterBunkerOrder, 5, Info.EnterCursor,
					Info.EnterBlockedCursor, (_, modifiers) => !modifiers.HasModifier(TargetModifiers.ForceMove), CanEnter);
			}
		}

		Order IIssueOrder.IssueOrder(Actor self, IOrderTargeter order, in Target target, bool queued)
		{
			return order.OrderID == EnterBunkerOrder ? new Order(order.OrderID, self, target, queued) : null;
		}

		void IResolveOrder.ResolveOrder(Actor self, Order order)
		{
			// An order in neither list, such as a change of stance, is no order to go or to stay.
			if (Info.LeaveOrders.Contains(order.OrderString))
				LeaveRequested = true;
			else if (Info.StayOrders.Contains(order.OrderString))
				LeaveRequested = false;

			// A refused order into a bunker, such as a click on a full one, changes nothing.
			if (order.OrderString != EnterBunkerOrder || order.Target.Type != TargetType.Actor
				|| !CanEnter(order.Target.Actor))
				return;

			LeaveRequested = false;
			self.QueueActivity(order.Queued, new EnterBunker(self, order.Target.Actor, Info.TargetLineColor));
			self.ShowTargetLines();
		}

		string IOrderVoice.VoicePhraseForOrder(Actor self, Order order)
		{
			var enters = order.OrderString == EnterBunkerOrder && order.Target.Type == TargetType.Actor
				&& CanEnter(order.Target.Actor);
			return enters ? Info.Voice : null;
		}

		// The original's tractor beam has no effect on a vehicle inside a bunker (D-107).
		bool IPreventsLift.PreventsLift(Actor self) => Bunker != null;

		Activity IWrapMove.WrapMove(Activity moveInner)
		{
			// A move made outside a bunker may still start inside one, if it was queued, so every move is wrapped.
			var leave = new LeaveBunker(self, this, false);
			leave.Queue(moveInner);
			return leave;
		}

		/// <summary>
		/// Puts the vehicle, which has reached the bunker's centre and turned, inside: on the cell under the centre, at
		/// the centre, with Condition granted. The EnterBunker activity calls this.
		/// </summary>
		public void TakeIn(Actor self, Actor bunker)
		{
			var centre = bunker.CenterPosition;

			// The vehicle stands on the cell under the centre, so that nothing can drive onto it. It is placed before it
			// counts as inside, so that these moves aren't taken for a move off the centre, which would take it out.
			mobile.SetPosition(self, self.World.Map.CellContaining(centre), SubCell.FullCell);
			mobile.SetCenterPosition(self, centre);

			Bunker = bunker;
			bunkerTrait = bunker.Trait<TankBunker>();

			if (conditionToken == Actor.InvalidConditionToken)
				conditionToken = self.GrantCondition(Info.Condition);

			bunkerTrait.TakeIn(bunker, self);
		}

		/// <summary>
		/// Leaves the bunker where the vehicle stands, if it is in one: Condition is revoked and the bunker freed.
		/// </summary>
		public void Leave(Actor self)
		{
			var bunker = Bunker;
			if (bunker == null)
				return;

			Bunker = null;

			if (conditionToken != Actor.InvalidConditionToken)
				conditionToken = self.RevokeCondition(conditionToken);

			bunkerTrait.Release(bunker, self);
			bunkerTrait = null;
		}

		/// <summary>
		/// Leaves the bunker, if the vehicle is in one, for a bunker that can no longer hold it: the vehicle stops what
		/// it was doing and drives back to its cell's centre, and then clear of the bunker's cells if driveOff.
		/// </summary>
		public void LetGo(Actor self, bool driveOff)
		{
			if (Bunker == null)
				return;

			Leave(self);
			self.CancelActivity();
			self.QueueActivity(mobile.ReturnToCell(self));

			if (driveOff)
				self.QueueActivity(new DriveClear(self));
		}

		/// <summary>
		/// An activity that takes the vehicle out of its bunker, if it is in one, and clear of the bunker's cells.
		/// </summary>
		public Activity DriveOut(Actor self)
		{
			var leave = new LeaveBunker(self, this, true);
			leave.Queue(new DriveClear(self));
			return leave;
		}

		void INotifyCenterPositionChanged.CenterPositionChanged(Actor self, byte oldLayer, byte newLayer)
		{
			// A teleport or any other move off the centre takes the vehicle out.
			if (Bunker != null && self.CenterPosition != Bunker.CenterPosition)
				Leave(self);
		}

		void INotifyKilled.Killed(Actor self, AttackInfo e)
		{
			Leave(self);
		}

		void INotifyActorDisposing.Disposing(Actor self)
		{
			Leave(self);
		}

		void INotifyOwnerChanged.OnOwnerChanged(Actor self, Player oldOwner, Player newOwner)
		{
			if (Bunker != null && !Bunker.Owner.IsAlliedWith(newOwner))
				LetGo(self, true);
		}

		protected override void TraitDisabled(Actor self)
		{
			LetGo(self, true);
		}
	}
}
