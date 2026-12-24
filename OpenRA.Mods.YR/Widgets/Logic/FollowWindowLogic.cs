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

using System.Runtime.CompilerServices;
using OpenRA.Widgets;

namespace OpenRA.Mods.YR.Widgets.Logic
{
	/// <summary>
	/// Remembers which window each of the UI's windows was laid out for, and lays out again one that was laid out for
	/// another (D-286). The engine keeps a window that another covers out of the UI's tree, which it can't reach then:
	/// it is laid out again as it shows once more. The window changes only as the engine reads the frame's input, so
	/// a window is made for the window it first shows in, unless that input opened it in the frame of a fold: the
	/// engine has no hook as a window is made to say which, and a finger rarely taps as the iPhone folds.
	/// </summary>
	public sealed class WindowFollower
	{
		sealed class LaidOut
		{
			public WindowLayout Window;
			public float Scale;
		}

		readonly ConditionalWeakTable<Widget, LaidOut> laidOut = new();

		/// <summary>
		/// Once a tick: lays each of <paramref name="root"/>'s children out again for <paramref name="window"/>, at the
		/// UI's scale <paramref name="scale"/>, if it was laid out for another window. One that shows for the first
		/// time was made for this window.
		/// </summary>
		public void Follow(Widget root, WindowLayout window, float scale)
		{
			foreach (var child in root.Children)
			{
				if (!laidOut.TryGetValue(child, out var was))
				{
					laidOut.Add(child, new LaidOut { Window = window, Scale = scale });
					continue;
				}

				// The engine lays every widget that shows out afresh for a new scale (DisplaySettingsLogic).
				if (was.Scale == scale && was.Window != window)
					WidgetRelayout.Relayout(child, was.Window, window);

				was.Window = window;
				was.Scale = scale;
			}
		}
	}

	/// <summary>
	/// Lays the UI out again as the window's size or safe area changes, as a foldable iPhone's do as it opens and
	/// closes (D-286). The main menu and the game's root widget each have one.
	/// </summary>
	public sealed class FollowWindowLogic : ChromeLogic
	{
		readonly WindowFollower follower = new();

		public override void Tick()
		{
			follower.Follow(Ui.Root, WindowLayout.Current, Game.Settings.Graphics.UIScale);
		}
	}
}
