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
using OpenRA.Traits;
using OpenRA.Widgets;

namespace OpenRA.Mods.YR.Traits
{
	[TraitLocation(SystemActors.World)]
	[Desc("Gives a player on a touch screen what a mouse and keyboard don't need: the command ring that a hold opens, the",
		"control groups' buttons and a minimap that a tap moves the view with (docs/design/touch-input.md). Only where the",
		"UI is laid out for a touch screen (Graphics.TouchLayout), as the iOS host has it: the gestures are iOS's.")]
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
			if (!Game.Settings.Graphics.TouchLayout || w.Type != WorldType.Regular || w.LocalPlayer == null || w.LocalPlayer.Spectating)
				return;

			// The last of the player's widgets, to be drawn over the sidebar and asked before it, and gone with them when
			// the game ends for the player; a mission's view, which takes every input while a scene plays, still comes
			// after them all. The support powers' places below the groups are the chrome's.
			Game.LoadWidget(w, info.Widget, Ui.Root.Get("PLAYER_ROOT"), new WidgetArgs());
		}
	}
}
