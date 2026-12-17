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
		"ground. Once it stands still on one cell it rises at ClimbSpeed to LiftHeight, then is drawn at DragSpeed",
		"towards the beam's firer until it is HangDistance from it. A beam lets go once its hits stop, or at once",
		"when its firer dies, leaves the world or changes hands, or the vehicle changes hands or is moved by",
		"anything else; the vehicle then falls at ClimbSpeed plus CrashSpeed to the centre of the cell under it. It",
		"lands unharmed where it could drive onto that cell, and is killed anywhere else. Its Mobile must pause on",
		"LiftedCondition, which the CheckTractableActors lint checks.")]
	public class TractableInfo : ConditionalTraitInfo, Requires<MobileInfo>
	{
		[FieldLoader.Require]
		[GrantedConditionReference]
		[Desc("The condition to grant from the first hold until the vehicle is back on the ground.")]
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

		[Desc("How far from the beam's firer the vehicle stops being drawn.")]
		public readonly WDist HangDistance = new(1536);

		[Desc("How high above the ground the vehicle may be for a beam to take it while no beam holds it.")]
		public readonly WDist MaxTakeHeight = new(512);

		[Desc("The damage types of the kill when the vehicle comes down where it can't stand.")]
		public readonly BitSet<DamageType> DeathTypes = default;

		public override void RulesetLoaded(Ruleset rules, ActorInfo ai)
		{
			base.RulesetLoaded(rules, ai);

			if (string.IsNullOrEmpty(LiftedCondition))
				throw new YamlException($"Actor type `{ai.Name}`: {nameof(Tractable)}'s {nameof(LiftedCondition)} "
					+ "must be a condition's name, but was empty.");

			CheckAtLeast(ai, nameof(LiftHeight), LiftHeight.Length, 1);
			CheckAtLeast(ai, nameof(ClimbSpeed), ClimbSpeed, 1);
			CheckAtLeast(ai, nameof(AirborneHeight), AirborneHeight.Length, 1);
			CheckAtLeast(ai, nameof(CrashSpeed), CrashSpeed, 0);
			CheckAtLeast(ai, nameof(DragSpeed), DragSpeed, 0);
			CheckAtLeast(ai, nameof(HangDistance), HangDistance.Length, 0);
			CheckAtLeast(ai, nameof(MaxTakeHeight), MaxTakeHeight.Length, 0);
		}

		public override object Create(ActorInitializer init) { return new Tractable(this); }

		static void CheckAtLeast(ActorInfo ai, string field, int value, int least)
		{
			if (value < least)
				throw new YamlException($"Actor type `{ai.Name}`: {nameof(Tractable)}'s {field} "
					+ $"must be at least {least}, but was {value}.");
		}
	}

	public class Tractable : ConditionalTrait<TractableInfo>, ITick, ISync, INotifyOwnerChanged
	{
		Mobile mobile;
		IPreventsLift[] preventsLift;

		[Sync]
		Actor holder;

		Target holderTarget;
		Actor lastHolder;

		[Sync]
		int holdUntil;

		// The cell the step the vehicle was in when first held ends on, where it waits to be lifted.
		[Sync]
		CPos stepEnd;

		// Whether the trait, not Mobile, places the vehicle, and where it last placed it.
		[Sync]
		bool moving;

		[Sync]
		WPos placed;

		int liftedToken = Actor.InvalidConditionToken;
		int airborneToken = Actor.InvalidConditionToken;

		public Tractable(TractableInfo info)
			: base(info) { }

		/// <summary>Whether the vehicle is lifted: from the first hold until it is back on the ground.</summary>
		[Sync]
		public bool IsLifted => liftedToken != Actor.InvalidConditionToken;

		/// <summary>The firer of the beam that holds the vehicle, or null while none does.</summary>
		public Actor Holder => holderTarget.Type == TargetType.Actor ? holder : null;

		/// <summary>
		/// Holds <paramref name="self"/> with <paramref name="firer"/>'s beam for the next <paramref name="window"/>
		/// ticks, unless another beam holds it, or no beam does and it can't be taken. The first hold stops what the
		/// vehicle was doing and grants LiftedCondition. A hit from the beam that holds it renews the window.
		/// </summary>
		public void Hold(Actor self, Actor firer, int window)
		{
			if (IsTraitDisabled || self.IsDead || !self.IsInWorld || firer == null)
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
				holderTarget = Target.FromActor(firer);
			}

			lastHolder = firer;
			holdUntil = self.World.WorldTick + window;

			if (!IsLifted)
			{
				self.CancelActivity();
				stepEnd = mobile.ToCell;
				liftedToken = self.GrantCondition(Info.LiftedCondition);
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
			if (!IsLifted || !self.IsInWorld || self.IsDead)
				return;

			// A beam lets go once its hits stop, or at once when its firer dies, leaves the world or changes hands.
			if (holder != null && (holderTarget.Type != TargetType.Actor || self.World.WorldTick >= holdUntil))
				LetGo();

			if (!moving)
			{
				// Something else moved it while it finished its step: a paused Mobile ends the step on its cell.
				if (mobile.ToCell != stepEnd)
					LetGo();

				// Let go before it was ever lifted, so there is nothing to bring down.
				if (Holder == null)
				{
					Release(self);
					return;
				}

				// It finishes the step it is in, which nothing can cancel.
				if (mobile.IsMovingBetweenCells || mobile.CurrentMovementTypes != MovementType.None)
					return;

				moving = true;
				placed = self.CenterPosition;
			}

			// Something else moved it, a chronoshift or a script's teleport.
			if (moving && self.CenterPosition != placed)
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
					? LiftMotion.Drag(holder.CenterPosition - pos, Info.DragSpeed, Info.HangDistance.Length)
					: WVec.Zero;
			}
			else
			{
				newHeight = LiftMotion.Fall(height, Info.ClimbSpeed + Info.CrashSpeed);
				step = LiftMotion.Drag(map.CenterOfCell(mobile.ToCell) - pos, Info.DragSpeed, 0);
			}

			var across = pos + step;

			// The same height above the ground under its new place.
			var next = new WPos(across.X, across.Y, across.Z - map.DistanceAboveTerrain(across).Length + newHeight);

			var cell = map.CellContaining(next);
			if (cell != mobile.ToCell && map.Contains(cell))
				mobile.SetLocation(cell, mobile.FromSubCell, cell, mobile.FromSubCell);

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

		void INotifyOwnerChanged.OnOwnerChanged(Actor self, Player oldOwner, Player newOwner)
		{
			// The beam lets go of a vehicle that changes hands, as the temporal beam does.
			LetGo();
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
			moving = false;

			if (liftedToken != Actor.InvalidConditionToken)
				liftedToken = self.RevokeCondition(liftedToken);

			if (airborneToken != Actor.InvalidConditionToken)
				airborneToken = self.RevokeCondition(airborneToken);
		}
	}
}
