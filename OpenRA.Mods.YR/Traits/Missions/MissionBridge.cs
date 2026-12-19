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

using System.Linq;
using OpenRA.Mods.Common.Traits;
using OpenRA.Mods.YR.Missions;
using OpenRA.Traits;

namespace OpenRA.Mods.YR.Traits
{
	[Desc("Tells a mission's triggers when the actor falls, as a bridge over the cells of its footprint. Does nothing in a",
		"game without MissionTriggers.")]
	public class MissionBridgeInfo : TraitInfo<MissionBridge>, Requires<BuildingInfo> { }

	public class MissionBridge : INotifyKilled
	{
		void INotifyKilled.Killed(Actor self, AttackInfo e)
		{
			var mission = self.World.WorldActor.TraitOrDefault<MissionTriggers>();
			var cells = self.Info.TraitInfo<BuildingInfo>().Tiles(self.Location).ToArray();
			mission?.State.RaiseAt(cells, new MissionMoment(
				Occurrence.BridgeDestroyed, source: e.Attacker, sourceOwner: e.Attacker.Owner));
		}
	}
}
