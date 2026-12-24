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
	public class GodModeProperties : ScriptPlayerProperties, Requires<GodModeCheatInfo>
	{
		readonly GodModeCheat cheat;

		public GodModeProperties(ScriptContext context, Player player)
			: base(context, player)
		{
			cheat = player.PlayerActor.Trait<GodModeCheat>();
		}

		[Desc("Whether weapons spare the player's units and buildings, as the cheat god mode has them.",
			"A script sets it whether or not the game allows cheats.")]
		public bool GodMode
		{
			get => cheat.Enabled;
			set => cheat.Enabled = value;
		}
	}
}
