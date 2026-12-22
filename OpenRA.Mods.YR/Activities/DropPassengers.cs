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
using OpenRA.Mods.Common.Activities;
using OpenRA.Mods.Common.Traits;
using OpenRA.Traits;

namespace OpenRA.Mods.YR.Activities
{
	/// <summary>
	/// Flies over a place until everybody aboard has jumped, turning round after each pass, and then on across the edge of the
	/// map. The plane's <see cref="ParaDrop"/> has them jump.
	/// </summary>
	public sealed class DropPassengers : Activity
	{
		// Who can't jump after so many passes, since no cell down there is free, is taken home again.
		const int MostPasses = 10;

		/// <summary>How far outside the map a plane comes and goes, so that nobody sees it do that.</summary>
		public static readonly WDist Cordon = WDist.FromCells(5);

		// How far past the place a plane turns round.
		static readonly WDist Overrun = WDist.FromCells(8);

		readonly WPos place;
		readonly Cargo cargo;
		int passes;
		bool isLeaving;

		public DropPassengers(Actor self, WPos place)
		{
			this.place = place;
			cargo = self.Trait<Cargo>();
		}

		public override bool Tick(Actor self)
		{
			if (IsCanceling)
				return true;

			if (isLeaving)
			{
				self.Dispose();
				return true;
			}

			var way = new WVec(0, -1024, 0).Rotate(WRot.FromYaw(self.Trait<IFacing>().Facing));
			if (passes == MostPasses || (passes > 0 && cargo.IsEmpty()))
			{
				isLeaving = true;
				var rest = self.World.Map.DistanceToEdge(self.CenterPosition, way) + Cordon;
				QueueChild(new Fly(self, Target.FromPos(self.CenterPosition + rest.Length * way / 1024)));
				return false;
			}

			passes++;
			var approach = place - self.CenterPosition;
			if (approach.HorizontalLength > 0)
				way = approach * 1024 / approach.HorizontalLength;

			QueueChild(new Fly(self, Target.FromPos(place)));
			QueueChild(new Fly(self, Target.FromPos(place + Overrun.Length * way / 1024)));
			return false;
		}
	}
}
