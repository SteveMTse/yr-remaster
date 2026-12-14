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
using OpenRA.Mods.Common.Traits;
using OpenRA.Mods.YR.Traits;

namespace OpenRA.Mods.YR.Activities
{
	/// <summary>
	/// Takes an actor with <see cref="Traits.InfestOnAttack"/> out of the world and into the host its armament attacked,
	/// at the end of the tick, if the host is still alive, in the world and free to take it. Queued after the attack, so
	/// that the attack's last move has finished first: the engine resumes the activities of an actor that comes back
	/// into the world.
	/// </summary>
	public class Infest : Activity
	{
		readonly Actor host;
		readonly Armament armament;

		public Infest(Actor host, Armament armament)
		{
			this.host = host;
			this.armament = armament;
		}

		public override bool Tick(Actor self)
		{
			if (IsCanceling)
				return true;

			self.World.AddFrameEndTask(w =>
			{
				// The vehicle may have died, or boarded a transport, since the attack: the drone then stays where it landed.
				if (self.IsDead || !self.IsInWorld || host.IsDead)
					return;

				var infestable = host.Trait<Infestable>();
				if (!infestable.CanTake(host, self))
					return;

				w.Remove(self);
				self.Trait<InfestOnAttack>().EnteredHost(host);
				infestable.Take(host, self, armament);
			});

			return true;
		}
	}
}
