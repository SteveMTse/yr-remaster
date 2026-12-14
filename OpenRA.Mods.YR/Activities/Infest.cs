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

namespace OpenRA.Mods.YR.Activities
{
	/// <summary>
	/// Takes an actor with <see cref="Traits.InfestOnAttack"/> out of the world and into the host its armament attacked,
	/// at the end of the tick, if the host is still alive, in the world and free to take it, and the trait is neither
	/// paused nor disabled. Queued after the attack, so that the attack's last move has finished first: the engine
	/// resumes the activities of an actor that comes back into the world.
	/// </summary>
	public class Infest : Activity
	{
		readonly Actor host;
		readonly Armament armament;
		readonly InfestOnAttack infester;
		readonly EdibleByLeap edible;

		public Infest(Actor host, Armament armament, InfestOnAttack infester)
		{
			this.host = host;
			this.armament = armament;
			this.infester = infester;
			edible = host.Trait<EdibleByLeap>();
		}

		public override bool Tick(Actor self)
		{
			if (IsCanceling)
				return true;

			// The leap gave up its claim on the host as it ended, earlier in this actor's turn, so no other actor can
			// have claimed it since. Holding it again until the drone is inside keeps a second drone from leaping at a
			// host this one is about to enter (D-050); inside, the host's own rules keep the others out.
			edible.GetLeapAtBy(self);

			self.World.AddFrameEndTask(w =>
			{
				edible.ReleaseLeapBy(self);

				// The vehicle may have died, or boarded a transport, since the attack, or a beam may hold the drone now: the
				// drone then stays where it landed.
				if (self.IsDead || !self.IsInWorld || host.IsDead || infester.IsTraitDisabled || infester.IsTraitPaused)
					return;

				var infestable = host.Trait<Infestable>();
				if (!infestable.CanTake(host, self))
					return;

				w.Remove(self);
				infester.EnteredHost(host);
				infestable.Take(host, self, armament);
			});

			return true;
		}
	}
}
