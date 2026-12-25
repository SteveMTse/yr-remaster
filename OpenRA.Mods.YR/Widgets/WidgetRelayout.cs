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
using System.Collections.Generic;
using OpenRA.Mods.Common.Widgets;
using OpenRA.Primitives;
using OpenRA.Widgets;

namespace OpenRA.Mods.YR.Widgets
{
	/// <summary>
	/// A window's size and its safe area, in the UI's units, and whether the UI is laid out for a touch screen: what the
	/// layout of the UI counts from.
	/// </summary>
	public readonly struct WindowLayout : IEquatable<WindowLayout>
	{
		public readonly Size Window;
		public readonly Rectangle SafeArea;
		public readonly bool TouchLayout;

		public WindowLayout(Size window, Rectangle safeArea, bool touchLayout = false)
		{
			Window = window;
			SafeArea = safeArea;
			TouchLayout = touchLayout;
		}

		/// <summary>The game's window as it is now.</summary>
		public static WindowLayout Current => new(Game.Renderer.Resolution, Game.Renderer.SafeArea, Game.Settings.Graphics.TouchLayout);

		public bool Equals(WindowLayout other) =>
			Window == other.Window && SafeArea == other.SafeArea && TouchLayout == other.TouchLayout;

		public override bool Equals(object obj) => obj is WindowLayout other && Equals(other);

		public override int GetHashCode() => HashCode.Combine(Window, SafeArea, TouchLayout);

		public static bool operator ==(WindowLayout a, WindowLayout b) => a.Equals(b);

		public static bool operator !=(WindowLayout a, WindowLayout b) => !a.Equals(b);

		public override string ToString() => $"window {Window}, safe area {SafeArea}" + (TouchLayout ? ", touch layout" : "");
	}

	/// <summary>A chrome logic that places widgets in code, from the sizes that the layout gives them.</summary>
	public interface INotifyRelayout
	{
		/// <summary>
		/// Places them again, once WidgetRelayout has laid its widget and everything inside it out again for the window
		/// <paramref name="after"/>, where they were laid out for <paramref name="before"/>.
		/// </summary>
		void Relayout(WindowLayout before, WindowLayout after);
	}

	/// <summary>
	/// Lays widgets out again for a window whose size or safe area changed, as a foldable iPhone's does as it opens
	/// and closes (D-286). The engine lays a widget out once, as it makes it, from the expressions of its bounds, and a
	/// logic may move or size it afterwards. Each widget here moves and grows by as much as its expressions' values
	/// change between the two windows, so that it keeps what any logic did to it. An expression counts a variable that
	/// only the code that made its widget knew, such as a dropdown's width, as nothing in both windows. A scroll panel
	/// stacks its items again, and a logic that places widgets in code places them again (INotifyRelayout).
	/// </summary>
	public static class WidgetRelayout
	{
		/// <summary>Lays <paramref name="widget"/> and everything inside it out again, for the window
		/// <paramref name="after"/> where it was laid out for <paramref name="before"/>.</summary>
		public static void Relayout(Widget widget, WindowLayout before, WindowLayout after)
		{
			// The engine lays a widget without a parent out in the safe area; the root's children see its bounds.
			var parent = widget.Parent?.Bounds;
			var parentBefore = parent.HasValue ? SizeOf(parent.Value) : before.SafeArea.Size;
			var parentAfter = parent.HasValue ? SizeOf(parent.Value) : after.SafeArea.Size;
			Relayout(widget, before, after, parentBefore, parentAfter);
		}

		/// <summary>Lays <paramref name="widget"/> and everything inside it out again, for the window
		/// <paramref name="after"/> and a parent of size <paramref name="parentAfter"/>, where it was laid out for
		/// <paramref name="before"/> and a parent of size <paramref name="parentBefore"/>.</summary>
		public static void Relayout(Widget widget, WindowLayout before, WindowLayout after,
			Size parentBefore, Size parentAfter)
		{
			var was = Evaluate(widget, before, parentBefore);
			var now = Evaluate(widget, after, parentAfter);
			var bounds = widget.Bounds;
			widget.Bounds = new WidgetBounds(
				bounds.X + now.X - was.X,
				bounds.Y + now.Y - was.Y,
				bounds.Width + now.Width - was.Width,
				bounds.Height + now.Height - was.Height);

			foreach (var child in widget.Children)
				Relayout(child, before, after, SizeOf(bounds), SizeOf(widget.Bounds));

			if (widget is ScrollPanelWidget panel)
				panel.Layout?.AdjustChildren();

			if (widget.LogicObjects == null)
				return;

			foreach (var logic in widget.LogicObjects)
				if (logic is INotifyRelayout notify)
					notify.Relayout(before, after);
		}

		/// <summary>The bounds that the engine would give the widget as it made it in <paramref name="window"/>, inside
		/// a parent of size <paramref name="parent"/> (Widget.Initialize).</summary>
		public static WidgetBounds Evaluate(Widget widget, WindowLayout window, Size parent)
		{
			var substitutions = new Dictionary<string, int>
			{
				{ "PARENT_WIDTH", parent.Width },
				{ "PARENT_HEIGHT", parent.Height }
			};

			Widget.AddWindowSubstitutions(substitutions, window.SafeArea, window.Window, window.TouchLayout);
			var width = widget.Width?.Evaluate(substitutions) ?? 0;
			var height = widget.Height?.Evaluate(substitutions) ?? 0;
			substitutions.Add("WIDTH", width);
			substitutions.Add("HEIGHT", height);
			return new WidgetBounds(widget.X?.Evaluate(substitutions) ?? 0, widget.Y?.Evaluate(substitutions) ?? 0,
				width, height);
		}

		static Size SizeOf(WidgetBounds bounds) => new(bounds.Width, bounds.Height);
	}
}
