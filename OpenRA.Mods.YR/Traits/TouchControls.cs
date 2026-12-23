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
using OpenRA.Graphics;
using OpenRA.Traits;
using OpenRA.Widgets;

namespace OpenRA.Mods.YR.Traits
{
	[TraitLocation(SystemActors.World)]
	[Desc("Gives a player on a touch screen what a mouse and keyboard don't need: the command ring that a hold opens and the",
		"control-group strip (docs/design/touch-input.md). On iOS only, as nothing else has the gestures.")]
	public class TouchControlsInfo : TraitInfo
	{
		[Desc("The chrome widget that holds the touch controls.")]
		public readonly string Widget = "TOUCH_CONTROLS";

		public override object Create(ActorInitializer init) { return new TouchControls(this); }
	}

	public class TouchControls : IPostWorldLoaded
	{
		readonly TouchControlsInfo info;

		public TouchControls(TouchControlsInfo info)
		{
			this.info = info;
		}

		void IPostWorldLoaded.PostWorldLoaded(World w, WorldRenderer wr)
		{
			if (!OperatingSystem.IsIOS() || w.Type != WorldType.Regular || w.LocalPlayer == null || w.LocalPlayer.Spectating)
				return;

			// Right after the player's widgets, to be drawn over the sidebar and asked before it, but before a mission's
			// view, which takes every input while a scene plays and so has to stay the last.
			var worldRoot = Ui.Root.Get("WORLD_ROOT");
			var controls = Game.LoadWidget(w, info.Widget, worldRoot, new WidgetArgs());
			worldRoot.Children.Remove(controls);
			worldRoot.Children.Insert(worldRoot.Children.IndexOf(worldRoot.Get("PLAYER_ROOT")) + 1, controls);
		}
	}
}
