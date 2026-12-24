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
using OpenRA.Widgets;

namespace OpenRA.Mods.YR.Widgets
{
	/// <summary>
	/// Lies over the minimap on a touch screen, where a tap jumps the view to the spot and a drag moves it along
	/// (docs/design/touch-input.md). The engine's minimap moves the view for the cancel button only, and takes the
	/// action button, which a finger's tap is in the classic mouse style that the touch controls use, as an order at
	/// the spot: this hands it each input of the action button as the cancel button's.
	/// </summary>
	public class MinimapTouchWidget : Widget
	{
		[Desc("The id of the minimap.")]
		public string Minimap = "RADAR_MINIMAP";

		[Desc("Takes the taps on iOS only, over a minimap that the chrome of every platform has: elsewhere the minimap",
			"keeps its own buttons.")]
		public bool TouchScreenOnly;

		Widget minimap;
		bool lookedForMinimap;

		public MinimapTouchWidget()
		{
			IgnoreMouseOver = true;
		}

		protected MinimapTouchWidget(MinimapTouchWidget other)
			: base(other)
		{
			Minimap = other.Minimap;
			TouchScreenOnly = other.TouchScreenOnly;
		}

		public override Widget Clone() { return new MinimapTouchWidget(this); }

		// Wherever the chrome puts the minimap, and only while it shows: the iPhone's drawer hides the container around
		// it, not the minimap itself.
		public override bool EventBoundsContains(int2 location)
		{
			if (TouchScreenOnly && !OperatingSystem.IsIOS())
				return false;

			var found = FindMinimap();
			return found != null && IsShown(found) && found.EventBoundsContains(location);
		}

		static bool IsShown(Widget widget)
		{
			for (var w = widget; w != null; w = w.Parent)
				if (!w.IsVisible())
					return false;

			return true;
		}

		public override bool HandleMouseInput(MouseInput mi)
		{
			var buttons = Game.Settings.Game.MouseButtonPreference;
			var found = FindMinimap();
			if (found == null || mi.Button != buttons.Action)
				return false;

			// The drag that a press begins stays with the minimap, also past its edge.
			if (mi.Event == MouseInputEvent.Down)
				TakeMouseFocus(mi);

			mi.Button = buttons.Cancel;
			found.HandleMouseInput(mi);

			if (mi.Event == MouseInputEvent.Up && HasMouseFocus)
				YieldMouseFocus(mi);

			return true;
		}

		// Once: the chrome is loaded before this, and with no minimap of its own a search of the whole widget tree at
		// every input would find none either.
		Widget FindMinimap()
		{
			if (!lookedForMinimap)
			{
				minimap = Ui.Root.GetOrNull(Minimap);
				lookedForMinimap = true;
			}

			return minimap;
		}
	}
}
