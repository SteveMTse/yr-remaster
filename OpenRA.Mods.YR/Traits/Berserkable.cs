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
using OpenRA.Mods.Common.Activities;
using OpenRA.Mods.Common.Traits;
using OpenRA.Primitives;
using OpenRA.Traits;

namespace OpenRA.Mods.YR.Traits
{
	[Desc("Makes the actor attack whatever is near it, whoever owns it, while the trait is enabled by the condition a",
		"berserk warhead grants. It takes over from the actor's auto-targeting and, when the actor is idle, picks the actor",
		"its target priorities rank first at any relationship, nearest first, and attacks it as a forced attack that may",
		"move. An actor without target priorities, as it never picks a target by itself, picks the nearest of",
		"DefaultTargets. Being enabled or disabled stops the actor as a stop order does. Pair it with a RejectsOrders that",
		"the same condition enables, so the actor takes no orders meanwhile.")]
	public class BerserkableInfo : PausableConditionalTraitInfo
	{
		[Desc("Target types a berserk actor never picks.")]
		public readonly BitSet<TargetableType> InvalidTargets = default;

		[Desc("Target types a berserk actor that has no AutoTargetPriority picks.")]
		public readonly BitSet<TargetableType> DefaultTargets = default;

		[Desc("Fewest ticks between two looks for a target.")]
		public readonly int MinimumScanTimeInterval = 3;

		[Desc("Ticks between two looks for a target stay below this, or at MinimumScanTimeInterval if this is as low.")]
		public readonly int MaximumScanTimeInterval = 8;

		public override void RulesetLoaded(Ruleset rules, ActorInfo ai)
		{
			base.RulesetLoaded(rules, ai);

			if (MaximumScanTimeInterval < MinimumScanTimeInterval)
				throw new YamlException($"{ai.Name}: {nameof(MaximumScanTimeInterval)} must be at least "
					+ $"{nameof(MinimumScanTimeInterval)}, {MinimumScanTimeInterval}, but was {MaximumScanTimeInterval}.");
		}

		public override object Create(ActorInitializer init) { return new Berserkable(this); }
	}

	public class Berserkable : PausableConditionalTrait<BerserkableInfo>, INotifyIdle, IOverrideAutoTarget, ISync
	{
		AttackBase[] attackBases;
		AutoTargetPriority[] priorities;
		Harvester harvester;
		Mobile mobile;
		int scanRadius;

		// The world's tick from which the actor may look for a target again: a deadline, so that the trait, which every
		// unit has, needs no tick of its own.
		[Sync]
		int nextScanTick;

		public Berserkable(BerserkableInfo info)
			: base(info) { }

		protected override void Created(Actor self)
		{
			attackBases = self.TraitsImplementing<AttackBase>().ToArray();
			priorities = self.TraitsImplementing<AutoTargetPriority>().ToArray();
			scanRadius = self.Info.TraitInfoOrDefault<AutoTargetInfo>()?.ScanRadius ?? 0;
			harvester = self.TraitOrDefault<Harvester>();
			mobile = self.TraitOrDefault<Mobile>();

			base.Created(self);
		}

		protected override void TraitEnabled(Actor self)
		{
			// The gas takes the unit over at once, whatever it was doing, and it looks for a target on its next idle tick.
			nextScanTick = self.World.WorldTick;
			self.StopActing();
		}

		protected override void TraitDisabled(Actor self)
		{
			// A unit coming to its senses stops attacking whatever the gas made it attack, and a harvester that can move
			// goes back to work as it does when made: the gas took its harvest, and nothing else would send it out again.
			self.StopActing();
			if (harvester != null && mobile != null && !harvester.IsTraitDisabled && harvester.Info.SearchOnCreation)
				self.QueueActivity(new FindAndDeliverResources(self));
		}

		bool IOverrideAutoTarget.TryGetAutoTargetOverride(Actor self, out Target target)
		{
			// Nothing but this trait picks a berserk unit's targets: not its scans, nor its return of fire.
			target = Target.Invalid;
			return !IsTraitDisabled;
		}

		void INotifyIdle.TickIdle(Actor self)
		{
			if (IsTraitDisabled || IsTraitPaused || self.World.WorldTick < nextScanTick)
				return;

			nextScanTick = self.World.WorldTick
				+ self.World.SharedRandom.Next(Info.MinimumScanTimeInterval, Info.MaximumScanTimeInterval);

			foreach (var ab in attackBases)
			{
				if (ab.IsTraitDisabled)
					continue;

				var range = scanRadius > 0 ? WDist.FromCells(scanRadius) : ab.GetMaximumRange();
				var target = ChooseTarget(self, ab, range);
				if (target.Type == TargetType.Invalid)
					continue;

				foreach (var attack in attackBases)
					if (!attack.IsTraitDisabled)
						attack.AttackTarget(target, AttackSource.AutoTarget, false, true, true);

				return;
			}
		}

		// As AutoTarget.ChooseTarget, but at every relationship, with forced armaments, and with the lowest actor id
		// breaking a tie so that the order the actor map gives decides nothing.
		Target ChooseTarget(Actor self, AttackBase ab, WDist range)
		{
			var chosen = Target.Invalid;
			var chosenPriority = int.MinValue;
			var chosenDistance = long.MaxValue;
			var chosenId = uint.MaxValue;

			foreach (var actor in self.World.FindActorsInCircle(self.CenterPosition, range))
			{
				if (actor == self || PreventsAutoTarget(self, actor) || !actor.CanBeViewedByPlayer(self.Owner))
					continue;

				var targetTypes = actor.GetEnabledTargetTypes();
				if (Info.InvalidTargets.Overlaps(targetTypes))
					continue;

				if (!TryGetPriority(targetTypes, out var priority) || priority < chosenPriority)
					continue;

				var distance = (actor.CenterPosition - self.CenterPosition).LengthSquared;
				if (priority == chosenPriority && (distance > chosenDistance || (distance == chosenDistance && actor.ActorID > chosenId)))
					continue;

				var target = Target.FromActor(actor);
				if (!ab.ChooseArmamentsForTarget(target, true).Any())
					continue;

				chosen = target;
				chosenPriority = priority;
				chosenDistance = distance;
				chosenId = actor.ActorID;
			}

			return chosen;
		}

		// The highest priority of the enabled target priorities that accept the target types, at any relationship.
		bool TryGetPriority(BitSet<TargetableType> targetTypes, out int priority)
		{
			if (priorities.Length == 0)
			{
				priority = 0;
				return Info.DefaultTargets.Overlaps(targetTypes);
			}

			var accepted = false;
			priority = int.MinValue;
			foreach (var p in priorities)
			{
				if (p.IsTraitDisabled || !p.Info.ValidTargets.Overlaps(targetTypes) || p.Info.InvalidTargets.Overlaps(targetTypes))
					continue;

				accepted = true;
				if (p.Info.Priority > priority)
					priority = p.Info.Priority;
			}

			return accepted;
		}

		static bool PreventsAutoTarget(Actor attacker, Actor target)
		{
			foreach (var disabler in target.TraitsImplementing<IDisableEnemyAutoTarget>())
				if (disabler.DisableEnemyAutoTarget(target, attacker))
					return true;

			return false;
		}
	}
}
