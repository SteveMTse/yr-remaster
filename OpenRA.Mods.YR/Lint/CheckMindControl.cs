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
using OpenRA.Mods.RA2.Traits;
using OpenRA.Support;

namespace OpenRA.Mods.YR.Lint
{
	/// <summary>
	/// Checks that the rules of mind control hold together (D-056): a controller's armaments exist, a controller that
	/// refuses a new unit when full stops firing then, and every actor a control weapon can aim at can be controlled,
	/// which upstream's controller otherwise finds out by throwing in a game.
	/// </summary>
	public class CheckMindControl : ILintRulesPass
	{
		// The gate check tries every combination of an armament's other conditions, so it gives up past this many.
		const int MaxOtherConditions = 16;

		void ILintRulesPass.Run(Action<string> emitError, Action<string> emitWarning, ModData modData, Ruleset rules)
		{
			Check(emitError, rules.Actors.Values, rules.Weapons);
		}

		/// <summary>
		/// Reports each of these among <paramref name="actors"/>, naming the actor and what is at fault:
		/// <list type="bullet">
		/// <item>a <c>MindController</c> whose <c>ArmamentNames</c> names an armament its actor doesn't have;</item>
		/// <item>a <c>MindController</c> with a positive <c>Capacity</c> that doesn't discard its oldest unit and names
		/// no <c>ControllingCondition</c>, once, as nothing could stop its armaments firing while it is full;</item>
		/// <item>such a <c>MindController</c> that names one, one of whose named armaments can fire, by its
		/// <c>RequiresCondition</c>, while its <c>ControllingCondition</c> numbers <c>Capacity</c>, whatever the other
		/// conditions it names, or can't fire at all while it numbers fewer; each other condition is taken as absent
		/// or granted once;</item>
		/// <item>an actor without <c>MindControllable</c> that a control weapon can aim at.</item>
		/// </list>
		/// A control weapon is the weapon of an armament that a <c>MindController</c> names, found in
		/// <paramref name="weapons"/> under its name in lower case, as the engine finds it; one that isn't there is
		/// left to the engine's own checks. It can aim at an actor if one of the actor's <c>Targetable</c> traits,
		/// whatever conditions that trait requires, has a type in its <c>ValidTargets</c> and none in its
		/// <c>InvalidTargets</c>.
		/// </summary>
		public static void Check(Action<string> emitError, IEnumerable<ActorInfo> actors,
			IReadOnlyDictionary<string, WeaponInfo> weapons)
		{
			var all = actors.ToList();
			var controlWeapons = new HashSet<WeaponInfo>();
			foreach (var actor in all)
			{
				var controller = actor.TraitInfoOrDefault<MindControllerInfo>();
				if (controller == null)
					continue;

				var armaments = actor.TraitInfos<ArmamentInfo>().ToList();
				foreach (var name in controller.ArmamentNames.OrderBy(n => n, StringComparer.Ordinal))
					if (!armaments.Any(a => a.Name == name))
						emitError($"{actor.Name}: {LintText.TraitKey(controller)} names the armament '{name}', "
							+ "which the actor doesn't have.");

				// One that lets its oldest unit go to take another never refuses a unit, and one with no limit never fills.
				var refuses = controller.Capacity > 0 && !controller.DiscardOldest;
				var counts = !string.IsNullOrEmpty(controller.ControllingCondition);
				if (refuses && !counts)
					emitError($"{actor.Name}: {LintText.TraitKey(controller)} takes no unit once full, but names no "
						+ "ControllingCondition by which its armaments could stop firing then.");

				// Ranks give an actor several armaments of one name, and the controller fires through each of them.
				foreach (var armament in armaments.Where(a => controller.ArmamentNames.Contains(a.Name)))
				{
					if (weapons.TryGetValue(armament.Weapon.ToLowerInvariant(), out var weapon))
						controlWeapons.Add(weapon);

					if (refuses && counts)
						CheckGate(emitError, actor, controller, armament);
				}
			}

			foreach (var actor in all)
			{
				if (actor.HasTraitInfo<MindControllableInfo>())
					continue;

				var exposed = actor.TraitInfos<TargetableInfo>()
					.FirstOrDefault(t => controlWeapons.Any(w => w.IsValidTarget(t.TargetTypes)));
				if (exposed != null)
					emitError($"{actor.Name}: a control weapon can aim at it through {LintText.TraitKey(exposed)}, "
						+ "but it has no MindControllable.");
			}
		}

		static void CheckGate(Action<string> emitError, ActorInfo actor, MindControllerInfo controller,
			ArmamentInfo armament)
		{
			var requires = armament.RequiresCondition;
			var condition = controller.ControllingCondition;
			var capacity = controller.Capacity;
			var where = $"{actor.Name}: {LintText.TraitKey(armament)}";
			var others = requires?.Variables.Distinct().Where(v => v != condition).ToList() ?? new List<string>();
			if (others.Count > MaxOtherConditions)
			{
				emitError($"{where} names too many conditions for its gate to be checked: "
					+ $"{LintText.ExpressionText(requires)}.");
				return;
			}

			if (CanFire(requires, condition, capacity, others))
			{
				emitError($"{where} can fire while {condition} numbers {capacity}, when its controller takes no other "
					+ $"unit; its RequiresCondition is {LintText.ExpressionText(requires)}.");
				return;
			}

			for (var count = 0; count < capacity; count++)
			{
				if (!CanFire(requires, condition, count, others))
				{
					emitError($"{where} can't fire while {condition} numbers {count}, below its controller's capacity of "
						+ $"{capacity}; its RequiresCondition is {LintText.ExpressionText(requires)}.");
					return;
				}
			}
		}

		// True if some combination of the other conditions lets the armament fire while the controlling condition
		// numbers count. No RequiresCondition means always enabled.
		static bool CanFire(BooleanExpression requires, string condition, int count, List<string> others)
		{
			if (requires == null)
				return true;

			var symbols = new Dictionary<string, int> { [condition] = count };
			var combinations = 1 << others.Count;
			for (var combination = 0; combination < combinations; combination++)
			{
				for (var i = 0; i < others.Count; i++)
					symbols[others[i]] = (combination >> i) & 1;

				if (requires.Evaluate(symbols))
					return true;
			}

			return false;
		}
	}
}
