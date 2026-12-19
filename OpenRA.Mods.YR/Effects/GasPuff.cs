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
using OpenRA.Effects;
using OpenRA.Graphics;
using OpenRA.Mods.YR.Warheads;
using OpenRA.Traits;

namespace OpenRA.Mods.YR.Effects
{
	/// <summary>
	/// A puff of gas that a <see cref="SpawnGasWarhead"/> released. A <see cref="GasPuffMotion"/> moves it and times its
	/// pulses; the puff impacts the warhead's weapons with the world actor as their firer, and is drawn on the ground, its
	/// sequence looping, where its viewer sees through the fog.
	/// </summary>
	public class GasPuff : IEffect, ISync, ISpatiallyPartitionable
	{
		readonly World world;
		readonly SpawnGasWarhead info;
		readonly GasPuffMotion motion;
		readonly Animation anim;
		[Sync]
		WPos pos;

		bool initialized;

		/// <summary>A puff that starts at <paramref name="start"/>, moves by <paramref name="step"/> on each tick and
		/// lives <paramref name="lifetime"/> ticks.</summary>
		public GasPuff(World world, SpawnGasWarhead info, WPos start, WVec step, int lifetime)
		{
			this.world = world;
			this.info = info;
			motion = new GasPuffMotion(start, step, lifetime, info.PulseInterval);
			anim = new Animation(world, info.Image);
			anim.PlayRepeating(info.Sequence);
			pos = start;
		}

		public void Tick(World world)
		{
			if (!initialized)
			{
				world.ScreenMap.Add(this, pos, anim.Image);
				initialized = true;
			}

			anim.Tick();
			var pulsed = motion.Tick();

			// A puff the wind has carried off the map hurts nothing, wherever it was.
			if (!world.Map.Contains(world.Map.CellContaining(motion.Position)))
			{
				Remove();
				return;
			}

			pos = GroundPosition(motion.Position);
			world.ScreenMap.Update(this, pos, anim.Image);

			if (pulsed)
				info.PulseWeaponInfo.Impact(Target.FromPos(pos), world.WorldActor);

			if (motion.IsOver)
			{
				info.ExpireWeaponInfo?.Impact(Target.FromPos(pos), world.WorldActor);
				Remove();
			}
		}

		public IEnumerable<IRenderable> Render(WorldRenderer wr)
		{
			if (!initialized || world.FogObscures(pos))
				return SpriteRenderable.None;

			return anim.Render(pos, wr.Palette(info.Palette));
		}

		// The motion keeps the height the puff started at, while the puff hugs the ground over hills and cliffs.
		WPos GroundPosition(WPos position)
		{
			return position - new WVec(0, 0, world.Map.DistanceAboveTerrain(position).Length);
		}

		void Remove()
		{
			world.AddFrameEndTask(w =>
			{
				w.Remove(this);
				w.ScreenMap.Remove(this);
			});
		}
	}
}
