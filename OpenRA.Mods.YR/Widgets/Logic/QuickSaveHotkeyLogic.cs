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
using OpenRA.Mods.Common.Lint;
using OpenRA.Mods.Common.Widgets.Logic;
using OpenRA.Widgets;

namespace OpenRA.Mods.YR.Widgets.Logic
{
	/// <summary>
	/// Saves the game at a key, as a new save beside the others, where the in-game menu's Save would ask for a name (D-416).
	/// After upstream OpenRA's QuickSaveHotkeyLogic.
	/// </summary>
	[ChromeLogicArgsHotkeys("QuickSaveKey")]
	public class QuickSaveHotkeyLogic : SingleHotkeyBaseLogic
	{
		const string Prefix = "quicksave-";

		readonly World world;

		[ObjectCreator.UseCtor]
		public QuickSaveHotkeyLogic(Widget widget, ModData modData, World world, Dictionary<string, MiniYaml> logicArgs)
			: base(widget, modData, "QuickSaveKey", "GLOBAL_KEYHANDLER", logicArgs)
		{
			this.world = world;
		}

		protected override bool OnHotkeyActivated(KeyInput e)
		{
			// Only where the in-game menu offers Save.
			if (world.Type != WorldType.Regular || world.IsReplay || world.IsLoadingGameSave
				|| !world.LobbyInfo.GlobalSettings.GameSavesEnabled
				|| !world.Players.Any(p => p.Playable && p.WinState == WinState.Undefined))
				return false;

			world.RequestGameSave(GameSaveFiles.TimestampedName(Prefix, DateTime.Now));
			return true;
		}
	}
}
