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

using OpenRA.Activities;
using OpenRA.Mods.Cnc.Traits;
using OpenRA.Mods.Common.Traits;
using OpenRA.Mods.YR.Traits;
using OpenRA.Traits;

namespace OpenRA.Mods.YR.Activities
{
	/// <summary>
	/// Takes an actor with <see cref="Traits.InfestOnAttack"/> out of the world and into the host its armament attacked,
	/// at the end of the tick, if the host is still alive, in the world and free to take it, and the trait isn't
	/// disabled. Queued after the attack, so that the attack's last move has finished first: the engine resumes the
	/// activities of an actor that comes back into the world. An actor that a beam holds by then is given its attack on
	/// the host back, which waits for the hold to end (D-051).
	/// </summary>
	public class Infest : Activity
	{
		readonly Actor host;
		readonly Armament armament;
		readonly AttackBase attack;
		readonly InfestOnAttack infester;
		readonly EdibleByLeap edible;

		// Set once the end of a tick has decided the actor's entry: it went in, or stays where it landed.
		bool settled;

		// Set at the end of a tick in which a hold kept the actor out, for the next tick to give it its attack back.
		bool held;

		public Infest(Actor host, Armament armament, AttackBase attack, InfestOnAttack infester)
		{
			this.host = host;
			this.armament = armament;
			this.attack = attack;
			this.infester = infester;
			edible = host.Trait<EdibleByLeap>();
		}

		public override bool Tick(Actor self)
		{
			if (IsCanceling || settled)
				return true;

			if (held)
			{
				// It attacks the host again once let go, as an actor held before its attack hit does: it leaps where it
				// stands if the host is still there, or after the host if it has driven off, and goes in as it lands.
				settled = true;
				QueueChild(attack.GetAttackActivity(self, AttackSource.Default, Target.FromActor(host), true, false,
					attack.Info.TargetLineColor));
				return false;
			}

			// The leap gave up its claim on the host as it ended, earlier in this actor's turn, so no other actor can
			// have claimed it since. Holding it again until the drone is inside keeps a second drone from leaping at a
			// host this one is about to enter (D-050); inside, the host's own rules keep the others out.
			edible.GetLeapAtBy(self);

			self.World.AddFrameEndTask(w =>
			{
				edible.ReleaseLeapBy(self);

				// The drone or the vehicle may have died since the attack: the drone then stays where it landed.
				if (self.IsDead || !self.IsInWorld || host.IsDead || infester.IsTraitDisabled)
				{
					settled = true;
					return;
				}

				if (infester.IsTraitPaused)
				{
					held = true;
					return;
				}

				// A vehicle that has boarded a transport since, or that another drone is in, or that has changed hands,
				// can't take it.
				settled = true;
				var infestable = host.Trait<Infestable>();
				if (!infestable.CanTake(host, self))
					return;

				w.Remove(self);
				infester.EnteredHost(host);
				infestable.Take(host, self, armament);
			});

			return false;
		}
	}
}
