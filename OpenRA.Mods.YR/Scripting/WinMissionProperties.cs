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

using OpenRA.Mods.YR.Traits;
using OpenRA.Scripting;
using OpenRA.Traits;

namespace OpenRA.Mods.YR.Scripting
{
	[ScriptPropertyGroup("Cheats")]
	public class WinMissionProperties : ScriptPlayerProperties, Requires<WinMissionCheatInfo>
	{
		readonly WinMissionCheat cheat;

		public WinMissionProperties(ScriptContext context, Player player)
			: base(context, player)
		{
			cheat = player.PlayerActor.Trait<WinMissionCheat>();
		}

		[Desc("Win the mission at once, as the cheat does, whether or not the game allows cheats.",
			"Nothing happens once the mission has ended.")]
		public void WinMission()
		{
			cheat.Win();
		}
	}
}
