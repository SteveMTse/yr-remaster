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
using OpenRA.Mods.Common.Warheads;
using OpenRA.Mods.YR.Effects;
using OpenRA.Traits;

namespace OpenRA.Mods.YR.Warheads
{
	[Desc("Releases puffs of gas on the ground where it lands. Each puff lives Lifetime ticks and a random bonus of one to",
		"Lifetime more, up to MaxLifetime, moves on each tick by the wind and by a step of its own drawn when it starts,",
		"impacts its pulse weapon where it is on every PulseInterval-th tick of its life, and its expire weapon where its",
		"life ends. A puff has no owner: the world actor fires its weapons. One that drifts off the map ends there, without",
		"its expire weapon.")]
	public class SpawnGasWarhead : Warhead, IRulesetLoaded<WeaponInfo>
	{
		[Desc("Puffs released: at least 1.")]
		public readonly int Count = 1;

		[FieldLoader.Require]
		[Desc("Image of the puffs.")]
		public readonly string Image = null;

		[SequenceReference(nameof(Image))]
		[Desc("Sequence a puff loops.")]
		public readonly string Sequence = "idle";

		[PaletteReference]
		[Desc("Palette of the puffs.")]
		public readonly string Palette = "effect";

		[Desc("Ticks a puff lives before its random bonus: at least 1.")]
		public readonly int Lifetime = 1;

		[Desc("Most ticks a puff lives, its bonus included, as a particle that ends on its last frame does. 0 for no limit.")]
		public readonly int MaxLifetime = 0;

		[Desc("Ticks between a puff's pulses, the first that many after it starts: at least 1.")]
		public readonly int PulseInterval = 1;

		[WeaponReference]
		[FieldLoader.Require]
		[Desc("Weapon a puff impacts where it is on each pulse.")]
		public readonly string PulseWeapon = null;

		[WeaponReference]
		[Desc("Weapon a puff impacts where its life ends, if any.")]
		public readonly string ExpireWeapon = null;

		[Desc("Distance and direction a puff moves with the wind on each tick.")]
		public readonly WVec Wind = WVec.Zero;

		[Desc("Longest distance a puff moves on its own on each tick, in a direction drawn when it starts.")]
		public readonly WDist Drift = WDist.Zero;

		public WeaponInfo PulseWeaponInfo { get; private set; }
		public WeaponInfo ExpireWeaponInfo { get; private set; }

		void IRulesetLoaded<WeaponInfo>.RulesetLoaded(Ruleset rules, WeaponInfo info)
		{
			CheckAtLeast(nameof(Count), Count, 1);
			CheckAtLeast(nameof(Lifetime), Lifetime, 1);
			CheckAtLeast(nameof(MaxLifetime), MaxLifetime, 0);
			CheckAtLeast(nameof(PulseInterval), PulseInterval, 1);
			CheckAtLeast(nameof(Drift), Drift.Length, 0);

			PulseWeaponInfo = FindWeapon(rules, nameof(PulseWeapon), PulseWeapon);
			if (ExpireWeapon != null)
				ExpireWeaponInfo = FindWeapon(rules, nameof(ExpireWeapon), ExpireWeapon);
		}

		static void CheckAtLeast(string field, int value, int least)
		{
			if (value < least)
				throw new YamlException($"{nameof(SpawnGasWarhead)}: {field} must be at least {least}, but was {value}.");
		}

		static WeaponInfo FindWeapon(Ruleset rules, string field, string name)
		{
			if (!rules.Weapons.TryGetValue(name.ToLowerInvariant(), out var weapon))
				throw new YamlException($"{nameof(SpawnGasWarhead)}: {field} names {name}, which isn't a weapon.");

			return weapon;
		}

		/// <summary>
		/// Ticks a puff lives: <paramref name="lifetime"/> and the <paramref name="bonus"/> drawn for it, but no more than
		/// <paramref name="maxLifetime"/>, unless that is 0, which sets no limit.
		/// </summary>
		public static int PuffLife(int lifetime, int bonus, int maxLifetime)
		{
			var life = lifetime + bonus;
			return maxLifetime > 0 ? Math.Min(life, maxLifetime) : life;
		}

		/// <summary>
		/// The step a puff moves on each tick: the <paramref name="wind"/>'s, and a drift of <paramref name="length"/>
		/// along the ground, toward the yaw <paramref name="facing"/>.
		/// </summary>
		public static WVec PuffStep(WVec wind, int length, int facing)
		{
			return wind + new WVec(0, -length, 0).Rotate(WRot.FromYaw(new WAngle(facing)));
		}

		public override void DoImpact(in Target target, WarheadArgs args)
		{
			if (target.Type == TargetType.Invalid)
				return;

			var world = args.SourceActor.World;
			var position = target.CenterPosition;
			var ground = position - new WVec(WDist.Zero, WDist.Zero, world.Map.DistanceAboveTerrain(position));

			for (var i = 0; i < Count; i++)
			{
				var length = world.SharedRandom.Next(0, Drift.Length + 1);
				var direction = world.SharedRandom.Next(1024);
				var bonus = world.SharedRandom.Next(1, Lifetime + 1);
				var step = PuffStep(Wind, length, direction);
				var life = PuffLife(Lifetime, bonus, MaxLifetime);
				world.AddFrameEndTask(w => w.Add(new GasPuff(w, this, ground, step, life)));
			}
		}
	}
}
