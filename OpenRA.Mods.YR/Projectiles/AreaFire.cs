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
using OpenRA.GameRules;
using OpenRA.Graphics;
using OpenRA.Traits;

namespace OpenRA.Mods.YR.Projectiles
{
	[Desc("Detonates its weapon at once at the centre of the cell its firer stands in when it fires, whatever the weapon was",
		"aimed at. Draws nothing.")]
	public class AreaFireInfo : IProjectileInfo
	{
		public IProjectile Create(ProjectileArgs args) { return new AreaFire(args); }
	}

	public class AreaFire : IProjectile
	{
		readonly ProjectileArgs args;
		readonly WPos cellCenter;

		public AreaFire(ProjectileArgs args)
		{
			this.args = args;
			var world = args.SourceActor.World;
			var position = args.SourceActor.CenterPosition;
			var center = world.Map.CenterOfCell(world.Map.CellContaining(position));

			// On a high bridge the firer stands far above the ground of its cell.
			cellCenter = Surface.Nearest(world, new WPos(center.X, center.Y, position.Z));
		}

		public void Tick(World world)
		{
			var warheadArgs = new WarheadArgs(args)
			{
				ImpactOrientation = new WRot(WAngle.Zero, WAngle.Zero, args.Facing),
				ImpactPosition = cellCenter,
			};

			args.Weapon.Impact(Target.FromPos(cellCenter), warheadArgs);
			world.AddFrameEndTask(w => w.Remove(this));
		}

		public IEnumerable<IRenderable> Render(WorldRenderer wr)
		{
			return Enumerable.Empty<IRenderable>();
		}
	}
}
