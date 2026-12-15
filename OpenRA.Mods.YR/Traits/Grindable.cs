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
using OpenRA.Mods.Common.Orders;
using OpenRA.Mods.Common.Traits;
using OpenRA.Mods.YR.Activities;
using OpenRA.Primitives;
using OpenRA.Traits;

namespace OpenRA.Mods.YR.Traits
{
	[Desc("Lets the owner order the unit, which moves on the ground, into a grinder of its own, which pays for it, as",
		"docs/design/grinder.md describes.")]
	public class GrindableInfo : TraitInfo, Requires<MobileInfo>, IRulesetLoaded
	{
		[Desc("What a grinder pays for the unit, whatever its cost and whoever owns it. Zero pays a share of its cost.")]
		public readonly int Value = 0;

		[CursorReference]
		[Desc("Cursor shown over a grinder that takes the unit in.")]
		public readonly string Cursor = "enter";

		[VoiceReference]
		[Desc("Voice to use when ordered into a grinder.")]
		public readonly string Voice = "Move";

		[Desc("Color of the line to the grinder.")]
		public readonly Color TargetLineColor = Color.Yellow;

		void IRulesetLoaded<ActorInfo>.RulesetLoaded(Ruleset rules, ActorInfo ai)
		{
			if (Value < 0)
				throw new YamlException($"{ai.Name}: {nameof(Value)} must be at least 0, but was {Value}.");
		}

		public override object Create(ActorInitializer init) { return new Grindable(this); }
	}

	public class Grindable : IIssueOrder, IResolveOrder, IOrderVoice
	{
		public const string GrindOrder = "Grind";

		public readonly GrindableInfo Info;

		public Grindable(GrindableInfo info)
		{
			Info = info;
		}

		IEnumerable<IOrderTargeter> IIssueOrder.Orders
		{
			get { yield return new GrindOrderTargeter(Info); }
		}

		Order IIssueOrder.IssueOrder(Actor self, IOrderTargeter order, in Target target, bool queued)
		{
			if (order.OrderID != GrindOrder)
				return null;

			return new Order(order.OrderID, self, target, queued);
		}

		string IOrderVoice.VoicePhraseForOrder(Actor self, Order order)
		{
			if (order.OrderString != GrindOrder)
				return null;

			return Info.Voice;
		}

		void IResolveOrder.ResolveOrder(Actor self, Order order)
		{
			if (order.OrderString != GrindOrder)
				return;

			self.QueueActivity(order.Queued, new Grind(self, order.Target, Info));
			self.ShowTargetLines();
		}

		sealed class GrindOrderTargeter : UnitOrderTargeter
		{
			public GrindOrderTargeter(GrindableInfo info)
				: base(GrindOrder, 5, info.Cursor, false, true) { }

			public override bool CanTargetActor(Actor self, Actor target, TargetModifiers modifiers, ref string cursor)
			{
				var grinder = target.TraitOrDefault<Grinder>();
				if (grinder == null || !grinder.Accepts(target, self))
					return false;

				// The world turns the order away from an actor that rejects it, as a slave at work does, so its cursor
				// mustn't offer it, as Mobile's move cursor doesn't. Asked last, since the engine's check allocates and
				// the cursor asks it for every selected unit each frame.
				return self.AcceptsOrder(GrindOrder);
			}

			public override bool CanTargetFrozenActor(Actor self, FrozenActor target, TargetModifiers modifiers, ref string cursor)
			{
				return false;
			}
		}
	}
}
