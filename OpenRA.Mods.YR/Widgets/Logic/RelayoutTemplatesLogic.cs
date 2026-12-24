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
using System.Linq;
using OpenRA.Primitives;
using OpenRA.Widgets;

namespace OpenRA.Mods.YR.Widgets.Logic
{
	/// <summary>
	/// Lays out again, as the window changes its size or safe area, the templates inside its widget that another logic
	/// copies a list's rows from (D-286). A logic such as the lobby's takes its templates out of the UI's tree as it puts
	/// their copies in, where WidgetRelayout can't reach them, and copies them again as its list changes. This logic must
	/// come before that one in its widget's logics, as that one may take its templates out as it starts.
	/// </summary>
	public sealed class RelayoutTemplatesLogic : ChromeLogic, INotifyRelayout
	{
		sealed class Template
		{
			public readonly Widget Widget;

			// The size of its parent when it was last laid out, which the expressions of its bounds count from.
			public Size ParentWas;

			public Template(Widget widget)
			{
				Widget = widget;
				ParentWas = ParentSize(widget);
			}
		}

		readonly Template[] templates;

		[ObjectCreator.UseCtor]
		public RelayoutTemplatesLogic(Widget widget, Dictionary<string, MiniYaml> logicArgs)
		{
			templates = logicArgs["Templates"].Nodes
				.Select(node => new Template(widget.Get(node.Key)))
				.ToArray();
		}

		void INotifyRelayout.Relayout(WindowLayout before, WindowLayout after)
		{
			foreach (var template in templates)
			{
				// One still in the tree was laid out again with the rest of it.
				var parentNow = ParentSize(template.Widget);
				if (!template.Widget.Parent.Children.Contains(template.Widget))
					WidgetRelayout.Relayout(template.Widget, before, after, template.ParentWas, parentNow);

				template.ParentWas = parentNow;
			}
		}

		// A logic that takes a template out of the tree leaves it its parent, to which it adds the copies.
		static Size ParentSize(Widget widget) => new(widget.Parent.Bounds.Width, widget.Parent.Bounds.Height);
	}
}
