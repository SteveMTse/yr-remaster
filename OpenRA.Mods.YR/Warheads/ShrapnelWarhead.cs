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
using OpenRA.Mods.Common;
using OpenRA.Mods.Common.Traits;
using OpenRA.Mods.Common.Warheads;
using OpenRA.Primitives;
using OpenRA.Traits;

namespace OpenRA.Mods.YR.Warheads
{
	[Desc("Throws shots of another weapon from where this one hits, if an actor that the warhead is valid against and no building",
		"stands in that cell: one at each target within the other weapon's range, the nearest first, and the shots left over",
		"at random cells around. Neither what was just hit nor anything of the firer's player or an ally's is a target.")]
	public class ShrapnelWarhead : Warhead, IRulesetLoaded<WeaponInfo>
	{
		[WeaponReference]
		[FieldLoader.Require]
		[Desc("The weapon thrown.")]
		public readonly string Weapon = null;

		[FieldLoader.Require]
		[Desc("How many shots are thrown.")]
		public readonly int Count = 0;

		[Desc("How many cells away, along either axis of the map, a shot without a target may land.")]
		public readonly int Scatter = 2;

		[Desc("Target types of what has the engine's trait Building and is no building in the game, such as trees.")]
		public readonly BitSet<TargetableType> Scenery = default;

		public WeaponInfo WeaponInfo { get; private set; }

		void IRulesetLoaded<WeaponInfo>.RulesetLoaded(Ruleset rules, WeaponInfo info)
		{
			if (!rules.Weapons.TryGetValue(Weapon.ToLowerInvariant(), out var weapon))
				throw new YamlException($"{nameof(ShrapnelWarhead)}: there is no weapon {Weapon}");

			if (Count < 1)
				throw new YamlException($"{nameof(ShrapnelWarhead)}: Count must be at least 1");

			if (Scatter < 0)
				throw new YamlException($"{nameof(ShrapnelWarhead)}: Scatter must not be negative");

			if (weapon.Projectile == null)
				throw new YamlException($"{nameof(ShrapnelWarhead)}: {Weapon} has no projectile, so throwing it does nothing");

			WeaponInfo = weapon;
		}

		public override void DoImpact(in Target target, WarheadArgs args)
		{
			if (target.Type == TargetType.Invalid)
				return;

			var firedBy = args.SourceActor;
			var world = firedBy.World;
			var origin = target.CenterPosition;
			var cell = world.Map.CellContaining(origin);
			if (!world.Map.Contains(cell) || !BreaksUp(world.ActorMap.GetActorsAt(cell), firedBy))
				return;

			var thrown = 0;
			foreach (var victim in Targets(world, origin, firedBy).Take(Count))
			{
				Throw(Target.FromActor(victim), NearestPosition(victim, origin), origin, args);
				thrown++;
			}

			for (; thrown < Count; thrown++)
			{
				var random = world.SharedRandom;
				var landing = cell + new CVec(random.Next(-Scatter, Scatter + 1), random.Next(-Scatter, Scatter + 1));
				if (world.Map.Contains(landing))
					Throw(Target.FromCell(world, landing), world.Map.CenterOfCell(landing), origin, args);
			}
		}

		// What this shot killed is still in its cell: the dead leave the world at the end of the tick.
		bool BreaksUp(IEnumerable<Actor> inCell, Actor firedBy)
		{
			var hits = false;
			foreach (var actor in inCell)
			{
				if (actor.Info.HasTraitInfo<BuildingInfo>() && !Scenery.Overlaps(actor.GetAllTargetTypes()))
					return false;

				hits |= IsValidAgainst(actor, firedBy);
			}

			return hits;
		}

		// Two that are as near are taken in the order of their ids, which every machine of a game shares.
		IEnumerable<Actor> Targets(World world, WPos origin, Actor firedBy)
		{
			var range = WeaponInfo.Range.LengthSquared;
			return world.FindActorsOnCircle(origin, WeaponInfo.Range)
				.Where(a => !a.IsDead && a.IsInWorld
					&& !firedBy.Owner.IsAlliedWith(a.Owner)
					&& WeaponInfo.IsValidAgainst(a, firedBy)
					&& a.EnabledTargetablePositions.Any()
					&& !IsHit(a, origin))
				.Select(a => (Actor: a, Distance: (NearestPosition(a, origin) - origin).LengthSquared))
				.Where(t => t.Distance <= range)
				.OrderBy(t => t.Distance)
				.ThenBy(t => t.Actor.ActorID)
				.Select(t => t.Actor);
		}

		static bool IsHit(Actor actor, WPos origin)
		{
			return actor.EnabledTargetablePositions.OfType<HitShape>().Any(s => s.DistanceFromEdge(actor, origin).Length <= 0);
		}

		static WPos NearestPosition(Actor actor, WPos origin)
		{
			return actor.GetTargetablePositions().MinBy(p => (p - origin).LengthSquared);
		}

		void Throw(Target target, WPos aim, WPos origin, WarheadArgs args)
		{
			var world = args.SourceActor.World;
			var facing = (aim - origin).Yaw;
			var projectile = WeaponInfo.Projectile.Create(new ProjectileArgs
			{
				Weapon = WeaponInfo,
				Facing = facing,
				CurrentMuzzleFacing = () => facing,
				DamageModifiers = args.DamageModifiers,
				InaccuracyModifiers = Array.Empty<int>(),
				RangeModifiers = Array.Empty<int>(),
				Source = origin,
				CurrentSource = () => origin,
				SourceActor = args.SourceActor,
				PassiveTarget = aim,
				GuidedTarget = target
			});

			if (projectile != null)
				world.AddFrameEndTask(w => w.Add(projectile));

			if (WeaponInfo.Report != null && WeaponInfo.Report.Length > 0)
				Game.Sound.Play(SoundType.World, WeaponInfo.Report, world, origin);
		}
	}
}
