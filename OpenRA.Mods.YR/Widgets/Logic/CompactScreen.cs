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

		public static bool IsCompact(int windowHeight) => windowHeight < Height;
	}
}
