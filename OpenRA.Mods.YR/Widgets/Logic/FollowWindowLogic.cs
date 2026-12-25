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
	/// it is laid out again as it shows once more. It looks once a UI tick, every 40 ms, and takes a window that it
	/// sees for the first time as made for the window as it is then: one that a tap or a logic opened in the tick
	/// before a fold is taken as made for the new screen, as the engine has no hook as a window is made to say for
	/// which. A window rarely opens as the iPhone folds.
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
		/// UI's scale <paramref name="scale"/>, if it was laid out for another window, and has the logics inside one
		/// that the engine laid out afresh for a new scale place their widgets again. One that shows for the first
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

				// The engine lays every widget that shows out afresh for a new scale, from its expressions
				// (DisplaySettingsLogic), which undoes what a logic placed in code: it places them again, where
				// nothing moves.
				if (was.Scale != scale)
					WidgetRelayout.Relayout(child, window, window);
				else if (was.Window != window)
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
