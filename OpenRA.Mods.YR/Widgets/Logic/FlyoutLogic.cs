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
using OpenRA.Widgets;

namespace OpenRA.Mods.YR.Widgets.Logic
{
	/// <summary>
	/// A button that opens and closes a group of widgets, as the touch HUD's "more" commands and its production tabs on a
	/// compact screen (docs/design/ios-layouts.md). Using a button in the group closes it again. With CompactOnly, a
	/// screen that isn't compact shows the group always and hides the button; a foldable iPhone changes it as it opens
	/// and closes (D-286). Its widget's other logic sets the group's buttons up first, as this keeps what they do.
	/// </summary>
	public class FlyoutLogic : ChromeLogic
	{
		readonly Func<int> screenHeight;
		readonly bool compactOnly;
		bool open;

		[ObjectCreator.UseCtor]
		public FlyoutLogic(Widget widget, Dictionary<string, MiniYaml> logicArgs)
			: this(widget, logicArgs, CompactScreen.ScreenHeight) { }

		public FlyoutLogic(Widget widget, Dictionary<string, MiniYaml> logicArgs, Func<int> screenHeight)
		{
			this.screenHeight = screenHeight;
			compactOnly = logicArgs.TryGetValue("CompactOnly", out var entry) && FieldLoader.GetValue<bool>("CompactOnly", entry.Value);

			var button = widget.Get<ButtonWidget>(logicArgs["Button"].Value);
			button.IsVisible = Folds;
			button.IsHighlighted = () => open;
			button.OnClick = () => open = !open;

			foreach (var id in FieldLoader.GetValue<string[]>("Items", logicArgs["Items"].Value))
			{
				var item = widget.Get(id);
				item.IsVisible = () => open || !Folds();
				CloseAfterUse(item);
			}
		}

		bool Folds() => !compactOnly || CompactScreen.IsCompact(screenHeight());

		// A button is used by its release, or by its click alone, as a key or a test may use it; a logic may take
		// either of them, as the production logic takes both.
		void CloseAfterUse(Widget widget)
		{
			if (widget is ButtonWidget button)
			{
				var release = button.OnMouseUp;
				button.OnMouseUp = mi =>
				{
					release(mi);
					open = false;
				};

				var click = button.OnClick;
				button.OnClick = () =>
				{
					click();
					open = false;
				};
			}

			foreach (var child in widget.Children)
				CloseAfterUse(child);
		}
	}
}
