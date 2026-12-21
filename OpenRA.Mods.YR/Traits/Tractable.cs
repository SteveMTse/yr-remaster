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
using OpenRA.Mods.Cnc.Activities;
using OpenRA.Mods.Common.Activities;
using OpenRA.Mods.Common.Traits;
using OpenRA.Primitives;
using OpenRA.Traits;

namespace OpenRA.Mods.YR.Traits
{
	/// <summary>A trait that keeps its actor from being lifted by a tractor beam while it says so.</summary>
	[RequireExplicitImplementation]
	public interface IPreventsLift
	{
		bool PreventsLift(Actor self);
	}

	[Desc("Lets the beams of TractorBeamWarhead weapons lift the vehicle, draw it towards their firer and let it fall",
		"(docs/design/tractor-beam.md). The first beam that hits it holds it; no beam takes it while it is higher",
		"than MaxTakeHeight, as when it falls from a beam, nor while a trait such as Bunkerable keeps it on the",
		"ground. The beam stops what the vehicle is doing, and lifts it once that has ended: it rises at ClimbSpeed",
		"to LiftHeight, then is drawn at DragSpeed towards the beam's firer until it is HangDistance from it, or just",
		"outside the beam's minimum range where that is farther. No two vehicles are lifted over one cell. A beam",
		"lets go once its hits stop, or at once when its firer dies, leaves the world or changes hands, or the vehicle",
		"changes hands or is moved by anything else; the vehicle then falls at ClimbSpeed plus CrashSpeed to the",
		"centre of the cell under it. It lands unharmed where it could drive onto that cell, and is killed anywhere",
		"else. A harvester goes back to its harvest. The vehicle must take no orders on StoppingCondition, as each",
		"would give it more to do before it is lifted, and its Mobile must pause on LiftedCondition, which the",
		"CheckTractableActors lint checks.")]
	public class TractableInfo : ConditionalTraitInfo, Requires<MobileInfo>
	{
		[FieldLoader.Require]
		[GrantedConditionReference]
		[Desc("The condition to grant from the first hold until what the vehicle was doing has ended.")]
		public readonly string StoppingCondition = null;

		[FieldLoader.Require]
		[GrantedConditionReference]
		[Desc("The condition to grant from when the vehicle is lifted until it is back on the ground.")]
		public readonly string LiftedCondition = null;

		[GrantedConditionReference]
		[Desc("The condition to grant while the vehicle is lifted at least AirborneHeight above the ground.")]
		public readonly string AirborneCondition = null;

		[Desc("From how high above the ground the vehicle counts as in the air.")]
		public readonly WDist AirborneHeight = new(832);

		[Desc("How high above the ground a beam lifts the vehicle.")]
		public readonly WDist LiftHeight = new(2000);

		[Desc("How far the vehicle rises in a tick.")]
		public readonly int ClimbSpeed = 20;

		[Desc("How much faster than ClimbSpeed the vehicle falls once it is let go.")]
		public readonly int CrashSpeed = 20;

		[Desc("How far a beam draws the vehicle across in a tick once it is at LiftHeight, and how fast a falling",
			"vehicle moves across to the centre of the cell under it.")]
		public readonly int DragSpeed = 56;

		[Desc("How far from the beam's firer the vehicle stops being drawn, unless the beam's minimum range is longer.")]
		public readonly WDist HangDistance = new(1536);

		[Desc("How high above the ground the vehicle may be for a beam to take it while no beam holds it.")]
		public readonly WDist MaxTakeHeight = new(512);

		[Desc("The damage types of the kill when the vehicle comes down where it can't stand.")]
		public readonly BitSet<DamageType> DeathTypes = default;

		public override void RulesetLoaded(Ruleset rules, ActorInfo ai)
		{
			base.RulesetLoaded(rules, ai);

			CheckNamed(ai, nameof(StoppingCondition), StoppingCondition);
			CheckNamed(ai, nameof(LiftedCondition), LiftedCondition);
			CheckAtLeast(ai, nameof(LiftHeight), LiftHeight.Length, 1);
			CheckAtLeast(ai, nameof(ClimbSpeed), ClimbSpeed, 1);
			CheckAtLeast(ai, nameof(AirborneHeight), AirborneHeight.Length, 1);
			CheckAtLeast(ai, nameof(CrashSpeed), CrashSpeed, 0);
			CheckAtLeast(ai, nameof(DragSpeed), DragSpeed, 0);
			CheckAtLeast(ai, nameof(HangDistance), HangDistance.Length, 0);
			CheckAtLeast(ai, nameof(MaxTakeHeight), MaxTakeHeight.Length, 0);
		}

		public override object Create(ActorInitializer init) { return new Tractable(this); }

		static void CheckNamed(ActorInfo ai, string field, string condition)
		{
			if (string.IsNullOrEmpty(condition))
				throw new YamlException($"Actor type `{ai.Name}`: {nameof(Tractable)}'s {field} "
					+ "must be a condition's name, but was empty.");
		}

		static void CheckAtLeast(ActorInfo ai, string field, int value, int least)
		{
			if (value < least)
				throw new YamlException($"Actor type `{ai.Name}`: {nameof(Tractable)}'s {field} "
					+ $"must be at least {least}, but was {value}.");
		}
	}

	public class Tractable : ConditionalTrait<TractableInfo>, ITick, ISync, IResolveOrder, INotifyOwnerChanged
	{
		Mobile mobile;
		IPreventsLift[] preventsLift;

		[Sync]
		Actor holder;

		Target holderTarget;
		Actor lastHolder;

		[Sync]
		int holdUntil;

		// How far from its firer the beam that holds the vehicle draws it in, or last did.
		[Sync]
		int hangDistance;

		// The cell the vehicle was last on its way to while it ends what the beam has stopped, as it still moves by itself
		// until then.
		[Sync]
		CPos stoppingAt;

		// Whether the beam ended a harvest, or one that waited its turn, which goes on once the beam has let go, as nothing
		// else starts it again and its owner may never have ordered it.
		[Sync]
		bool resumesHarvest;

		// Where the trait last placed the lifted vehicle.
		[Sync]
		WPos placed;

		int stoppingToken = Actor.InvalidConditionToken;
		int liftedToken = Actor.InvalidConditionToken;
		int airborneToken = Actor.InvalidConditionToken;

		public Tractable(TractableInfo info)
			: base(info) { }

		/// <summary>Whether a beam has stopped the vehicle, which has yet to end what it was doing.</summary>
		[Sync]
		public bool IsStopping => stoppingToken != Actor.InvalidConditionToken;

		/// <summary>Whether the vehicle is lifted, from when it has stopped until it is back on the ground.</summary>
		[Sync]
		public bool IsLifted => liftedToken != Actor.InvalidConditionToken;

		/// <summary>The firer of the beam that holds the vehicle, or null while none does.</summary>
		public Actor Holder => holderTarget.Type == TargetType.Actor ? holder : null;

		/// <summary>
		/// Holds <paramref name="self"/> with <paramref name="firer"/>'s beam, which can't fire at anything within
		/// <paramref name="minRange"/>, for the next <paramref name="window"/> ticks, unless another beam holds it, or
		/// no beam does and it can't be taken. The first hold stops what the vehicle is doing, and the vehicle is
		/// lifted once that has ended. Another hit from the same beam renews the window.
		/// </summary>
		public void Hold(Actor self, Actor firer, WDist minRange, int window)
		{
			if (IsTraitDisabled || self.IsDead || !self.IsInWorld)
				return;

			// A firer that has died or left the world since it fired holds nothing.
			var beam = Target.FromActor(firer);
			if (beam.Type != TargetType.Actor)
				return;

			// Another beam holds it.
			if (Holder != null && holder != firer)
				return;

			// A new beam, or the same firer after it changed hands.
			if (Holder == null)
			{
				if (!CanBeTaken(self))
					return;

				holder = firer;
				holderTarget = beam;
			}

			lastHolder = firer;
			holdUntil = self.World.WorldTick + window;
			hangDistance = LiftMotion.HangDistance(Info.HangDistance.Length, minRange.Length);

			if (!IsStopping && !IsLifted)
			{
				stoppingToken = self.GrantCondition(Info.StoppingCondition);
				stoppingAt = mobile.ToCell;
				Stop(self);
			}
		}

		// No beam takes a vehicle already in the air, nor one a trait keeps on the ground, as the original's beam
		// has no effect on either.
		bool CanBeTaken(Actor self)
		{
			if (self.World.Map.DistanceAboveTerrain(self.CenterPosition).Length > Info.MaxTakeHeight.Length)
				return false;

			foreach (var prevents in preventsLift)
				if (prevents.PreventsLift(self))
					return false;

			return true;
		}

		protected override void Created(Actor self)
		{
			mobile = self.Trait<Mobile>();
			preventsLift = self.TraitsImplementing<IPreventsLift>().ToArray();
			base.Created(self);
		}

		void ITick.Tick(Actor self)
		{
			if (!(IsStopping || IsLifted) || !self.IsInWorld || self.IsDead)
				return;

			// A beam lets go once its hits stop, or at once when its firer dies, leaves the world or changes hands.
			if (holder != null && (holderTarget.Type != TargetType.Actor || self.World.WorldTick >= holdUntil))
				LetGo();

			if (IsStopping)
				TickStopping(self);

			if (IsLifted)
				TickLifted(self);
		}

		// The beam lifts the vehicle only once what it was doing has ended. The engine lets nothing cut short a step
		// between two cells, nor the drive out of a factory, and a vehicle drives clear of a bunker before anything else:
		// lifted before its end, such a drive would go on once the vehicle is back on the ground, and put it back where
		// the beam took it.
		void TickStopping(Actor self)
		{
			// A vehicle drives from cell to cell, so something else moved it: a chronoshift or a script's teleport.
			if ((mobile.ToCell - stoppingAt).LengthSquared > 2)
				LetGo();

			stoppingAt = mobile.ToCell;

			// Let go before it was lifted, so there is nothing to bring down.
			if (Holder == null)
			{
				Release(self);
				return;
			}

			// What the beam has stopped may give the vehicle more to do as it ends, as a repair sends it to the depot's rally
			// point, and so may something else, such as a nudge: the beam stops that too.
			if (!self.IsIdle)
				Stop(self);

			if (!self.IsIdle || IsUnderLiftedVehicle(self, mobile.ToCell))
				return;

			stoppingToken = self.RevokeCondition(stoppingToken);
			liftedToken = self.GrantCondition(Info.LiftedCondition);
			placed = self.CenterPosition;
		}

		void Stop(Actor self)
		{
			// A harvest waits behind a new harvester's drive out of its factory, and the engine queues one behind an unloading
			// that ends, cancelled or not. One that is ending already was ended by the vehicle's owner, if not by the beam.
			for (var activity = self.CurrentActivity; activity != null; activity = activity.NextActivity)
			{
				// A chronoshift has ended what there was, and waits for the vehicle's step. To cancel that again would drop the
				// shift with it.
				if (activity is Teleport)
					return;

				resumesHarvest |= activity is FindAndDeliverResources && !activity.IsCanceling;
			}

			self.CancelActivity();
		}

		void TickLifted(Actor self)
		{
			// Something else moved it, a chronoshift or a script's teleport.
			if (self.CenterPosition != placed)
				LetGo();

			var map = self.World.Map;
			var pos = self.CenterPosition;
			var height = map.DistanceAboveTerrain(pos).Length;

			int newHeight;
			WVec step;
			if (Holder != null)
			{
				newHeight = LiftMotion.Rise(height, Info.LiftHeight.Length, Info.ClimbSpeed);
				step = height >= Info.LiftHeight.Length
					? LiftMotion.Drag(holder.CenterPosition - pos, Info.DragSpeed, hangDistance)
					: WVec.Zero;
			}
			else
			{
				newHeight = LiftMotion.Fall(height, Info.ClimbSpeed + Info.CrashSpeed);
				step = LiftMotion.Drag(map.CenterOfCell(mobile.ToCell) - pos, Info.DragSpeed, 0);
			}

			var across = pos + step;
			var cell = map.CellContaining(across);
			if (cell != mobile.ToCell)
			{
				if (map.Contains(cell) && !IsUnderLiftedVehicle(self, cell))
					mobile.SetLocation(cell, mobile.FromSubCell, cell, mobile.FromSubCell);
				else
					across = pos;
			}

			// The same height above the ground under its new place.
			var next = new WPos(across.X, across.Y, across.Z - map.DistanceAboveTerrain(across).Length + newHeight);
			mobile.SetCenterPosition(self, next);
			placed = next;

			// An empty AirborneCondition grants nothing.
			if (!string.IsNullOrEmpty(Info.AirborneCondition))
			{
				if (airborneToken == Actor.InvalidConditionToken)
				{
					if (newHeight >= Info.AirborneHeight.Length)
						airborneToken = self.GrantCondition(Info.AirborneCondition);
				}
				else if (newHeight < Info.AirborneHeight.Length)
					airborneToken = self.RevokeCondition(airborneToken);
			}

			if (Holder == null && newHeight == 0)
				Land(self);
		}

		// Two vehicles over one cell would come down on each other, so a beam neither lifts nor draws one to where
		// another hangs.
		static bool IsUnderLiftedVehicle(Actor self, CPos cell)
		{
			foreach (var other in self.World.ActorMap.GetActorsAt(cell))
				if (other != self && other.TraitOrDefault<Tractable>() is { IsLifted: true })
					return true;

			return false;
		}

		void IResolveOrder.ResolveOrder(Actor self, Order order)
		{
			// Its owner has something else in mind for a harvester they order to stop or to attack while it hangs.
			if (IsLifted)
				resumesHarvest = false;
		}

		void INotifyOwnerChanged.OnOwnerChanged(Actor self, Player oldOwner, Player newOwner)
		{
			// The beam lets go of a vehicle that changes hands, as the temporal beam does.
			LetGo();
			resumesHarvest = false;
		}

		protected override void TraitDisabled(Actor self)
		{
			// The vehicle falls, as it does when the beam lets go.
			LetGo();
		}

		void LetGo()
		{
			holder = null;
			holderTarget = Target.Invalid;
		}

		void Land(Actor self)
		{
			var cell = mobile.ToCell;
			if (!mobile.CanEnterCell(cell, self))
			{
				// As the engine kills a paradropped unit that lands where it can't stand; the beam's firer gets the
				// kill.
				self.Kill(lastHolder != null && !lastHolder.IsDead ? lastHolder : self, Info.DeathTypes);
				return;
			}

			mobile.SetPosition(self, cell, mobile.FromSubCell);
			Release(self);
		}

		void Release(Actor self)
		{
			LetGo();
			lastHolder = null;

			if (stoppingToken != Actor.InvalidConditionToken)
				stoppingToken = self.RevokeCondition(stoppingToken);

			if (liftedToken != Actor.InvalidConditionToken)
				liftedToken = self.RevokeCondition(liftedToken);

			if (airborneToken != Actor.InvalidConditionToken)
				airborneToken = self.RevokeCondition(airborneToken);

			if (resumesHarvest)
				self.QueueActivity(new FindAndDeliverResources(self));

			resumesHarvest = false;
		}
	}
}
