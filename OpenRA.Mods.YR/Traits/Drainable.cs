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
using OpenRA.Mods.Common.Traits;
using OpenRA.Traits;

namespace OpenRA.Mods.YR.Traits
{
	[Desc("Lets a DrainWarhead drain the building. Every CashInterval ticks that a drain holds it, the building's owner pays",
		"the drainer's owner CashAmount, or what it has if less, from its cash and stored resources. With PowerOutage, each",
		"drain puts the building's owner out of power for its window, unless an outage with longer left is running. With",
		"Condition, the building has the condition for as long as any drain holds it. A drainer that dies, leaves the world",
		"or changes hands lets go at once, and every drainer lets go when the building changes hands or the trait is",
		"disabled.")]
	public class DrainableInfo : ConditionalTraitInfo, Requires<BuildingInfo>
	{
		[Desc("Money the building's owner pays each drainer's owner every CashInterval ticks.")]
		public readonly int CashAmount = 0;

		[Desc("Ticks between payments: at least 1 when CashAmount is more than 0.")]
		public readonly int CashInterval = 0;

		[Desc("Put the building's owner out of power while it is drained.")]
		public readonly bool PowerOutage = false;

		[GrantedConditionReference]
		[Desc("Condition granted to the building while it is drained. None if empty.")]
		public readonly string Condition = null;

		public override void RulesetLoaded(Ruleset rules, ActorInfo ai)
		{
			base.RulesetLoaded(rules, ai);

			if (CashAmount < 0)
				throw new YamlException($"{ai.Name}: {nameof(CashAmount)} can't be below 0, but was {CashAmount}.");

			if (CashInterval < 0)
				throw new YamlException($"{ai.Name}: {nameof(CashInterval)} can't be below 0, but was {CashInterval}.");

			if (CashAmount > 0 && CashInterval < 1)
				throw new YamlException($"{ai.Name}: {nameof(CashInterval)} must be at least 1 while {nameof(CashAmount)} "
					+ $"is more than 0, but was {CashInterval}.");
		}

		public override object Create(ActorInitializer init) { return new Drainable(this); }
	}

	public class Drainable : ConditionalTrait<DrainableInfo>, ITick, ISync, INotifyOwnerChanged
	{
		// A drain is its drainer as a target, which is invalid once the drainer dies, leaves the world or changes hands,
		// so the payments stop there and then.
		static readonly Func<Target, bool> CanHold = drainer => drainer.Type == TargetType.Actor;

		readonly DrainHolds<Target> holds;
		PlayerResources ownerResources;
		PowerManager ownerPower;
		Action<Target> pay;
		int conditionToken = Actor.InvalidConditionToken;

		public Drainable(DrainableInfo info)
			: base(info)
		{
			// A building that pays nothing counts no ticks towards a payment.
			holds = new DrainHolds<Target>(info.CashAmount > 0 ? info.CashInterval : 0);
		}

		/// <summary>How many drains hold the building.</summary>
		[Sync]
		public int Drainers => holds.Count;

		protected override void Created(Actor self)
		{
			CacheOwner(self);

			// Built once, so that a tick allocates nothing.
			pay = drainer => Pay(drainer.Actor);

			base.Created(self);
		}

		/// <summary>
		/// Holds the building with <paramref name="drainer"/>'s drain for <paramref name="window"/> ticks, as each of its
		/// hits does, gives the building the condition it has while drained, and puts its owner out of power for as long if
		/// the trait says so and no longer outage is running.
		/// </summary>
		public void Drain(Actor self, Actor drainer, int window)
		{
			var drain = Target.FromActor(drainer);
			if (IsTraitDisabled || self.IsDead || !CanHold(drain))
				return;

			holds.Hold(drain, self.World.WorldTick + window, CanHold);
			UpdateCondition(self);

			// A longer outage keeps its own time left, so a spy's is never cut short by a shorter one.
			if (Info.PowerOutage && ownerPower != null && ownerPower.PowerOutageRemainingTicks < window)
				ownerPower.TriggerPowerOutage(window);
		}

		void ITick.Tick(Actor self)
		{
			if (!holds.IsHeld || self.IsDead)
				return;

			holds.Tick(self.World.WorldTick, CanHold, pay);
			UpdateCondition(self);
		}

		void INotifyOwnerChanged.OnOwnerChanged(Actor self, Player oldOwner, Player newOwner)
		{
			// A building that changes hands goes free: the new owner owes nothing for the old one's drains, and a disc
			// still over it holds it again with its next hit.
			LetGo(self);
			CacheOwner(self);
		}

		protected override void TraitDisabled(Actor self)
		{
			LetGo(self);
		}

		void LetGo(Actor self)
		{
			holds.LetGo();
			UpdateCondition(self);
		}

		void UpdateCondition(Actor self)
		{
			var isGranted = conditionToken != Actor.InvalidConditionToken;
			if (string.IsNullOrEmpty(Info.Condition) || holds.IsHeld == isGranted)
				return;

			conditionToken = isGranted ? self.RevokeCondition(conditionToken) : self.GrantCondition(Info.Condition);
		}

		void CacheOwner(Actor self)
		{
			ownerResources = self.Owner.PlayerActor.Trait<PlayerResources>();
			ownerPower = self.Owner.PlayerActor.TraitOrDefault<PowerManager>();
		}

		void Pay(Actor drainer)
		{
			var amount = Math.Min(Info.CashAmount, ownerResources.GetCashAndResources());
			if (amount <= 0)
				return;

			ownerResources.TakeCash(amount);
			drainer.Owner.PlayerActor.Trait<PlayerResources>().GiveCash(amount);
		}
	}
}
