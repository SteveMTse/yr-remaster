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
using OpenRA.Effects;
using OpenRA.Graphics;
using OpenRA.Mods.Common;
using OpenRA.Mods.Common.Pathfinder;
using OpenRA.Mods.Common.Traits;
using OpenRA.Mods.YR.Traits;
using OpenRA.Primitives;
using OpenRA.Traits;

namespace OpenRA.Mods.YR.Effects
{
	/// <summary>
	/// A soldier's mutation (D-091): the animation plays where it died, in its killer's owner's colours, and as it ends
	/// the new actor is made for that owner where it may stand, nearest the dead soldier's place.
	/// </summary>
	public sealed class MutationEffect : IEffect, ISpatiallyPartitionable
	{
		readonly World world;
		readonly MutatesOnDeathInfo info;
		readonly Player owner;
		readonly WPos position;
		readonly CPos cell;
		readonly SubCell subCell;
		readonly WAngle facing;
		readonly string palette;
		readonly Animation anim;
		bool started;

		public MutationEffect(World world, MutatesOnDeathInfo info, Player owner, WPos position, CPos cell, SubCell subCell,
			WAngle facing)
		{
			this.world = world;
			this.info = info;
			this.owner = owner;
			this.position = position;
			this.cell = cell;
			this.subCell = subCell;
			this.facing = facing;
			palette = info.IsPlayerPalette ? info.Palette + owner.InternalName : info.Palette;
			anim = new Animation(world, info.Image, () => facing);
		}

		public void Tick(World world)
		{
			if (!started)
			{
				anim.PlayThen(info.Sequence, () => world.AddFrameEndTask(Mutate));
				world.ScreenMap.Add(this, position, anim.Image);
				started = true;
				return;
			}

			anim.Tick();
			world.ScreenMap.Update(this, position, anim.Image);
		}

		public IEnumerable<IRenderable> Render(WorldRenderer wr)
		{
			if (!started || world.FogObscures(position))
				return SpriteRenderable.None;

			return anim.Render(position, wr.Palette(palette));
		}

		// Run at the end of the tick, so that the new actor joins the world as this effect leaves it.
		void Mutate(World world)
		{
			world.Remove(this);
			world.ScreenMap.Remove(this);

			// A player who has lost the game gets no new units.
			if (owner.WinState == WinState.Lost)
				return;

			// The world holds a locomotor for each one the rules name, the new actor's among them (MutatesOnDeathInfo).
			var locomotor = world.WorldActor.TraitsImplementing<Locomotor>().First(l => l.Info == info.ActorLocomotor);
			var standCell = cell;
			var standSubCell = FreeSubCell(locomotor, cell, subCell);
			if (standSubCell == SubCell.Invalid && info.SearchRange > 0)
			{
				foreach (var candidate in world.Map.FindTilesInAnnulus(cell, 1, info.SearchRange))
				{
					standSubCell = FreeSubCell(locomotor, candidate, SubCell.Any);
					if (standSubCell != SubCell.Invalid)
					{
						standCell = candidate;
						break;
					}
				}
			}

			if (standSubCell == SubCell.Invalid)
				return;

			world.CreateActor(info.Actor, new TypeDictionary
			{
				new OwnerInit(owner),
				new LocationInit(standCell),
				new SubCellInit(standSubCell),
				new FacingInit(facing)
			});
		}

		// A sub-cell of a cell where the locomotor's terrain lets the new actor stand, the preferred one if it is free.
		SubCell FreeSubCell(Locomotor locomotor, CPos candidate, SubCell preferred)
		{
			if (locomotor.MovementCostForCell(candidate) == PathGraph.MovementCostForUnreachableCell
				|| !locomotor.CanStayInCell(candidate))
				return SubCell.Invalid;

			return world.ActorMap.FreeSubCell(candidate, preferred);
		}
	}
}
