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
using System.Linq;
using OpenRA.Mods.Common.Widgets;
using OpenRA.Widgets;

namespace OpenRA.Mods.YR.Widgets.Logic
{
	/// <summary>
	/// Lets the player choose the interface's language among the mod's own and its translations (engine patch 0144,
	/// D-423). The choice takes effect when the game starts again, which it offers to do at once.
	/// </summary>
	public class LanguageSettingsLogic : ChromeLogic
	{
		[FluentReference]
		const string OwnLanguage = "options-language.own";

		[FluentReference]
		const string RestartTitle = "dialog-language-restart.title";

		[FluentReference]
		const string RestartPrompt = "dialog-language-restart.prompt";

		[FluentReference]
		const string RestartAccept = "dialog-language-restart.confirm";

		[FluentReference]
		const string RestartLater = "dialog-language-restart.cancel";

		[FluentReference]
		const string NextStartTitle = "dialog-language-next-start.title";

		[FluentReference]
		const string NextStartPrompt = "dialog-language-next-start.prompt";

		[FluentReference]
		const string NextStartAccept = "dialog-language-next-start.confirm";

		[ObjectCreator.UseCtor]
		public LanguageSettingsLogic(Widget widget, ModData modData)
		{
			var settings = Game.Settings.Player;
			var languages = modData.Manifest.Get<FluentLanguages>().Languages;

			// The mod's own language is no language of the list; each translation goes by its name in its own script.
			var names = new Dictionary<string, string> { { "", FluentProvider.GetMessage(OwnLanguage) } };
			foreach (var language in languages.OrderBy(l => l.Key, StringComparer.Ordinal))
				names[language.Key] = language.Value.Name;

			string Chosen() => settings.Language != null && languages.ContainsKey(settings.Language) ? settings.Language : "";

			void Choose(string language)
			{
				if (language == Chosen())
					return;

				settings.Language = language.Length == 0 ? null : language;
				Game.Settings.Save();
				OfferRestart(modData);
			}

			ScrollItemWidget SetupItem(string language, ScrollItemWidget template)
			{
				var item = ScrollItemWidget.Setup(template, () => Chosen() == language, () => Choose(language));
				item.Get<LabelWidget>("LABEL").GetText = () => names[language];
				return item;
			}

			var dropdown = widget.Get<DropDownButtonWidget>("LANGUAGE_DROPDOWN");
			dropdown.GetText = () => names[Chosen()];
			dropdown.IsDisabled = () => languages.Count == 0;
			dropdown.OnMouseDown = _ => dropdown.ShowDropDown("LABEL_DROPDOWN_TEMPLATE", 500, names.Keys, SetupItem);
		}

		// As the settings do when a change needs a restart; a game that can't start itself again says when the change shows.
		static void OfferRestart(ModData modData)
		{
			void NextStart() => ConfirmationDialogs.ButtonPrompt(modData,
				title: NextStartTitle,
				text: NextStartPrompt,
				onCancel: () => { },
				cancelText: NextStartAccept);

			if (!Game.ExternalMods.TryGetValue(ExternalMod.MakeKey(modData.Manifest), out var external))
			{
				NextStart();
				return;
			}

			ConfirmationDialogs.ButtonPrompt(modData,
				title: RestartTitle,
				text: RestartPrompt,
				onConfirm: () => Game.SwitchToExternalMod(external, null, NextStart),
				confirmText: RestartAccept,
				onCancel: () => { },
				cancelText: RestartLater);
		}
	}
}
