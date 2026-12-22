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

using OpenRA.Graphics;
using OpenRA.Mods.Common.Traits;
using OpenRA.Traits;

namespace OpenRA.Mods.YR.Traits
{
	[TraitLocation(SystemActors.World)]
	[Desc("Takes the colour out of the player's view of the world and lets it come back, for as long as a mission's trigger",
		"says (docs/design/mission-player.md).")]
	public class ChronoScreenInfo : TraitInfo
	{
		public override object Create(ActorInitializer init) { return new ChronoScreen(); }
	}

	public class ChronoScreen : RenderPostProcessPassBase, ITick
	{
		int length;
		int ticksLeft;

		public ChronoScreen()
			: base("chronoshift", PostProcessPassType.AfterWorld) { }

		protected override bool Enabled => ticksLeft > 0;

		/// <summary>Takes the colour out, which is back <paramref name="ticks"/> later.</summary>
		public void Play(int ticks)
		{
			length = ticks;
			ticksLeft = ticks;
		}

		void ITick.Tick(Actor self)
		{
			if (ticksLeft > 0)
				ticksLeft--;
		}

		protected override void PrepareRender(WorldRenderer wr, IShader shader)
		{
			shader.SetVec("Blend", (float)ticksLeft / length);
		}
	}
}
