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
using OpenRA.Primitives;
using OpenRA.Traits;

namespace OpenRA.Mods.YR.Traits
{
	[Desc("Has a mission forget where the player explored the map by their own means as a spy darkens it by getting into",
		"this building of theirs, which `InfiltrateForExploration` has the engine do (docs/design/mission-player.md). Does",
		"nothing in a game without MissionTriggers.")]
	public class MissionRadarInfo : TraitInfo
	{
		[FieldLoader.Require]
		[Desc("The `TargetTypes` from `Targetable` of those who darken the map by getting in, as the building's",
			"`InfiltrateForExploration` has them.")]
		public readonly BitSet<TargetableType> Types = default;

		public override object Create(ActorInitializer init) { return new MissionRadar(this); }
	}

	public class MissionRadar : INotifyInfiltrated
	{
		readonly MissionRadarInfo info;

		public MissionRadar(MissionRadarInfo info)
		{
			this.info = info;
		}

		void INotifyInfiltrated.Infiltrated(Actor self, Actor infiltrator, BitSet<TargetableType> types)
		{
			// The engine darkens the map of the building's owner, which is the player's only where the building is theirs.
			var mission = self.World.WorldActor.TraitOrDefault<MissionTriggers>();
			if (mission == null || self.Owner != mission.Human || !info.Types.Overlaps(types))
				return;

			// As the engine, which leaves the map as it is while a satellite of the player's or an ally's watches it.
			foreach (var prevents in self.Owner.PlayerActor.TraitsImplementing<IPreventsShroudReset>())
				if (prevents.PreventShroudReset(self))
					return;

			mission.Discovery.Darken(self.World.Map.ProjectedCells);
		}
	}
}
