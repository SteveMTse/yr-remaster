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
using OpenRA.GameRules;
using OpenRA.Mods.Common;
using OpenRA.Mods.Common.Traits;
using OpenRA.Mods.Common.Warheads;
using OpenRA.Traits;

namespace OpenRA.Mods.YR.Warheads
{
	[Desc("Sends the actors in its spread berserk: grants each one the ExternalCondition named, for Damage in ticks, scaled",
		"by falloff, by Versus against its armour, by the firer's damage modifiers and by the actor's own, as damage is",
		"scaled: whatever keeps damage off an actor, such as the iron curtain, keeps the gas off. Never touches an actor of",
		"the firer's player, one without an ExternalCondition for the condition that takes the firer's grant, nor one that",
		"a time scaled to nothing would reach.")]
	public class BerserkWarhead : SpreadDamageWarhead
	{
		[FieldLoader.Require]
		[Desc("The condition to grant. The actor needs an ExternalCondition for it.")]
		public readonly string Condition = null;

		public override bool IsValidAgainst(Actor victim, Actor firedBy)
		{
			return victim.Owner != firedBy.Owner && GrantableCondition(victim, firedBy) != null
				&& base.IsValidAgainst(victim, firedBy);
		}

		protected override void InflictDamage(Actor victim, Actor firedBy, HitShape shape, WarheadArgs args)
		{
			var time = Util.ApplyPercentageModifiers(Damage, args.DamageModifiers.Append(DamageVersus(victim, shape, args)));

			// The actor's own modifiers and its owner's scale the time as Health scales damage.
			var damage = new Damage(time, DamageTypes);
			time = Util.ApplyPercentageModifiers(time, victim.TraitsImplementing<IDamageModifier>()
				.Concat(victim.Owner.PlayerActor.TraitsImplementing<IDamageModifier>())
				.Select(m => m.GetDamageModifier(firedBy, damage)));

			// The falloff's last steps scale to nothing, and a time of nothing would grant the condition for good.
			if (time > 0)
				GrantableCondition(victim, firedBy)?.GrantCondition(victim, firedBy, time);
		}

		ExternalCondition GrantableCondition(Actor victim, Actor firedBy)
		{
			foreach (var external in victim.TraitsImplementing<ExternalCondition>())
				if (external.Info.Condition == Condition && external.CanGrantCondition(firedBy))
					return external;

			return null;
		}
	}
}
