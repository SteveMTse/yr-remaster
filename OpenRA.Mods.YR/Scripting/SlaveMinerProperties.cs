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
	[ScriptPropertyGroup("Harvester")]
	public class SlaveMinerProperties : ScriptActorProperties, Requires<SlaveMinerParentInfo>
	{
		readonly SlaveMinerParent miner;

		public SlaveMinerProperties(ScriptContext context, Actor self)
			: base(context, self)
		{
			miner = self.Trait<SlaveMinerParent>();
		}

		// The engine gives scripts no way to see a spawner's children, which a test of what becomes of slaves needs.
		[Desc("The slave miner's slaves now, whether inside it or out.")]
		public Actor[] Slaves => miner.Slaves();
	}
}
