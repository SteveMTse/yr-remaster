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

using OpenRA.Mods.YR.Widgets;
using OpenRA.Primitives;

namespace OpenRA.Mods.YR.Tests
{
	/// <summary>A device's screen or a window, with the safe area that the layout counts from.</summary>
	public sealed class Screen
	{
		readonly string name;
		public readonly WindowLayout Layout;

		public Screen(string name, int width, int height, int left = 0, int right = 0, int bottom = 0, bool touchLayout = true)
		{
			this.name = name;
			Layout = new WindowLayout(new Size(width, height), Rectangle.FromLTRB(left, 0, width - right, height - bottom), touchLayout);
		}

		public int Width => Layout.SafeArea.Width;

		public int Height => Layout.SafeArea.Height;

		public override string ToString()
		{
			return name;
		}
	}

	/// <summary>The screens that the chrome's tests lay the UI out on: those of Wenbo's devices and the Mac's windows.</summary>
	public static class Screens
	{
		// The iPhones' safe areas are cut at both sides and at the foot, the closed iPhone Duo's at its camera's side and
		// at its foot (docs/design/adaptive-ui.md). A Mac's window that a large UI scale makes compact, and one that it
		// makes narrow as well, have no insets.
		public static readonly Screen[] Compact =
		{
			new("iPhone 17 Pro Max", 956, 440, left: 62, right: 62, bottom: 21),
			new("iPhone 18 Pro", 874, 402, left: 62, right: 62, bottom: 21),
			new("closed iPhone Duo", 678, 466, left: 84, bottom: 33),
			new("compact Mac window", 1024, 576, touchLayout: false),
			new("narrow compact Mac window", 699, 599, touchLayout: false),
		};

		public static readonly Screen[] Regular =
		{
			new("iPad Pro 11-inch", 1210, 834, bottom: 20),
			new("open iPhone Duo", 951, 669, bottom: 21),
			new("Mac window", 1280, 800, touchLayout: false),
			new("Mac window at the classes' border", 700, 600, touchLayout: false),
			new("narrow Mac window", 650, 800, touchLayout: false),
		};
	}
}
