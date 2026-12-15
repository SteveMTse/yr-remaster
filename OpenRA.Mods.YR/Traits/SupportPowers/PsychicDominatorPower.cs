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
using OpenRA.GameRules;
using OpenRA.Mods.Common.Traits;
using OpenRA.Mods.YR.Effects;
using OpenRA.Traits;

namespace OpenRA.Mods.YR.Traits
{
	[Desc("The psychic dominator (D-059): plays an effect at the target, blasts the area once the effect has played a share of its",
		"length, and on the next tick takes for good every enemy unit on the ground within range that can be mind-controlled.")]
	public sealed class PsychicDominatorPowerInfo : SupportPowerInfo
	{
		[WeaponReference]
		[FieldLoader.Require]
		[Desc("The blast.")]
		public readonly string Weapon = null;

		[FieldLoader.Require]
		[Desc("How far from the target a unit may stand to be taken.")]
		public readonly WDist CaptureRange = WDist.Zero;

		[Desc("The share of the first effect's length, in percent, after which the blast fires: 0 fires at once and 100 as the",
			"effect ends.")]
		public readonly int FirePercentage = 100;

		[FieldLoader.Require]
		[Desc("The image of the two effects.")]
		public readonly string EffectImage = null;

		[SequenceReference(nameof(EffectImage))]
		[FieldLoader.Require]
		[Desc("The effect that plays at the target from the start.")]
		public readonly string FirstEffectSequence = null;

		[SequenceReference(nameof(EffectImage))]
		[FieldLoader.Require]
		[Desc("The effect that plays at the target from the take.")]
		public readonly string SecondEffectSequence = null;

		[PaletteReference]
		[Desc("The palette of the two effects.")]
		public readonly string EffectPalette = "effect";

		[Desc("The external condition granted for good to each unit taken. None if empty.")]
		public readonly string TakenCondition = null;

		public WeaponInfo WeaponInfo { get; private set; }

		public override object Create(ActorInitializer init) { return new PsychicDominatorPower(init.Self, this); }

		public override void RulesetLoaded(Ruleset rules, ActorInfo ai)
		{
			if (FirePercentage < 0 || FirePercentage > 100)
				throw new YamlException($"{ai.Name}: {nameof(FirePercentage)} must be from 0 to 100, not {FirePercentage}.");

			var weapon = Weapon.ToLowerInvariant();
			if (!rules.Weapons.TryGetValue(weapon, out var weaponInfo))
				throw new YamlException($"{ai.Name}: the weapons have no entry '{weapon}'.");

			WeaponInfo = weaponInfo;
			base.RulesetLoaded(rules, ai);
		}
	}

	public sealed class PsychicDominatorPower : SupportPower
	{
		readonly PsychicDominatorPowerInfo info;

		public PsychicDominatorPower(Actor self, PsychicDominatorPowerInfo info)
			: base(self, info)
		{
			this.info = info;
		}

		public override void Activate(Actor self, Order order, SupportPowerManager manager)
		{
			base.Activate(self, order, manager);

			var target = order.Target.CenterPosition;
			self.World.AddFrameEndTask(w =>
			{
				PlayLaunchSounds();
				w.Add(new PsychicDominatorEffect(self.Owner, info, w, target));
			});
		}

		/// <summary>
		/// The world tick at which the blast fires, counted from 1 for the first after the effect starts, for an effect
		/// <paramref name="effectLength"/> ticks long: the first tick by whose end the share <paramref name="firePercentage"/>
		/// of the effect has played, so its last tick at 100 percent, and the first at 0 percent or for an effect of no length.
		/// </summary>
		public static int FireTick(int effectLength, int firePercentage)
		{
			if (effectLength < 0)
				throw new ArgumentOutOfRangeException(nameof(effectLength), effectLength, "An effect lasts no ticks or more.");

			if (firePercentage < 0 || firePercentage > 100)
				throw new ArgumentOutOfRangeException(nameof(firePercentage), firePercentage, "A share is from 0 to 100 percent.");

			return Math.Max(1, (int)(((long)effectLength * firePercentage + 99) / 100));
		}
	}
}
