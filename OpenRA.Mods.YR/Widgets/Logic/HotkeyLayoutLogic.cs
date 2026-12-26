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
	/// <summary>
	/// The hotkeys panel's Key layout dropdown: the original's keys, which are the defaults, or the engine's, which a
	/// file of the mod lists for the commands whose key the original's layout changes (docs/design/original-commands.md).
	/// The chosen layout is the keys themselves, so nothing else is stored.
	/// </summary>
	public class HotkeyLayoutLogic : ChromeLogic
	{
		public enum KeyLayout { Original, OpenRA, Custom }

		[FluentReference]
		const string OriginalLayout = "options-key-layout.original";

		[FluentReference]
		const string OpenRALayout = "options-key-layout.openra";

		[FluentReference]
		const string CustomLayout = "options-key-layout.custom";

		readonly HotkeyManager manager;
		readonly Dictionary<string, Hotkey> openra;
		readonly Widget panel;

		[ObjectCreator.UseCtor]
		public HotkeyLayoutLogic(Widget widget, ModData modData, Dictionary<string, MiniYaml> logicArgs)
		{
			manager = modData.Hotkeys;
			panel = widget;
			openra = ReadLayout(modData, logicArgs["KeyLayouts"].Value, nameof(KeyLayout.OpenRA));

			var dropdown = widget.Get<DropDownButtonWidget>("KEY_LAYOUT_DROPDOWN");
			var names = new Dictionary<KeyLayout, string>
			{
				{ KeyLayout.Original, FluentProvider.GetMessage(OriginalLayout) },
				{ KeyLayout.OpenRA, FluentProvider.GetMessage(OpenRALayout) },
				{ KeyLayout.Custom, FluentProvider.GetMessage(CustomLayout) },
			};

			dropdown.GetText = () => names[Current()];
			dropdown.OnMouseDown = _ =>
			{
				ScrollItemWidget SetupItem(KeyLayout layout, ScrollItemWidget template)
				{
					var item = ScrollItemWidget.Setup(template, () => Current() == layout, () => Choose(layout));
					item.Get<LabelWidget>("LABEL").GetText = () => names[layout];
					return item;
				}

				var choices = new[] { KeyLayout.Original, KeyLayout.OpenRA };
				dropdown.ShowDropDown("LABEL_DROPDOWN_TEMPLATE", choices.Length * 30, choices, SetupItem);
			};
		}

		/// <summary>Which layout the keys are: every listed key the default, every one the engine's, or neither.</summary>
		public static KeyLayout LayoutOf(IReadOnlyDictionary<string, Hotkey> keys, IReadOnlyDictionary<string, Hotkey> defaults,
			IReadOnlyDictionary<string, Hotkey> openra)
		{
			if (openra.Keys.All(name => Same(keys[name], defaults[name])))
				return KeyLayout.Original;

			if (openra.All(kv => Same(keys[kv.Key], kv.Value)))
				return KeyLayout.OpenRA;

			return KeyLayout.Custom;
		}

		// The engine's hotkeys never equal one with no key, not even another, but two commands without keys are alike here.
		static bool Same(Hotkey a, Hotkey b)
		{
			return a == b || (!a.IsValid() && !b.IsValid());
		}

		KeyLayout Current()
		{
			var keys = new Dictionary<string, Hotkey>();
			var defaults = new Dictionary<string, Hotkey>();
			foreach (var definition in manager.Definitions)
			{
				if (!openra.ContainsKey(definition.Name))
					continue;

				keys[definition.Name] = manager[definition.Name].GetValue();
				defaults[definition.Name] = definition.Default;
			}

			return LayoutOf(keys, defaults, openra);
		}

		// The panel's list writes each key on its button once, so a choice rewrites the buttons as the engine's reset does.
		void Choose(KeyLayout layout)
		{
			foreach (var definition in manager.Definitions)
			{
				if (!openra.TryGetValue(definition.Name, out var key))
					continue;

				// The engine saves a key that isn't its command's default, and two without keys are unequal to it.
				var chosen = layout == KeyLayout.OpenRA ? key : definition.Default;
				if (!Same(manager[definition.Name].GetValue(), chosen))
					manager.Set(definition.Name, chosen);

				var button = panel.GetOrNull(definition.Name)?.GetOrNull<ButtonWidget>("HOTKEY");
				if (button != null)
					WidgetUtils.TruncateButtonToTooltip(button, chosen.DisplayString());
			}

			Game.Settings.Save();
		}

		static Dictionary<string, Hotkey> ReadLayout(ModData modData, string file, string layout)
		{
			var keys = new Dictionary<string, Hotkey>();
			var yaml = MiniYaml.FromStream(modData.DefaultFileSystem.Open(file), file);
			var node = yaml.FirstOrDefault(n => n.Key == layout)
				?? throw new YamlException($"{file} lists no key layout {layout}.");

			foreach (var entry in node.Value.Nodes)
			{
				if (!modData.Hotkeys.Definitions.Any(d => d.Name == entry.Key))
					throw new YamlException($"{file}: the layout {layout} names {entry.Key}, which is no hotkey.");

				keys[entry.Key] = FieldLoader.GetValue<Hotkey>(entry.Key, entry.Value.Value);
			}

			return keys;
		}
	}
}
