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

using OpenRA.Mods.Common.Traits;
using OpenRA.Scripting;
using OpenRA.Traits;

namespace OpenRA.Mods.YR.Scripting
{
	[ScriptPropertyGroup("Movement")]
	public class HarvesterFullnessProperties : ScriptActorProperties, Requires<HarvesterInfo>
	{
		readonly Harvester harvester;

		public HarvesterFullnessProperties(ScriptContext context, Actor self)
			: base(context, self)
		{
			harvester = self.Trait<Harvester>();
		}

		// The engine gives scripts no way to see what a harvester carries, which a test of when it harvests needs.
		[Desc("How full the harvester is, as a percentage of what it can carry.")]
		public int Fullness => harvester.Fullness;
	}
}
