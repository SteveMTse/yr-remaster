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
using OpenRA.Mods.Cnc.Traits;
using OpenRA.Mods.Common.Lint;
using OpenRA.Mods.Common.Traits;
using OpenRA.Mods.YR.Traits;

namespace OpenRA.Mods.YR.Lint
{
	/// <summary>
	/// Checks that a vehicle a tractor beam can lift moves only as the beam moves it, and that nothing goes in or out
	/// of it in the air: whenever its <c>Tractable</c>'s lifted condition is granted, whatever else is, its
	/// <c>Mobile</c> and its <c>AttackLeap</c> pause, and its <c>Cargo</c>, <c>SlaveMinerParent</c> and
	/// <c>SlaveDock</c> are off. Several vehicles set their own conditions on these, so the rules must name the lifted
	/// condition actor by actor, and this finds one that doesn't.
	/// </summary>
	public class CheckTractableActors : ILintRulesPass
	{
		void ILintRulesPass.Run(Action<string> emitError, Action<string> emitWarning, ModData modData, Ruleset rules)
		{
			Check(emitError, rules.Actors.Values);
		}

		/// <summary>
		/// Reports each <c>Mobile</c> or <c>AttackLeap</c> of an actor among <paramref name="actors"/> that doesn't
		/// pause while a <c>Tractable</c> of the actor has its lifted condition granted, and each <c>Cargo</c>,
		/// <c>SlaveMinerParent</c> or <c>SlaveDock</c> that isn't off then. An empty lifted condition is left alone.
		/// </summary>
		public static void Check(Action<string> emitError, IEnumerable<ActorInfo> actors)
		{
			foreach (var actor in actors)
			{
				foreach (var tractable in actor.TraitInfos<TractableInfo>())
				{
					if (string.IsNullOrEmpty(tractable.LiftedCondition))
						continue;

					foreach (var mobile in actor.TraitInfos<MobileInfo>())
						CheckPaused(emitError, actor, mobile, tractable);

					foreach (var leap in actor.TraitInfos<AttackLeapInfo>())
						CheckPaused(emitError, actor, leap, tractable);

					foreach (var cargo in actor.TraitInfos<CargoInfo>())
						CheckOff(emitError, actor, cargo, tractable);

					foreach (var slaveMiner in actor.TraitInfos<SlaveMinerParentInfo>())
						CheckOff(emitError, actor, slaveMiner, tractable);

					foreach (var slaveDock in actor.TraitInfos<SlaveDockInfo>())
						CheckOff(emitError, actor, slaveDock, tractable);
				}
			}
		}

		static void CheckPaused(Action<string> emitError, ActorInfo actor, PausableConditionalTraitInfo pausable,
			TractableInfo tractable)
		{
			if (ConditionImplication.HoldsWhile(pausable.PauseOnCondition, tractable.LiftedCondition))
				return;

			emitError($"{actor.Name}'s {LintText.TraitKey(pausable)} must pause while its "
				+ $"{LintText.TraitKey(tractable)}'s LiftedCondition, {tractable.LiftedCondition}, is granted, so that "
				+ $"only the beam moves it, but pauses on {LintText.ExpressionText(pausable.PauseOnCondition)}.");
		}

		static void CheckOff(Action<string> emitError, ActorInfo actor, ConditionalTraitInfo conditional,
			TractableInfo tractable)
		{
			if (ConditionImplication.FailsWhile(conditional.RequiresCondition, tractable.LiftedCondition))
				return;

			emitError($"{actor.Name}'s {LintText.TraitKey(conditional)} must be off while its "
				+ $"{LintText.TraitKey(tractable)}'s LiftedCondition, {tractable.LiftedCondition}, is granted, so that "
				+ "nothing goes in or out of it in the air, but its RequiresCondition is "
				+ $"{LintText.ExpressionText(conditional.RequiresCondition)}.");
		}
	}
}
