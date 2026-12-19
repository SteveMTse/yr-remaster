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
using System.Collections.Generic;
using System.Linq;
using OpenRA.GameRules;
using OpenRA.Mods.Common.Lint;
using OpenRA.Mods.Common.Traits;
using OpenRA.Mods.YR.Traits;
using OpenRA.Mods.YR.Warheads;

namespace OpenRA.Mods.YR.Lint
{
	/// <summary>
	/// Checks that a berserk actor takes no order and that a berserk warhead grants time. A berserk actor's
	/// <c>Berserkable</c> must need one condition, a <c>RejectsOrders</c> that refuses every order must hold while that
	/// condition is granted, and every other <c>RejectsOrders</c> of the actor that refuses or excepts orders by name must
	/// fail while it is: the engine lets an order pass that one enabled instance excepts, or that no enabled instance
	/// refuses by name while one has a list. A <c>BerserkWarhead</c> must grant at least one tick, and a condition that
	/// some actor's <c>Berserkable</c> needs: any other sends nothing berserk. Its weapon must aim at no actor without a
	/// <c>Berserkable</c>: the engine asks only the weapon's own target types before it fires, not its warheads, and what
	/// fires a gas that kills nothing would stay on such a target for good.
	/// </summary>
	public class CheckBerserkActors : ILintRulesPass
	{
		// ConditionImplication tries every combination of the other conditions an expression names, so it refuses more.
		const int MaxOtherConditions = 16;

		void ILintRulesPass.Run(Action<string> emitError, Action<string> emitWarning, ModData modData, Ruleset rules)
		{
			Check(emitError, rules.Actors.Values, rules.Weapons);
		}

		/// <summary>Reports each berserk actor of <paramref name="actors"/> that could take an order while berserk, and
		/// each berserk warhead of <paramref name="weapons"/>, by the weapons' names, that grants no time or a condition
		/// that no actor's <c>Berserkable</c> needs, or whose weapon aims at what can't go berserk.</summary>
		public static void Check(Action<string> emitError, IEnumerable<ActorInfo> actors,
			IReadOnlyDictionary<string, WeaponInfo> weapons)
		{
			var conditions = new HashSet<string>();
			foreach (var actor in actors)
				foreach (var berserkable in actor.TraitInfos<BerserkableInfo>())
				{
					var condition = CheckRefusals(emitError, actor, berserkable);
					if (condition != null)
						conditions.Add(condition);
				}

			foreach (var (name, weapon) in weapons)
			{
				var warheads = weapon.Warheads.OfType<BerserkWarhead>().ToList();
				foreach (var warhead in warheads)
				{
					if (warhead.Damage < 1)
						emitError($"{name}: a BerserkWarhead grants no time, as its Damage is {warhead.Damage}.");

					if (!conditions.Contains(warhead.Condition))
						emitError($"{name}: a BerserkWarhead grants '{warhead.Condition}', which no actor's Berserkable "
							+ "needs, so it sends nothing berserk.");
				}

				if (warheads.Count > 0)
					CheckTargets(emitError, actors, name, weapon);
			}
		}

		// A weapon that names no target types aims at almost everything, so one error names an actor and counts the rest.
		static void CheckTargets(Action<string> emitError, IEnumerable<ActorInfo> actors, string name, WeaponInfo weapon)
		{
			var wrong = actors
				.Where(a => !a.HasTraitInfo<BerserkableInfo>()
					&& a.TraitInfos<TargetableInfo>().Any(t => weapon.IsValidTarget(t.TargetTypes)))
				.Select(a => a.Name)
				.ToList();

			if (wrong.Count > 0)
				emitError($"{name}: it aims at {wrong[0]}, which has no Berserkable, and at {wrong.Count - 1} more such "
					+ "actors; a weapon with a BerserkWarhead must aim only at what it can send berserk.");
		}

		// Returns the one condition the Berserkable needs, or null when its gate is what it reports.
		static string CheckRefusals(Action<string> emitError, ActorInfo actor, BerserkableInfo berserkable)
		{
			var gate = berserkable.RequiresCondition;
			var named = gate?.Variables.Distinct().ToList();
			if (named == null || named.Count != 1 || !ConditionImplication.HoldsWhile(gate, named[0]))
			{
				emitError($"{actor.Name}: {LintText.TraitKey(berserkable)} must need one condition, the one its berserk "
					+ $"warhead grants, but its RequiresCondition is {LintText.ExpressionText(gate)}.");
				return null;
			}

			var condition = named[0];
			var refusesEveryOrder = false;
			foreach (var rejects in actor.TraitInfos<RejectsOrdersInfo>())
			{
				var requires = rejects.RequiresCondition;
				if (requires != null && requires.Variables.Distinct().Count(v => v != condition) > MaxOtherConditions)
				{
					emitError($"{actor.Name}: {LintText.TraitKey(rejects)} names too many conditions to be checked: "
						+ $"{LintText.ExpressionText(requires)}.");
					continue;
				}

				if (rejects.Reject.Count == 0 && rejects.Except.Count == 0)
					refusesEveryOrder |= requires == null || ConditionImplication.HoldsWhile(requires, condition);
				else if (!ConditionImplication.FailsWhile(requires, condition))
					emitError($"{actor.Name}: {LintText.TraitKey(rejects)} names orders and may be enabled while "
						+ $"'{condition}' is granted, which lets them through; its RequiresCondition is "
						+ $"{LintText.ExpressionText(requires)}.");
			}

			if (!refusesEveryOrder)
				emitError($"{actor.Name}: nothing refuses every order while '{condition}' is granted; it needs a "
					+ "RejectsOrders without Reject or Except that is enabled then.");

			return condition;
		}
	}
}
