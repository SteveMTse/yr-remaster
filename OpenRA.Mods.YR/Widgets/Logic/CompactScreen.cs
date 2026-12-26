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

namespace OpenRA.Mods.YR.Widgets.Logic
{
	/// <summary>
	/// The compact rule of D-279: a screen less than 600 of the UI's units high takes the iPhone's layout. The chrome's
	/// YAML says it in the bounds of each widget, as <c>WINDOW_HEIGHT &lt; 600</c>; this says it for chrome logic.
	/// </summary>
	public static class CompactScreen
	{
		/// <summary>The height, in the UI's units, from which a screen isn't compact.</summary>
		public const int Height = 600;

		/// <summary>
		/// The width, in the UI's units, under which a compact screen is narrow, as the closed iPhone Duo's is (D-287):
		/// the chrome's <c>WINDOW_WIDTH &lt; 700</c>.
		/// </summary>
		public const int NarrowWidth = 700;

		public static bool IsCompact(int windowHeight) => windowHeight < Height;

		/// <summary>
		/// The height of the game's screen in the UI's units, where its safe area lays the UI out (D-285). A foldable
		/// iPhone changes it as it opens and closes (D-286), so chrome logic reads it as it decides, not once.
		/// </summary>
		public static int ScreenHeight() => Game.Renderer.SafeArea.Height;
	}
}
