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
using OpenRA.Mods.Common.Traits;
using OpenRA.Mods.RA2.Traits;
using OpenRA.Traits;

namespace OpenRA.Mods.YR.Traits
{
	[TraitLocation(SystemActors.Player)]
	[Desc("Sends units that the bot's mind controllers hold into its grinders while it is short of money. Such a unit goes",
		"back to its owner when its controller dies, so a poor bot does better to be paid for it.")]
	public class GrinderBotModuleInfo : ConditionalTraitInfo
	{
		[Desc("Send units only while the bot's cash and resources together are below this.")]
		public readonly int CashBelow = 2000;

		[Desc("Send only units that cost at least this much.")]
		public readonly int MinimumCost = 500;

		[Desc("Ticks between two looks for units to send.")]
		public readonly int ScanInterval = 125;

		[Desc("The most units sent at one look.")]
		public readonly int UnitsPerScan = 2;

		public override void RulesetLoaded(Ruleset rules, ActorInfo ai)
		{
			base.RulesetLoaded(rules, ai);

			if (ScanInterval < 1)
				throw new YamlException($"{ai.Name}: {nameof(ScanInterval)} must be at least 1, but was {ScanInterval}.");

			if (UnitsPerScan < 1)
				throw new YamlException($"{ai.Name}: {nameof(UnitsPerScan)} must be at least 1, but was {UnitsPerScan}.");
		}

		public override object Create(ActorInitializer init) { return new GrinderBotModule(init.Self, this); }
	}

	public class GrinderBotModule : ConditionalTrait<GrinderBotModuleInfo>, IBotTick
	{
		readonly World world;
		readonly Player player;
		PlayerResources playerResources;
		int scanDelay;

		public GrinderBotModule(Actor self, GrinderBotModuleInfo info)
			: base(info)
		{
			world = self.World;
			player = self.Owner;
		}

		protected override void Created(Actor self)
		{
			playerResources = self.Owner.PlayerActor.Trait<PlayerResources>();
			base.Created(self);
		}

		protected override void TraitEnabled(Actor self)
		{
			// Bots that all looked on the same tick would slow that tick down.
			scanDelay = world.LocalRandom.Next(Info.ScanInterval);
		}

		void IBotTick.BotTick(IBot bot)
		{
			if (--scanDelay > 0)
				return;

			scanDelay = Info.ScanInterval;

			if (playerResources.GetCashAndResources() >= Info.CashBelow)
				return;

			var grinders = FindGrinders();
			if (grinders.Count == 0)
				return;

			var sent = 0;
			foreach (var pair in world.ActorsWithTrait<MindControllable>())
			{
				if (!IsWorthGrinding(pair.Actor, pair.Trait))
					continue;

				var grinder = Nearest(grinders, pair.Actor);
				bot.QueueOrder(new Order(Grindable.GrindOrder, pair.Actor, Target.FromActor(grinder), false));
				if (++sent == Info.UnitsPerScan)
					break;
			}
		}

		List<Actor> FindGrinders()
		{
			var result = new List<Actor>();
			foreach (var pair in world.ActorsWithTrait<Grinder>())
			{
				if (pair.Actor.Owner != player || pair.Actor.IsDead || !pair.Actor.IsInWorld)
					continue;

				if (pair.Trait.IsTraitDisabled || pair.Trait.IsTraitPaused)
					continue;

				result.Add(pair.Actor);
			}

			return result;
		}

		bool IsWorthGrinding(Actor unit, MindControllable control)
		{
			if (unit.Owner != player || unit.IsDead || !unit.IsInWorld || !unit.IsIdle)
				return false;

			// A unit whose change of hands is under way may be its owner's again by the time the order arrives.
			if (control.Master == null || control.PendingOwner != null)
				return false;

			var cost = unit.Info.TraitInfoOrDefault<ValuedInfo>()?.Cost ?? 0;
			return cost >= Info.MinimumCost && unit.Info.HasTraitInfo<GrindableInfo>() && unit.AcceptsOrder(Grindable.GrindOrder);
		}

		static Actor Nearest(List<Actor> grinders, Actor unit)
		{
			var nearest = grinders[0];
			var nearestDistance = long.MaxValue;
			foreach (var grinder in grinders)
			{
				var distance = (grinder.CenterPosition - unit.CenterPosition).HorizontalLengthSquared;
				if (distance >= nearestDistance)
					continue;

				nearestDistance = distance;
				nearest = grinder;
			}

			return nearest;
		}
	}
}
