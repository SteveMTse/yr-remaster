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

using System;
using System.Linq;
using OpenRA.Graphics;
using OpenRA.Mods.Common.Widgets;
using OpenRA.Mods.YR.Missions;
using OpenRA.Mods.YR.Traits;
using OpenRA.Primitives;
using OpenRA.Widgets;

namespace OpenRA.Mods.YR.Widgets
{
	/// <summary>
	/// Moves the camera as a mission's glide goes, keeps it to the part of the map that the mission shows, and takes the
	/// player's input while the mission plays a scene. It has to be the last child of the widget that holds the world's
	/// controllers and the sidebar, to be asked before them.
	/// </summary>
	public class MissionViewWidget : Widget
	{
		readonly World world;
		readonly WorldRenderer worldRenderer;
		readonly MissionView view;
		ViewportControllerWidget viewportController;
		LogicKeyListenerWidget globalKeys;
		bool wasLocked;
		(CameraGlide Glide, int Age) shown;
		long shownSince;

		[ObjectCreator.UseCtor]
		public MissionViewWidget(World world, WorldRenderer worldRenderer)
		{
			this.world = world;
			this.worldRenderer = worldRenderer;
			view = world.WorldActor.Trait<MissionView>();
		}

		public override Rectangle EventBounds => view.IsInputLocked ? RenderBounds : Rectangle.Empty;

		public override void Initialize(WidgetArgs args)
		{
			base.Initialize(args);
			globalKeys = Ui.Root.Get<LogicKeyListenerWidget>("GLOBAL_KEYHANDLER");

			// The one scrolls at the screen's edges and the other marks what the mouse is over, both as they are drawn.
			viewportController = Parent.Children.OfType<ViewportControllerWidget>().Single();
			viewportController.IsVisible = () => !view.IsInputLocked;
			Parent.Children.OfType<WorldInteractionControllerWidget>().Single().IsVisible = () => !view.IsInputLocked;
		}

		public override void Tick()
		{
			if (view.IsInputLocked == wasLocked)
				return;

			wasLocked = view.IsInputLocked;
			if (wasLocked)
			{
				world.CancelInputMode();
				world.Selection.SetRollover(Enumerable.Empty<Actor>());

				// It would go on scrolling by a key that was let go of in the meantime.
				viewportController.YieldKeyboardFocus();
			}

			Ui.ResetTooltips();
		}

		public override bool HandleMouseInput(MouseInput mi)
		{
			return true;
		}

		public override bool HandleKeyPress(KeyInput e)
		{
			// The menu's key is left to the button that opens it.
			if (!view.IsInputLocked || e.Key == Keycode.ESCAPE)
				return false;

			globalKeys.HandleKeyPress(e);
			return true;
		}

		public override void Draw()
		{
			if (view.Glide != null)
				ShowGlide();

			// The player's own scrolling is over by now: its widget is drawn before this one.
			var center = worldRenderer.Viewport.CenterPosition;
			var kept = MissionView.Within(view.Bounds, center);
			if (kept != center)
				worldRenderer.Viewport.Center(kept);
		}

		void ShowGlide()
		{
			if (shown != (view.Glide, view.Glide.Age))
			{
				shown = (view.Glide, view.Glide.Age);
				shownSince = Game.RunTime;
			}

			// A replay may run at another speed than the game did, or stand still, with a tick that takes no time.
			var tick = Math.Max(1, world.IsReplay ? world.ReplayTimestep : world.Timestep);
			var partOfTick = Math.Min(1, (Game.RunTime - shownSince) / (float)tick);
			worldRenderer.Viewport.Center(view.Glide.PositionAfter(partOfTick));
		}
	}
}
