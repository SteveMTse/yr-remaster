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
using System.Reflection;
using OpenRA.Mods.Common.Widgets;
using OpenRA.Mods.Common.Widgets.Logic;
using OpenRA.Widgets;

namespace OpenRA.Mods.YR.Widgets.Logic
{
	/// <summary>
	/// On iOS, hides the input settings that the host gives the engine at each start, which the touch gestures need
	/// (platform/ios/YRHost/Program.cs), and gives them those values back when its window closes, as the settings'
	/// reset can change them (docs/design/adaptive-ui.md). It follows the logic that loads the settings on the window's
	/// widget.
	/// </summary>
	public class ForcedInputSettingsLogic : ChromeLogic
	{
		readonly GameSettings settings;
		readonly FieldInfo[] forced = Array.Empty<FieldInfo>();
		readonly object[] values = Array.Empty<object>();

		[ObjectCreator.UseCtor]
		public ForcedInputSettingsLogic(Widget widget, Dictionary<string, MiniYaml> logicArgs)
			: this(widget, logicArgs, OperatingSystem.IsIOS(), Game.Settings.Game) { }

		public ForcedInputSettingsLogic(
			Widget widget, Dictionary<string, MiniYaml> logicArgs, bool hostForcesInput, GameSettings settings)
		{
			this.settings = settings;

			// Its arguments are checked on every platform, so that a mistake in them shows on the Mac too.
			var forcedWidgets = Keys(logicArgs["ForcedInputWidgets"]).Select(id => widget.Get(id)).ToArray();
			var forcedSettings = logicArgs.TryGetValue("ForcedInputSettings", out var names)
				? Keys(names)
					.Select(name => typeof(GameSettings).GetField(name)
						?? throw new InvalidOperationException($"{nameof(GameSettings)} has no setting {name}"))
					.ToArray()
				: Array.Empty<FieldInfo>();

			if (!hostForcesInput)
				return;

			var lists = new List<ScrollPanelWidget>();
			foreach (var hidden in forcedWidgets)
			{
				hidden.IsVisible = () => false;
				var list = ListOf(hidden);
				if (list != null && !lists.Contains(list))
					lists.Add(list);
			}

			// The settings' logics lay their lists out once, from what was visible then.
			foreach (var list in lists)
				SettingsUtils.AdjustSettingsScrollPanelLayout(list);

			forced = forcedSettings;
			values = forced.Select(f => f.GetValue(settings)).ToArray();
		}

		static IEnumerable<string> Keys(MiniYaml list) => list.Nodes.Select(n => n.Key);

		static ScrollPanelWidget ListOf(Widget widget)
		{
			for (var parent = widget.Parent; parent != null; parent = parent.Parent)
				if (parent is ScrollPanelWidget list)
					return list;

			return null;
		}

		protected override void Dispose(bool disposing)
		{
			if (disposing)
				for (var i = 0; i < forced.Length; i++)
					forced[i].SetValue(settings, values[i]);

			base.Dispose(disposing);
		}
	}
}
