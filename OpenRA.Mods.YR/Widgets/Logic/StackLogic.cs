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

using System.Collections.Generic;
using OpenRA.Widgets;

namespace OpenRA.Mods.YR.Widgets.Logic
{
	/// <summary>
	/// Stacks the widgets that another logic puts in a container into a column, each a gap below the one above it, as
	/// high as each class of screen makes them. The settings' logic stacks its tabs by a fixed stride, which the taller
	/// tabs of a compact screen would overrun (docs/design/ios-layouts.md). This logic must come after that one in its
	/// widget's logics, and stacks them again at each relayout, as a foldable iPhone changes their height (D-286).
	/// </summary>
	public sealed class StackLogic : ChromeLogic, INotifyRelayout
	{
		readonly Widget stack;
		readonly int gap;

		[ObjectCreator.UseCtor]
		public StackLogic(Widget widget, Dictionary<string, MiniYaml> logicArgs)
		{
			stack = widget.Get(logicArgs["Stack"].Value);
			gap = FieldLoader.GetValue<int>("StackGap", logicArgs["StackGap"].Value);
			Stack();
		}

		/// <summary>The tops of widgets of <paramref name="heights"/> stacked from <paramref name="top"/> down, each
		/// <paramref name="gap"/> below the one above it.</summary>
		public static int[] Tops(IReadOnlyList<int> heights, int top, int gap)
		{
			var tops = new int[heights.Count];
			for (var i = 0; i < heights.Count; i++)
			{
				tops[i] = top;
				top += heights[i] + gap;
			}

			return tops;
		}

		void INotifyRelayout.Relayout(WindowLayout before, WindowLayout after)
		{
			Stack();
		}

		// From where the first stands, as its layout puts it.
		void Stack()
		{
			var children = stack.Children;
			if (children.Count == 0)
				return;

			var heights = new int[children.Count];
			for (var i = 0; i < children.Count; i++)
				heights[i] = children[i].Bounds.Height;

			var tops = Tops(heights, children[0].Bounds.Y, gap);
			for (var i = 0; i < children.Count; i++)
				children[i].Bounds.Y = tops[i];
		}
	}
}
