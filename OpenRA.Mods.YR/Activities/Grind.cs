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
using OpenRA.Mods.Common.Activities;
using OpenRA.Mods.Common.Effects;
using OpenRA.Mods.Common.Traits;
using OpenRA.Mods.YR.Traits;
using OpenRA.Traits;

namespace OpenRA.Mods.YR.Activities
{
	/// <summary>
	/// Takes a unit into a grinder of its owner's, which pays the owner for it, as docs/design/grinder.md describes. A
	/// transport puts its passengers out at the door first. The unit waits at the door of a paused grinder, steps back out
	/// to it from one paused while it went in, and gives up once the grinder no longer takes it in or either of them has
	/// changed hands since the order.
	/// </summary>
	public sealed class Grind : Enter
	{
		readonly GrindableInfo info;
		readonly Cargo cargo;
		readonly IMove move;
		readonly Actor grinderActor;
		readonly Grinder grinder;

		public Grind(Actor self, in Target target, GrindableInfo info)
			: base(self, target, info.TargetLineColor)
		{
			this.info = info;
			cargo = self.TraitOrDefault<Cargo>();
			move = self.Trait<IMove>();

			if (target.Type == TargetType.Actor)
			{
				grinderActor = target.Actor;
				grinder = grinderActor.TraitOrDefault<Grinder>();
			}
		}

		protected override void TickInner(Actor self, in Target target, bool targetIsDeadOrHiddenActor)
		{
			if (IsCanceling)
				return;

			// A unit that changes hands no longer has its grinder's owner, which Accepts asks for. A grinder that changes
			// hands is a new actor to the engine, so it is no longer a valid target, as if it had died.
			if (targetIsDeadOrHiddenActor || grinder == null || !grinder.Accepts(grinderActor, self))
				Cancel(self, true);
		}

		protected override bool TryStartEnter(Actor self, Actor targetActor)
		{
			if (grinder.IsTraitPaused)
				return false;

			if (cargo == null || cargo.IsEmpty())
				return true;

			if (cargo.CanUnload())
				QueueChild(new UnloadCargo(self, cargo.Info.LoadRange));

			return false;
		}

		protected override void OnEnterComplete(Actor self, Actor targetActor)
		{
			// The engine checks a building's state only before the unit goes in, so a grinder paused on the way in would
			// still take it: the unit steps back out instead and waits at the door for a walk in of its own.
			if (grinder.IsTraitPaused)
			{
				QueueChild(move.ReturnToCell(self));
				QueueChild(new Grind(self, Target.FromActor(targetActor), info));
				return;
			}

			var owner = targetActor.Owner;
			var cost = self.Info.TraitInfoOrDefault<ValuedInfo>()?.Cost ?? 0;
			var payment = GrinderPayment.Value(info.Value, cost, CostMultipliers(self, owner),
				grinder.Info.RefundPercent, owner.IsBot);

			var paid = owner.PlayerActor.Trait<PlayerResources>().ChangeCash(payment);
			if (paid > 0 && owner.IsAlliedWith(self.World.RenderPlayer))
			{
				var text = FloatingText.FormatCashTick(paid);
				self.World.AddFrameEndTask(w => w.Add(new FloatingText(targetActor.CenterPosition, targetActor.OwnerColor(), text, 30)));
			}

			foreach (var nct in targetActor.TraitsImplementing<INotifyCashTransfer>())
				nct.OnAcceptingCash(targetActor, self);

			foreach (var nct in self.TraitsImplementing<INotifyCashTransfer>())
				nct.OnDeliveringCash(self, targetActor);

			self.Dispose();
		}

		// A multiplier may hold for one production queue only, so the unit is priced as the first of the owner's queues
		// that builds it would price it. It runs once for each unit ground, which is why LINQ is fine here.
		static IEnumerable<int> CostMultipliers(Actor unit, Player owner)
		{
			var queues = unit.Info.TraitInfoOrDefault<BuildableInfo>()?.Queue;
			var queue = queues == null ? null : owner.PlayerActor.TraitsImplementing<ProductionQueue>()
				.Select(q => q.Info.Type).FirstOrDefault(queues.Contains);

			var techTree = owner.PlayerActor.Trait<TechTree>();
			return unit.Info.TraitInfos<IProductionCostModifierInfo>().Select(m => m.GetProductionCostModifier(techTree, queue));
		}
	}
}
