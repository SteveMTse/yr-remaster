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
using System.Linq;
using OpenRA.Mods.Common.Traits;
using OpenRA.Primitives;
using OpenRA.Traits;

namespace OpenRA.Mods.YR.Traits
{
	[Desc("Adds a target type named after the actor's armor to those it has, so that a weapon can refuse the armor.",
		"Attach this to every actor with Armor: the rules import names in a weapon's InvalidTargets each armor that",
		"the weapon can't harm, and a unit then takes its other weapon, or none.")]
	public class TargetableByArmorInfo : TraitInfo, ITargetableInfo, IRulesetLoaded
	{
		[Desc("What the armor's name follows in the target type's.")]
		public readonly string Prefix = "Armor.";

		BitSet<TargetableType> targetTypes;

		public BitSet<TargetableType> GetTargetTypes() { return targetTypes; }

		public override object Create(ActorInitializer init) { return new TargetableByArmor(this); }

		void IRulesetLoaded<ActorInfo>.RulesetLoaded(Ruleset rules, ActorInfo info)
		{
			var armors = info.TraitInfos<ArmorInfo>().Where(a => a.Type != null).Select(a => a.Type).ToList();
			if (armors.Count > 1)
				throw new YamlException($"{info.Name}: {nameof(TargetableByArmor)} knows one armor only, but it has {armors.Count}.");

			if (armors.Count == 1)
				targetTypes = new BitSet<TargetableType>(Prefix + armors[0]);
		}
	}

	public class TargetableByArmor : ITargetable, INotifyCreated
	{
		readonly TargetableByArmorInfo info;
		ITargetable[] others = Array.Empty<ITargetable>();

		public TargetableByArmor(TargetableByArmorInfo info)
		{
			this.info = info;
		}

		void INotifyCreated.Created(Actor self)
		{
			others = self.TraitsImplementing<ITargetable>().Where(t => t != this).ToArray();
		}

		/// <summary>
		/// The armor's type while one of the actor's other targetables is on, and none otherwise: the engine takes an actor
		/// without a target type for one that nothing can aim at.
		/// </summary>
		public static BitSet<TargetableType> TypesBeside(ITargetable[] others, BitSet<TargetableType> armorType)
		{
			foreach (var other in others)
				if (other.IsTraitEnabled())
					return armorType;

			return default;
		}

		BitSet<TargetableType> ITargetable.TargetTypes => TypesBeside(others, info.GetTargetTypes());

		// The armor alone lets no one aim at the actor, by an order or by force.
		bool ITargetable.TargetableBy(Actor self, Actor byActor) { return false; }
		bool ITargetable.RequiresForceFire => true;
	}
}
