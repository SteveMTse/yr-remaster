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
using OpenRA.Activities;
using OpenRA.Mods.Cnc.Traits;
using OpenRA.Mods.Common.Activities;
using OpenRA.Mods.Common.Traits;
using OpenRA.Primitives;
using OpenRA.Traits;

namespace OpenRA.Mods.YR.Traits
{
	[Desc("The prism tower's attack, after the engine's AttackTesla: it charges, then fires, and while it charges each idle",
		"tower of its owner's within its support armament's range beams it support, one a tick, every one adding to the",
		"shot's damage (D-419).")]
	public sealed class AttackPrismTowerInfo : AttackBaseInfo
	{
		[Desc("How many charges this actor has to attack with, once charged.")]
		public readonly int MaxCharges = 1;

		[Desc("Reload time for all charges (in ticks).")]
		public readonly int ReloadDelay = 120;

		[Desc("Delay for initial charge attack (in ticks): the time in which supporters are taken on.")]
		public readonly int InitialChargeDelay = 22;

		[Desc("Delay between charge attacks (in ticks).")]
		public readonly int ChargeDelay = 3;

		[Desc("Sound to play when actor charges.")]
		public readonly string ChargeAudio = null;

		[Desc("The armament that beams support to a charging tower. Its weapon's range is how far a supporter may stand.",
			"Leave it out of Armaments, so that the tower never attacks with it.")]
		public readonly string SupportArmament = "support";

		[Desc("The percentage that each supporter adds to the supported shot's damage.")]
		public readonly int SupportModifier = 0;

		[Desc("The most supporters that one shot takes on.")]
		public readonly int MaxSupporters = 0;

		[Desc("Ticks after beaming support in which a tower can neither attack nor support again.")]
		public readonly int SupportDelay = 0;

		[Desc("The armament of Armaments that fires a supported shot, which may draw it differently, in the place of the",
			"others. A tower with none fires its other armaments, with the support's bonus.")]
		public readonly string SupportedArmament = null;

		public override object Create(ActorInitializer init) { return new AttackPrismTower(init.Self, this); }
	}

	public sealed class AttackPrismTower : AttackBase, ITick, INotifyAttack, IFirepowerModifier
	{
		readonly AttackPrismTowerInfo info;

		Armament supportArmament;

		// Both stay enabled, so that each reloads while the other fires: a disabled armament's reload never counts down.
		Armament[] unsupportedArmaments;
		Armament[] supportedArmaments;

		[Sync]
		int charges;

		[Sync]
		int timeToRecharge;

		// Whether the tower is taking on supporters for the shot it charges.
		bool charging;

		[Sync]
		int supporters;

		[Sync]
		int supportCooldown;

		public AttackPrismTower(Actor self, AttackPrismTowerInfo info)
			: base(self, info)
		{
			this.info = info;
			charges = info.MaxCharges;
		}

		protected override void Created(Actor self)
		{
			base.Created(self);
			foreach (var armament in self.TraitsImplementing<Armament>())
				if (armament.Info.Name == info.SupportArmament)
					supportArmament = armament;
		}

		protected override Func<IEnumerable<Armament>> InitializeGetArmaments(Actor self)
		{
			var all = base.InitializeGetArmaments(self)();
			unsupportedArmaments = all.Where(a => a.Info.Name != info.SupportedArmament).ToArray();
			supportedArmaments = all.Where(a => a.Info.Name == info.SupportedArmament).ToArray();
			return ArmamentsForShot;
		}

		// A supported shot whose armament still reloads goes out from the others, with the bonus all the same.
		IEnumerable<Armament> ArmamentsForShot()
		{
			if (supporters > 0 && supportedArmaments.Length > 0 && !supportedArmaments[0].IsReloading)
				return supportedArmaments;

			return unsupportedArmaments;
		}

		// The original's tower has one weapon and one rate of fire: a shot from either armament holds back both.
		bool AnyShotReloading()
		{
			foreach (var a in unsupportedArmaments)
				if (a.IsReloading)
					return true;

			foreach (var a in supportedArmaments)
				if (a.IsReloading)
					return true;

			return false;
		}

		/// <summary>Whether this tower may beam support now: it is working, reloaded, at rest, and not recovering.</summary>
		bool CanSupport(Actor self)
		{
			return supportArmament != null && self.IsInWorld && !self.IsDead && !IsTraitDisabled && !IsTraitPaused
				&& supportCooldown == 0 && charges == info.MaxCharges && !charging && self.IsIdle;
		}

		void ITick.Tick(Actor self)
		{
			if (--timeToRecharge <= 0)
				charges = info.MaxCharges;

			if (supportCooldown > 0)
				supportCooldown--;

			if (charging && supporters < info.MaxSupporters)
				TakeOnSupporter(self);
		}

		// One supporter a tick: the nearest that may, the earlier made of two as near, so that every machine takes the same.
		// The search reaches as far as this tower's own support range, which is every tower's of one kind.
		void TakeOnSupporter(Actor self)
		{
			AttackPrismTower best = null;
			Actor bestActor = null;
			var bestDistance = 0L;
			foreach (var other in self.World.FindActorsInCircle(self.CenterPosition, supportArmament?.MaxRange() ?? WDist.Zero))
			{
				if (other == self || other.Owner != self.Owner || !other.Info.HasTraitInfo<AttackPrismTowerInfo>())
					continue;

				var tower = other.TraitOrDefault<AttackPrismTower>();
				if (tower == null || !tower.CanSupport(other))
					continue;

				var distance = (other.CenterPosition - self.CenterPosition).LengthSquared;
				if (distance > tower.supportArmament.MaxRange().LengthSquared)
					continue;

				if (bestActor == null || distance < bestDistance || (distance == bestDistance && other.ActorID < bestActor.ActorID))
				{
					best = tower;
					bestActor = other;
					bestDistance = distance;
				}
			}

			// The bonus counts once the beam is fired, not before: a supporter that can't fire adds nothing.
			if (best != null && best.supportArmament.CheckFire(bestActor, null, Target.FromActor(self)))
			{
				best.supportCooldown = best.info.SupportDelay;
				supporters++;
			}
		}

		int IFirepowerModifier.GetFirepowerModifier()
		{
			return 100 + supporters * info.SupportModifier;
		}

		protected override bool CanAttack(Actor self, in Target target)
		{
			if (supportCooldown > 0 || !IsReachableTarget(target, true) || AnyShotReloading())
				return false;

			return base.CanAttack(self, target);
		}

		void INotifyAttack.Attacking(Actor self, in Target target, Armament a, Barrel barrel)
		{
			if (a == supportArmament)
				return;

			--charges;
			timeToRecharge = info.ReloadDelay;
		}

		void INotifyAttack.PreparingAttack(Actor self, in Target target, Armament a, Barrel barrel) { }

		void BeginCharge()
		{
			charging = true;
			supporters = 0;
		}

		void EndCharge()
		{
			charging = false;
			supporters = 0;
		}

		void Fire(Actor self, in Target target)
		{
			DoAttack(self, target);
			EndCharge();
		}

		public override Activity GetAttackActivity(
			Actor self, AttackSource source, in Target newTarget, bool allowMove, bool forceAttack, Color? targetLineColor = null)
		{
			return new ChargeAttack(this, newTarget, forceAttack, targetLineColor);
		}

		sealed class ChargeAttack : Activity, IActivityNotifyStanceChanged
		{
			readonly AttackPrismTower attack;
			readonly Target target;
			readonly bool forceAttack;
			readonly Color? targetLineColor;

			public ChargeAttack(AttackPrismTower attack, in Target target, bool forceAttack, Color? targetLineColor = null)
			{
				this.attack = attack;
				this.target = target;
				this.forceAttack = forceAttack;
				this.targetLineColor = targetLineColor;
			}

			public override bool Tick(Actor self)
			{
				if (IsCanceling || !attack.CanAttack(self, target))
				{
					attack.EndCharge();
					return true;
				}

				if (attack.charges == 0)
					return false;

				foreach (var notify in self.TraitsImplementing<INotifyTeslaCharging>())
					notify.Charging(self, target);

				if (!string.IsNullOrEmpty(attack.info.ChargeAudio))
					Game.Sound.Play(SoundType.World, attack.info.ChargeAudio, self.CenterPosition);

				attack.BeginCharge();
				QueueChild(new Wait(attack.info.InitialChargeDelay));
				QueueChild(new ChargeFire(attack, target));
				return false;
			}

			protected override void OnLastRun(Actor self)
			{
				attack.EndCharge();
			}

			void IActivityNotifyStanceChanged.StanceChanged(Actor self, AutoTarget autoTarget, UnitStance oldStance, UnitStance newStance)
			{
				// Cancel non-forced targets when switching to a more restrictive stance if they are no longer valid for auto-targeting
				if (newStance > oldStance || forceAttack)
					return;

				if (target.Type == TargetType.Actor)
				{
					var a = target.Actor;
					if (!autoTarget.HasValidTargetPriority(self, a.Owner, a.GetEnabledTargetTypes()))
						Cancel(self, true);
				}
				else if (target.Type == TargetType.FrozenActor)
				{
					var fa = target.FrozenActor;
					if (!autoTarget.HasValidTargetPriority(self, fa.Owner, fa.TargetTypes))
						Cancel(self, true);
				}
			}

			public override IEnumerable<TargetLineNode> TargetLineNodes(Actor self)
			{
				if (targetLineColor != null)
					yield return new TargetLineNode(target, targetLineColor.Value);
			}
		}

		sealed class ChargeFire : Activity
		{
			readonly AttackPrismTower attack;
			readonly Target target;

			public ChargeFire(AttackPrismTower attack, in Target target)
			{
				this.attack = attack;
				this.target = target;
			}

			public override bool Tick(Actor self)
			{
				if (IsCanceling || !attack.CanAttack(self, target))
					return true;

				if (attack.charges == 0)
					return true;

				attack.Fire(self, target);

				QueueChild(new Wait(attack.info.ChargeDelay));
				return false;
			}
		}
	}
}
