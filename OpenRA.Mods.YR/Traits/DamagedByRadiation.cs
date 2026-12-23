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

using OpenRA.GameRules;
using OpenRA.Mods.Common.Traits;
using OpenRA.Traits;

namespace OpenRA.Mods.YR.Traits
{
	[Desc("The unit is harmed by the radiation under it, as every unit that moves is in the original: each ApplicationDelay",
		"ticks of the game the RadiationLayer gives, it takes that radiation times LevelFactor percent as the damage",
		"modifier of Weapon, which the world fires at it, so that nobody gains by its death (docs/design/radiation.md).")]
	public class DamagedByRadiationInfo : ConditionalTraitInfo, Requires<HealthInfo>
	{
		[WeaponReference]
		[FieldLoader.Require]
		[Desc("The weapon that harms the unit, its damage scaled by the radiation: a TargetDamage warhead of Damage 100",
			"takes from the unit the hit points that the radiation gives, by its Versus.")]
		public readonly string Weapon = null;

		public WeaponInfo WeaponInfo { get; private set; }

		public override object Create(ActorInitializer init) { return new DamagedByRadiation(init.Self, this); }

		public override void RulesetLoaded(Ruleset rules, ActorInfo ai)
		{
			base.RulesetLoaded(rules, ai);
			if (!rules.Weapons.TryGetValue(Weapon.ToLowerInvariant(), out var weapon))
				throw new YamlException($"{ai.Name}: DamagedByRadiation names {Weapon}, which isn't a weapon.");

			if (!rules.Actors[SystemActors.World].HasTraitInfo<RadiationLayerInfo>())
				throw new YamlException($"{ai.Name}: DamagedByRadiation needs a RadiationLayer on the world.");

			WeaponInfo = weapon;
		}
	}

	public class DamagedByRadiation : ConditionalTrait<DamagedByRadiationInfo>, ITick
	{
		readonly RadiationLayer layer;

		public DamagedByRadiation(Actor self, DamagedByRadiationInfo info)
			: base(info)
		{
			layer = self.World.WorldActor.Trait<RadiationLayer>();
		}

		void ITick.Tick(Actor self)
		{
			// A unit in a transport, or out of the world, stands on no cell.
			if (IsTraitDisabled || !self.IsInWorld || self.World.WorldTick % layer.Info.ApplicationDelay != 0)
				return;

			var hitPoints = layer.LevelAt(self.Location) * layer.Info.LevelFactor / 100;
			if (hitPoints <= 0)
				return;

			var world = self.World;
			var target = Target.FromActor(self);
			Info.WeaponInfo.Impact(target, new WarheadArgs
			{
				Weapon = Info.WeaponInfo,
				SourceActor = world.WorldActor,
				WeaponTarget = target,
				DamageModifiers = new[] { hitPoints },
			});
		}
	}
}
