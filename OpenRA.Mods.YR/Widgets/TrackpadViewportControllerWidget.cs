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
using OpenRA.Mods.Common.Widgets;

namespace OpenRA.Mods.YR.Widgets
{
	/// <summary>
	/// The game's view, which a trackpad's scroll moves by as far as the fingers go (docs/design/trackpad.md, D-266):
	/// the map follows them, or goes against them, as the system's scroll direction says. A mouse wheel, which counts
	/// steps instead, zooms the view as before, and so does a trackpad's pinch, which the platform gives as wheel steps.
	/// </summary>
	public class TrackpadViewportControllerWidget : ViewportControllerWidget
	{
		readonly WorldRenderer worldRenderer;
		readonly ViewportPan pan = new();

		[ObjectCreator.UseCtor]
		public TrackpadViewportControllerWidget(ModData modData, World world, WorldRenderer worldRenderer)
			: base(modData, world, worldRenderer)
		{
			this.worldRenderer = worldRenderer;
		}

		public override bool HandleMouseInput(MouseInput mi)
		{
			if (mi.Event != MouseInputEvent.Scroll || mi.ScrollDistance == float2.Zero)
				return base.HandleMouseInput(mi);

			// The distance is how far the content moves, so the view moves the other way.
			var viewport = worldRenderer.Viewport;
			var scroll = pan.Take(-mi.ScrollDistance, Game.Settings.Graphics.UIScale, viewport.Zoom);
			if (scroll != float2.Zero)
				viewport.Scroll(scroll, false);

			return true;
		}
	}
}
