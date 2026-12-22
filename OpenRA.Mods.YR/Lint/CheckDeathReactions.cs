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
using OpenRA.Mods.Common.Traits.Render;
using OpenRA.Mods.Common.Warheads;
using OpenRA.Mods.YR.Traits;

namespace OpenRA.Mods.YR.Lint
{
	/// <summary>
	/// Checks that a soldier whom a weapon kills leaves something to see: a death animation, another actor in its place, a
	/// mutation or a blast. The engine draws nothing for damage types of which none of a soldier's traits names one, so it
	/// would vanish.
	/// </summary>
	public class CheckDeathReactions : ILintRulesPass
	{
		void ILintRulesPass.Run(Action<string> emitError, Action<string> emitWarning, ModData modData, Ruleset rules)
		{
			Check(emitError, rules.Actors.Values, rules.Weapons.Values);
		}

		/// <summary>
		/// Reports each soldier among <paramref name="actors"/> that shows nothing for the damage types of a warhead of
		/// <paramref name="weapons"/> that does harm, once for each soldier and set of types. A soldier is an actor with a
		/// <c>WithDeathAnimation</c>, and its traits are taken whatever their conditions. The report names those of the types
		/// that some soldier shows a death for, or all of them if there are none. A warhead without damage types is passed
		/// over, though only a <c>FallbackSequence</c> would show such a death: the mod's are those that send a unit berserk,
		/// that lift or hit a vehicle or a building, and that launch an aircraft, none of which kills a soldier.
		/// </summary>
		public static void Check(Action<string> emitError, IEnumerable<ActorInfo> actors, IEnumerable<WeaponInfo> weapons)
		{
			var soldiers = actors.Where(a => a.HasTraitInfo<WithDeathAnimationInfo>())
				.Select(a => (a.Name, ShowsAll: ShowsAnyDeath(a), Shown: ShownDeaths(a).ToHashSet())).ToArray();

			var deathTypes = soldiers.SelectMany(s => s.Shown).ToHashSet();
			var causes = weapons.SelectMany(w => w.Warheads).OfType<DamageWarhead>()
				.Where(w => w.Damage > 0 && !w.DamageTypes.IsEmpty).Select(w => Cause(w.DamageTypes, deathTypes))
				.GroupBy(c => string.Join(", ", c)).OrderBy(g => g.Key, StringComparer.Ordinal).ToArray();

			foreach (var (name, showsAll, shown) in soldiers)
				foreach (var cause in causes)
					if (!showsAll && !shown.Overlaps(cause.First()))
						emitError($"Actor type `{name}` vanishes as it dies by {cause.Key}: none of its traits shows a death for that.");
		}

		// The death types among a warhead's damage types, or all of them if none is one.
		static string[] Cause(IEnumerable<string> damageTypes, HashSet<string> deathTypes)
		{
			var types = damageTypes.OrderBy(t => t, StringComparer.Ordinal).ToArray();
			var deaths = types.Where(deathTypes.Contains).ToArray();
			return deaths.Length > 0 ? deaths : types;
		}

		static bool ShowsAnyDeath(ActorInfo actor)
		{
			return actor.TraitInfos<WithDeathAnimationInfo>().Any(d => !d.UseDeathTypeSuffix)
				|| actor.TraitInfos<SpawnActorOnDeathInfo>().Any(s => s.DeathType == null)
				|| actor.TraitInfos<FireWarheadsOnDeathInfo>().Any(f => f.DeathTypes.IsEmpty);
		}

		static IEnumerable<string> ShownDeaths(ActorInfo actor)
		{
			return actor.TraitInfos<WithDeathAnimationInfo>().SelectMany(d => d.DeathTypes.Keys)
				.Concat(actor.TraitInfos<SpawnActorOnDeathInfo>().Where(s => s.DeathType != null).Select(s => s.DeathType))
				.Concat(actor.TraitInfos<MutatesOnDeathInfo>().SelectMany(m => m.DeathTypes))
				.Concat(actor.TraitInfos<FireWarheadsOnDeathInfo>().SelectMany(f => f.DeathTypes));
		}
	}
}
