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
	/// The touch HUD's build bar (docs/design/ios-layouts.md): its palette shows one row of as many cards as its width
	/// holds, which a foldable iPhone changes as it opens and closes (D-286), and a button shows the next row, or the
	/// first after the last. On a compact screen the button that opens the production tabs looks as the chosen tab does:
	/// its art and its icon, which ra2 draws for each other.
	/// </summary>
	public class ProductionBarLogic : ChromeLogic, INotifyRelayout
	{
		readonly ProductionPaletteWidget palette;
		readonly ProductionTypeButtonWidget[] tabs;
		readonly ButtonWidget[] tabArts;
		readonly ImageWidget[] tabIcons;
		readonly ButtonWidget groupArt;

		// The tab whose cards the palette shows, found once a frame.
		int chosenTab;

		[ObjectCreator.UseCtor]
		public ProductionBarLogic(Widget widget)
		{
			palette = widget.Get<ProductionPaletteWidget>("PRODUCTION_PALETTE");
			palette.MaxIconRowOffset = 1;
			FitColumns();

			var nextRow = widget.Get<ButtonWidget>("NEXT_ROW_BUTTON");
			nextRow.IsVisible = () => palette.TotalIconCount > palette.Columns;
			nextRow.OnClick = ShowNextRow;

			var found = new List<ProductionTypeButtonWidget>();
			foreach (var child in widget.Get("PRODUCTION_TYPES").Children)
				if (child is ProductionTypeButtonWidget tab)
					found.Add(tab);

			tabs = found.ToArray();
			tabArts = Array.ConvertAll(tabs, tab => tab.Get<ButtonWidget>("ART"));
			tabIcons = Array.ConvertAll(tabs, tab => tab.Get<ImageWidget>("ICON"));
			var groupButton = widget.Get<ButtonWidget>("GROUP_BUTTON");
			groupArt = groupButton.Get<ButtonWidget>("ART");
			groupButton.Get<ImageWidget>("ICON").GetImageName = () => tabIcons[chosenTab].GetImageName();
			Tick();
		}

		/// <summary>How many icons of <paramref name="iconWidth"/>, with <paramref name="margin"/> between two, a row of
		/// <paramref name="width"/> holds; one at the least, which a row narrower than an icon shows cut.</summary>
		public static int ColumnsThatFit(int width, int iconWidth, int margin)
		{
			return Math.Max(1, (width + margin) / (iconWidth + margin));
		}

		void INotifyRelayout.Relayout(WindowLayout before, WindowLayout after)
		{
			FitColumns();
		}

		void FitColumns()
		{
			var columns = ColumnsThatFit(palette.Bounds.Width, palette.IconSize.X, palette.IconMargin.X);
			if (columns == palette.Columns)
				return;

			// The row shown may lie past the last for the new number of columns.
			palette.Columns = columns;
			palette.ScrollToTop();
		}

		void ShowNextRow()
		{
			if (palette.CanScrollDown)
				palette.ScrollDown();
			else
				palette.ScrollToTop();
		}

		public override void Tick()
		{
			chosenTab = ChosenTab();
			groupArt.Background = tabArts[chosenTab].Background;
		}

		// The index of the chosen tab, which the production logic highlights; the first's before one is chosen.
		int ChosenTab()
		{
			for (var i = 0; i < tabs.Length; i++)
				if (tabs[i].IsHighlighted())
					return i;

			return 0;
		}
	}
}
