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
using OpenRA.Mods.Cnc.Traits;
using OpenRA.Mods.Common.Lint;
using OpenRA.Mods.Common.Traits;
using OpenRA.Mods.RA2.Traits;
using OpenRA.Mods.YR.Traits;
using OpenRA.Mods.YR.Warheads;
using OpenRA.Primitives;
using OpenRA.Traits;

namespace OpenRA.Mods.YR.Lint
{
	/// <summary>
	/// Checks that an actor a temporal beam can freeze does nothing while frozen: it stops moving, turning its
	/// turrets, firing, spinning a gattling up or down, taking a vehicle into a tank bunker, leaping, teleporting,
	/// going into a vehicle, deploying, transforming, exploding by itself, cloaking, taking units under its control
	/// and looking for a target while berserk, neither loads nor unloads, pays no drain, can't be sold, captured,
	/// charged, crushed, chronoshifted or taken under control, and is aimed at by nothing but a temporal weapon.
	/// Many of the traits concerned are an actor's own rather than a template's, so the rules must name the frozen
	/// condition actor by actor, and this finds a trait that doesn't.
	/// </summary>
	public class CheckFrozenActors : ILintRulesPass
	{
		// The engine keeps these infos' types to itself though the rules name them. A renamed one fails the lint
		// loudly rather than going unchecked.
		static readonly Type CrushableInfoType = EngineType(typeof(MobileInfo), "OpenRA.Mods.Common.Traits.CrushableInfo");
		static readonly Type PortableChronoInfoType =
			EngineType(typeof(ChronoshiftableInfo), "OpenRA.Mods.Cnc.Traits.PortableChronoInfo");

		void ILintRulesPass.Run(Action<string> emitError, Action<string> emitWarning, ModData modData, Ruleset rules)
		{
			Check(emitError, rules.Actors.Values, rules.Weapons.Values);
		}

		/// <summary>Reports each trait of <paramref name="actors"/> that would let a frozen one act.</summary>
		public static void Check(Action<string> emitError, IEnumerable<ActorInfo> actors,
			IEnumerable<WeaponInfo> weapons)
		{
			// A frozen actor may stay targetable only as types that temporal weapons aim at and no other weapon does.
			var temporalTargets = default(BitSet<TargetableType>);
			var otherTargets = default(BitSet<TargetableType>);
			foreach (var weapon in weapons)
			{
				if (weapon.Warheads.Any(w => w is TemporalWarhead))
					temporalTargets = temporalTargets.Union(weapon.ValidTargets);
				else
					otherTargets = otherTargets.Union(weapon.ValidTargets);
			}

			foreach (var actor in actors)
			{
				var erasable = actor.TraitInfoOrDefault<ErasableInfo>();
				if (erasable == null || string.IsNullOrEmpty(erasable.FrozenCondition))
					continue;

				var frozen = erasable.FrozenCondition;

				foreach (var pausable in actor.TraitInfos<AttackBaseInfo>())
					CheckPaused(emitError, actor, pausable, frozen);

				foreach (var pausable in actor.TraitInfos<TurretedInfo>())
					CheckPaused(emitError, actor, pausable, frozen);

				foreach (var pausable in actor.TraitInfos<MobileInfo>())
					CheckPaused(emitError, actor, pausable, frozen);

				foreach (var pausable in actor.TraitInfos<CloakInfo>())
					CheckPaused(emitError, actor, pausable, frozen);

				// A leap's landing attacks without checking that its attack is paused, so a leaper's armaments must pause
				// too. Another actor's paused attack stops its armaments.
				if (actor.HasTraitInfo<AttackLeapInfo>())
					foreach (var pausable in actor.TraitInfos<ArmamentInfo>())
						CheckPaused(emitError, actor, pausable, frozen);

				foreach (var pausable in actor.TraitInfos<InfestOnAttackInfo>())
					CheckPaused(emitError, actor, pausable, frozen);

				foreach (var pausable in actor.TraitInfos<TransformsInfo>())
					CheckPaused(emitError, actor, pausable, frozen);

				foreach (var pausable in actor.TraitInfos<GrantConditionOnDeployInfo>())
					CheckPaused(emitError, actor, pausable, frozen);

				foreach (var pausable in actor.TraitInfos<GrantTimedConditionOnDeployInfo>())
					CheckPaused(emitError, actor, pausable, frozen);

				foreach (var pausable in actor.TraitInfos<MindControllerInfo>())
					CheckPaused(emitError, actor, pausable, frozen);

				// The psychic dominator passes over a unit whose MindControllable is paused, as a controller does.
				foreach (var pausable in actor.TraitInfos<MindControllableInfo>())
					CheckPaused(emitError, actor, pausable, frozen);

				// A held grinder takes no one in: the units sent to it wait at its door.
				foreach (var pausable in actor.TraitInfos<GrinderInfo>())
					CheckPaused(emitError, actor, pausable, frozen);

				// A held gattling keeps its rate: it neither spins up nor slows down.
				foreach (var pausable in actor.TraitInfos<GattlingInfo>())
					CheckPaused(emitError, actor, pausable, frozen);

				// A held tank bunker takes no vehicle in; the one inside keeps its place.
				foreach (var pausable in actor.TraitInfos<TankBunkerInfo>())
					CheckPaused(emitError, actor, pausable, frozen);

				// A held berserk unit looks for no one to attack, though the time its gas grants runs on (D-120).
				foreach (var pausable in actor.TraitInfos<BerserkableInfo>())
					CheckPaused(emitError, actor, pausable, frozen);

				// A held slave miner makes, lets out and takes in no slaves and seeks no ore, and its dock takes no loads.
				foreach (var conditional in actor.TraitInfos<SlaveMinerParentInfo>())
					CheckDisabled(emitError, actor, conditional, frozen);

				foreach (var conditional in actor.TraitInfos<SlaveDockInfo>())
					CheckDisabled(emitError, actor, conditional, frozen);

				foreach (var conditional in actor.TraitInfos<CargoInfo>())
					CheckDisabled(emitError, actor, conditional, frozen);

				foreach (var conditional in actor.TraitInfos<PeriodicExplosionInfo>())
					CheckDisabled(emitError, actor, conditional, frozen);

				foreach (var conditional in actor.TraitInfos<SellableInfo>())
					CheckDisabled(emitError, actor, conditional, frozen);

				foreach (var conditional in actor.TraitInfos<CapturableInfo>())
					CheckDisabled(emitError, actor, conditional, frozen);

				foreach (var conditional in actor.TraitInfos<DemolishableInfo>())
					CheckDisabled(emitError, actor, conditional, frozen);

				foreach (var conditional in actor.TraitInfos<DrainableInfo>())
					CheckDisabled(emitError, actor, conditional, frozen);

				foreach (var conditional in actor.TraitInfos<ChronoshiftableInfo>())
					CheckDisabled(emitError, actor, conditional, frozen);

				foreach (var conditional in actor.TraitInfos<ConditionalTraitInfo>())
				{
					var type = conditional.GetType();
					if (type == CrushableInfoType)
						CheckDisabled(emitError, actor, conditional, frozen);
					else if (type == PortableChronoInfoType)
						CheckPaused(emitError, actor, (PausableConditionalTraitInfo)conditional, frozen);
				}

				foreach (var targetable in actor.TraitInfos<TargetableInfo>())
				{
					var temporalOnly = targetable.TargetTypes.IsSubsetOf(temporalTargets)
						&& !targetable.TargetTypes.Overlaps(otherTargets);
					if (!temporalOnly)
						CheckDisabled(emitError, actor, targetable, frozen);
				}
			}
		}

		static Type EngineType(Type sibling, string name)
		{
			return sibling.Assembly.GetType(name, throwOnError: true);
		}

		static void CheckPaused(Action<string> emitError, ActorInfo actor,
			PausableConditionalTraitInfo info, string frozen)
		{
			if (!ConditionImplication.HoldsWhile(info.PauseOnCondition, frozen))
				emitError($"{actor.Name}: {LintText.TraitKey(info)} must pause while {frozen}, "
					+ $"but its PauseOnCondition is {LintText.ExpressionText(info.PauseOnCondition)}.");
		}

		static void CheckDisabled(Action<string> emitError, ActorInfo actor, ConditionalTraitInfo info, string frozen)
		{
			if (!ConditionImplication.FailsWhile(info.RequiresCondition, frozen))
				emitError($"{actor.Name}: {LintText.TraitKey(info)} must be disabled while {frozen}, "
					+ $"but its RequiresCondition is {LintText.ExpressionText(info.RequiresCondition)}.");
		}
	}
}
