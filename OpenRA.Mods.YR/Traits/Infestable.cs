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
using OpenRA.Effects;
using OpenRA.GameRules;
using OpenRA.Mods.Cnc.Traits;
using OpenRA.Mods.Common;
using OpenRA.Mods.Common.Traits;
using OpenRA.Traits;

namespace OpenRA.Mods.YR.Traits
{
	[Desc("Takes in one actor with the InfestOnAttack trait, and deals that actor's infest weapon to itself, with it as the",
		"source and its firepower, every reload delay of the weapon, modified by its reload modifiers. Everything waits",
		"while this actor is out of the world. When this actor dies of that damage, the infesting actor comes out on its",
		"cell, or the nearest free cell next to it, or dies if there is none; when it dies of anything else, the infesting",
		"actor dies with it. Repair by another actor kills the infesting actor, and once the two are no longer enemies,",
		"it comes out next to this actor.")]
	public class InfestableInfo : TraitInfo, Requires<IHealthInfo>, Requires<EdibleByLeapInfo>
	{
		[GrantedConditionReference]
		[Desc("The condition to grant while an actor is inside.")]
		public readonly string InfestedCondition = null;

		public override object Create(ActorInitializer init) { return new Infestable(this); }
	}

	public class Infestable : ITick, ISync, INotifyKilled, INotifyActorDisposing, INotifyDamage
	{
		public readonly InfestableInfo Info;

		// The infester inside, null while there is none, and what of it the hits need.
		[Sync]
		Actor inside;

		[Sync]
		int ticksToHit;

		InfestOnAttack insideInfestOnAttack;
		WeaponInfo weapon;
		IFirepowerModifier[] firepowerModifiers;
		IReloadModifier[] reloadModifiers;
		int infestedToken = Actor.InvalidConditionToken;

		public Infestable(InfestableInfo info)
		{
			Info = info;
		}

		/// <summary>Whether <paramref name="self"/> can take <paramref name="infester"/> in now.</summary>
		public bool CanTake(Actor self, Actor infester)
		{
			return inside == null && !self.IsDead && self.IsInWorld
				&& infester.Owner.RelationshipWith(self.Owner) == PlayerRelationship.Enemy;
		}

		/// <summary>
		/// Takes <paramref name="infester"/>, already out of the world, inside, to deal <paramref name="armament"/>'s
		/// weapon from there.
		/// </summary>
		public void Take(Actor self, Actor infester, Armament armament)
		{
			if (inside != null)
				throw new InvalidOperationException($"{self} already holds {inside}, so it can't take {infester} in.");

			inside = infester;
			insideInfestOnAttack = infester.Trait<InfestOnAttack>();
			weapon = armament.Weapon;
			firepowerModifiers = infester.TraitsImplementing<IFirepowerModifier>().ToArray();
			reloadModifiers = infester.TraitsImplementing<IReloadModifier>().ToArray();
			ticksToHit = Reload();
			infestedToken = self.GrantCondition(Info.InfestedCondition);
		}

		/// <summary>Forgets <paramref name="infester"/>, which died or was disposed of inside.</summary>
		public void Lost(Actor self, Actor infester)
		{
			if (infester == inside)
				Forget(self);
		}

		void ITick.Tick(Actor self)
		{
			// The engine ticks the traits of an actor out of the world, in a transport, and all of this waits for it to be
			// back: the infester can neither hit it nor come out of it there.
			if (inside == null || !self.IsInWorld)
				return;

			// One of the two changed hands, and they are no longer enemies.
			if (inside.Owner.RelationshipWith(self.Owner) != PlayerRelationship.Enemy)
			{
				var infester = inside;
				var cell = self.Location;
				Forget(self);

				// This actor stands on its own cell, so the infester comes out next to it.
				self.World.AddFrameEndTask(w => LetOut(w, infester, cell, false, self));
				return;
			}

			if (--ticksToHit > 0)
				return;

			ticksToHit = Reload();

			// The hit may kill this actor, which forgets the infester, so nothing may follow it.
			var target = Target.FromActor(self);
			weapon.Impact(target, new WarheadArgs
			{
				Weapon = weapon,
				DamageModifiers = firepowerModifiers.Select(m => m.GetFirepowerModifier()).ToArray(),
				Source = self.CenterPosition,
				SourceActor = inside,
				WeaponTarget = target,
				ImpactPosition = self.CenterPosition,
			});
		}

		void INotifyKilled.Killed(Actor self, AttackInfo e)
		{
			if (inside == null)
				return;

			var infester = inside;
			Forget(self);

			if (e.Attacker != infester)
			{
				infester.Kill(e.Attacker, e.Damage.DamageTypes);
				return;
			}

			// Its own damage killed this actor, so it comes out, but only on the next tick: this actor leaves the world
			// in a frame-end task, which queues the one that places its husk, if any, so only once all of this tick's
			// have run is it known whether the cell is free.
			var cell = self.Location;
			self.World.AddFrameEndTask(w => w.Add(new DelayedAction(1, () => LetOut(w, infester, cell, true, infester))));
		}

		void INotifyActorDisposing.Disposing(Actor self)
		{
			if (inside == null)
				return;

			var infester = inside;
			Forget(self);
			infester.Dispose();
		}

		void INotifyDamage.Damaged(Actor self, AttackInfo e)
		{
			// A repair by anyone else, such as a repair depot's, kills the infester; this actor's own healing, such as an
			// elite's, doesn't.
			if (inside == null || e.Damage.Value >= 0 || e.Attacker == null || e.Attacker == self || e.Attacker == inside)
				return;

			var infester = inside;
			Forget(self);
			infester.Kill(e.Attacker, e.Damage.DamageTypes);
		}

		int Reload()
		{
			return Util.ApplyPercentageModifiers(weapon.ReloadDelay, reloadModifiers.Select(m => m.GetReloadModifier()));
		}

		void Forget(Actor self)
		{
			if (infestedToken != Actor.InvalidConditionToken)
				infestedToken = self.RevokeCondition(infestedToken);

			insideInfestOnAttack.LeftHost();
			inside = null;
			insideInfestOnAttack = null;
			weapon = null;
			firepowerModifiers = null;
			reloadModifiers = null;
		}

		// Puts the infester back in the world, on the cell given if it may be tried and is free, else on the nearest free
		// cell next to it; with none free, the infester dies, killed by attacker.
		static void LetOut(World world, Actor infester, CPos cell, bool tryCell, Actor attacker)
		{
			if (infester.IsDead)
				return;

			var positionable = infester.Trait<IPositionable>();
			var free = FreeCell(world, positionable, cell, tryCell);
			if (free == null)
			{
				infester.Kill(attacker);
				return;
			}

			positionable.SetPosition(infester, free.Value);
			world.Add(infester);
		}

		static CPos? FreeCell(World world, IPositionable positionable, CPos cell, bool tryCell)
		{
			if (tryCell && positionable.CanEnterCell(cell))
				return cell;

			foreach (var neighbour in world.Map.FindTilesInAnnulus(cell, 1, 1))
				if (positionable.CanEnterCell(neighbour))
					return neighbour;

			return null;
		}
	}
}
