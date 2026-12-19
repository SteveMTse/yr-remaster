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
using OpenRA.Mods.Common.Effects;
using OpenRA.Mods.Common.Traits;
using OpenRA.Mods.YR.Missions;
using OpenRA.Primitives;
using OpenRA.Traits;
using OpenRA.Widgets;

namespace OpenRA.Mods.YR.Traits
{
	[TraitLocation(SystemActors.World)]
	[Desc("What a mission does with the player's screen: it moves the camera, takes no input while it plays a scene, darkens",
		"the radar and says what its countdown counts to (docs/design/mission-player.md). Needs the widget MISSION_VIEW.")]
	public class MissionViewInfo : TraitInfo, Requires<MissionTriggersInfo>
	{
		[Desc("How far the camera glides in a tick at speed 0. Each speed is faster by as much again.")]
		public readonly WDist CameraSpeed = new(128);

		[Desc("The colour in which the radar shows the place that a trigger points out.")]
		public readonly Color RadarEventColor = Color.White;

		[Desc("For how many ticks it does.")]
		public readonly int RadarEventTicks = 125;

		public override object Create(ActorInitializer init) { return new MissionView(init.Self, this); }
	}

	/// <summary>Nothing here may reach the simulation: each is the player's own, and a replay's viewer keeps the mouse.</summary>
	public class MissionView : IPostWorldLoaded, ITick
	{
		readonly MissionViewInfo info;
		readonly World world;
		readonly MissionState state;
		Viewport viewport;
		bool isInputLocked;
		int blackoutTicks;

		public MissionView(Actor self, MissionViewInfo info)
		{
			this.info = info;
			world = self.World;
			state = self.Trait<MissionTriggers>().State;
		}

		/// <summary>The move of the camera that is under way, or null.</summary>
		public CameraGlide Glide { get; private set; }

		/// <summary>Whether the player can only watch. A mission that is over can't keep anyone out.</summary>
		public bool IsInputLocked => isInputLocked && !state.IsOver && !world.IsReplay;

		public bool IsRadarBlackedOut => blackoutTicks > 0;

		/// <summary>The key of the text that stands beside the countdown, or null.</summary>
		public string CountdownText { get; set; }

		void IPostWorldLoaded.PostWorldLoaded(World w, WorldRenderer wr)
		{
			viewport = wr.Viewport;
			Game.LoadWidget(w, "MISSION_VIEW", Ui.Root.Get("WORLD_ROOT"), new WidgetArgs());
		}

		public void JumpTo(CPos cell)
		{
			Glide = null;
			viewport.Center(world.Map.CenterOfCell(cell));
		}

		/// <summary>Sends the camera to a cell at one of the original's speeds, which count from 0.</summary>
		public void GlideTo(CPos cell, int speed)
		{
			Glide = new CameraGlide(viewport.CenterPosition, world.Map.CenterOfCell(cell), info.CameraSpeed * (speed + 1));
		}

		/// <summary>Has an actor flash for so many ticks.</summary>
		public void Flash(Actor actor, int ticks)
		{
			const int Interval = 2;
			world.AddFrameEndTask(w => w.Add(new FlashTarget(actor, Color.White, count: ticks / Interval, interval: Interval)));
		}

		/// <summary>Shows the player a place on the radar.</summary>
		public void PointOut(CPos cell)
		{
			world.WorldActor.TraitOrDefault<RadarPings>()
				?.Add(() => true, world.Map.CenterOfCell(cell), info.RadarEventColor, info.RadarEventTicks);
		}

		public void LockInput()
		{
			isInputLocked = true;
		}

		public void UnlockInput()
		{
			isInputLocked = false;
		}

		public void BlackOutRadar(int ticks)
		{
			blackoutTicks = ticks;
		}

		void ITick.Tick(Actor self)
		{
			if (blackoutTicks > 0)
				blackoutTicks--;

			if (Glide == null)
				return;

			Glide.Tick();
			if (!Glide.IsOver)
				return;

			// No frame need fall into the last tick, so the widget can't be left to get there.
			viewport.Center(Glide.PositionAfter(0));
			Glide = null;
		}
	}
}
