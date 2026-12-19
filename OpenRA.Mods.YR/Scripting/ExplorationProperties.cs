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

using OpenRA.Scripting;

namespace OpenRA.Mods.YR.Scripting
{
	[ScriptPropertyGroup("Map")]
	public class ExplorationProperties : ScriptPlayerProperties
	{
		public ExplorationProperties(ScriptContext context, Player player)
			: base(context, player) { }

		[Desc("True when the player has explored the cell: it sees the cell now, or has seen it since its map was last reset.")]
		public bool HasExplored(CPos cell)
		{
			return Player.Shroud.IsExplored(cell);
		}
	}
}
