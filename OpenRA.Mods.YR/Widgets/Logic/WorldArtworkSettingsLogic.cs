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
using OpenRA.Mods.Common.Widgets;
using OpenRA.Widgets;

namespace OpenRA.Mods.YR.Widgets.Logic
{
	/// <summary>Lets the player choose the artwork that the next map is drawn with, among the styles that have files.</summary>
	public class WorldArtworkSettingsLogic : ChromeLogic
	{
		[FluentReference]
		const string ClassicLabel = "options-world-artwork.classic";

		[FluentReference]
		const string NaturalLabel = "options-world-artwork.natural";

		[FluentReference]
		const string CrispLabel = "options-world-artwork.crisp";

		// A style of another name is offered by that.
		static readonly Dictionary<string, string> Labels = new()
		{
			{ WorldArtwork.Classic, ClassicLabel },
			{ "natural", NaturalLabel },
			{ "crisp", CrispLabel },
		};

		[ObjectCreator.UseCtor]
		public WorldArtworkSettingsLogic(Widget widget, ModData modData)
		{
			var settings = Game.Settings.Graphics;
			var offered = modData.Manifest.Get<WorldArtwork>().Offered(modData.ModFiles);
			var labels = offered.Prepend(WorldArtwork.Classic)
				.ToDictionary(style => style, style => Labels.TryGetValue(style, out var label) ? FluentProvider.GetMessage(label) : style);

			string Chosen() => WorldArtwork.Choose(settings.WorldArtwork, offered) ?? WorldArtwork.Classic;

			ScrollItemWidget SetupItem(string style, ScrollItemWidget template)
			{
				var item = ScrollItemWidget.Setup(template, () => Chosen() == style, () => settings.WorldArtwork = style);
				item.Get<LabelWidget>("LABEL").GetText = () => labels[style];
				return item;
			}

			var dropdown = widget.Get<DropDownButtonWidget>("WORLD_ARTWORK_DROPDOWN");
			dropdown.GetText = () => labels[Chosen()];
			dropdown.IsDisabled = () => offered.Count == 0;
			dropdown.OnMouseDown = _ => dropdown.ShowDropDown("LABEL_DROPDOWN_TEMPLATE", 500, labels.Keys, SetupItem);
		}
	}
}
