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

using System.Collections.Generic;
using System.Linq;
using OpenRA.Mods.Common.Traits;
using OpenRA.Mods.YR.Activities;
using OpenRA.Traits;

namespace OpenRA.Mods.YR.Traits
{
	[Desc("Puts the actor inside the actor its infest armaments attack, if that actor has the Infestable trait. The attack",
		"ends, and once the activity it was part of has finished, the actor leaves the world for its host, which deals the",
		"armament's weapon to itself at the weapon's rate until it lets the actor out or kills it. Inside, the actor can't",
		"be targeted. The infest armaments' weapons have no projectile, so they fire nothing themselves. The actor goes in",
		"only while the trait is enabled, and not while it is paused: one whose trait is paused as it would enter attacks",
		"its host again, and goes in once the trait is unpaused.")]
	public class InfestOnAttackInfo : PausableConditionalTraitInfo, Requires<ArmamentInfo>, Requires<IPositionableInfo>
	{
		[FieldLoader.Require]
		[Desc("The armaments whose attacks put the actor inside their target.")]
		public readonly HashSet<string> ArmamentNames = new();

		public override void RulesetLoaded(Ruleset rules, ActorInfo ai)
		{
			base.RulesetLoaded(rules, ai);
			ArmamentNamesCheck.Require(ai, ArmamentNames, nameof(ArmamentNames));

			// The host deals the weapon's warheads, so a projectile would hit the target a second time. The weapon is
			// looked up by name, since the armament may not have loaded its own yet.
			foreach (var armament in ai.TraitInfos<ArmamentInfo>())
				if (ArmamentNames.Contains(armament.Name)
					&& rules.Weapons.TryGetValue(armament.Weapon.ToLowerInvariant(), out var weapon) && weapon.Projectile != null)
					throw new YamlException($"{ai.Name} infests with {armament.Weapon}, which can't have a projectile.");
		}

		public override object Create(ActorInitializer init) { return new InfestOnAttack(this); }
	}

	public class InfestOnAttack : PausableConditionalTrait<InfestOnAttackInfo>, INotifyAttack, INotifyKilled, INotifyActorDisposing
	{
		AttackBase[] attacks;

		public InfestOnAttack(InfestOnAttackInfo info)
			: base(info) { }

		protected override void Created(Actor self)
		{
			base.Created(self);
			attacks = self.TraitsImplementing<AttackBase>().ToArray();
		}

		/// <summary>The actor this one is inside, or null while it is in the world.</summary>
		public Actor Host { get; private set; }

		/// <summary>Called by <see cref="Activities.Infest"/> once <paramref name="host"/> has taken the actor in.</summary>
		internal void EnteredHost(Actor host)
		{
			Host = host;
		}

		/// <summary>Called by the host's <see cref="Infestable"/> when it lets the actor out or kills it.</summary>
		internal void LeftHost()
		{
			Host = null;
		}

		void INotifyAttack.PreparingAttack(Actor self, in Target target, Armament a, Barrel barrel) { }

		void INotifyAttack.Attacking(Actor self, in Target target, Armament a, Barrel barrel)
		{
			if (IsTraitDisabled || IsTraitPaused || !Info.ArmamentNames.Contains(a.Info.Name)
				|| target.Type != TargetType.Actor || !target.Actor.Info.HasTraitInfo<InfestableInfo>())
				return;

			// A newer order given while the drone leaps has already cancelled the attack, though not the leap, which
			// can't be cancelled and attacks as it lands: the drone obeys that order rather than go in. Queueing Infest
			// would drop the order.
			if (self.CurrentActivity is { IsCanceling: true })
				return;

			// Cancelling the attack keeps the drone from leaping again; the leap itself can't be cancelled, and Infest
			// runs once it has finished. The orders queued after the attack go with it: a drone that goes in acts on
			// none until it comes out, and one the vehicle can't take, as one that has just boarded a transport or
			// changed hands can't, stands where it landed.
			self.QueueActivity(false, new Infest(target.Actor, a, attacks.First(attack => attack.Armaments.Contains(a)), this));
		}

		// A drone that dies tells its host at once, so that the host never hits with a dead drone later in the same
		// tick; one disposed of without dying, as a script may do, tells it as it is disposed of. The first call
		// forgets the host, so the second finds none.
		void INotifyKilled.Killed(Actor self, AttackInfo e)
		{
			TellHostItIsLost(self);
		}

		void INotifyActorDisposing.Disposing(Actor self)
		{
			TellHostItIsLost(self);
		}

		void TellHostItIsLost(Actor self)
		{
			var host = Host;
			if (host == null)
				return;

			Host = null;
			host.Trait<Infestable>().Lost(host, self);
		}
	}
}
