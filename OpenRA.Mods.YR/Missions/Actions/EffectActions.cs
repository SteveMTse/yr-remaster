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

using OpenRA.Mods.Common.Effects;
using OpenRA.Mods.YR.Traits;
using OpenRA.Primitives;
using OpenRA.Traits;

namespace OpenRA.Mods.YR.Missions
{
	[Desc("Plays one of the original's animations once at a waypoint.")]
	public sealed class PlayAnimationAction : PlaceAction
	{
		/// <summary>The name of an animation's one sequence.</summary>
		public const string Sequence = "idle";

		[FieldLoader.Require]
		[MissionReference(MissionPart.Animation)]
		[Desc("The animation: an image of the mission's sequences.")]
		public readonly string Animation = null;

		protected override void Act(CPos cell, MissionTriggers mission)
		{
			var world = mission.World;
			world.AddFrameEndTask(w => w.Add(new SpriteEffect(
				w.Map.CenterOfCell(cell), w, Animation, Sequence, mission.Info.AnimationPalette)));
		}
	}

	[Desc("A blast hurts whatever is at a waypoint.")]
	public sealed class Damage100Action : PlaceAction
	{
		protected override void Act(CPos cell, MissionTriggers mission)
		{
			var world = mission.World;
			mission.Info.Blast.Impact(Target.FromPos(world.Map.CenterOfCell(cell)), world.WorldActor);
		}
	}

	[Desc("Puts a crate on a waypoint.")]
	public sealed class CreateCrateAction : PlaceAction
	{
		[FieldLoader.Require]
		[MissionReference(MissionPart.Crate)]
		[Desc("What is in it.")]
		public readonly string Crate = null;

		protected override void Act(CPos cell, MissionTriggers mission)
		{
			var type = mission.Info.Crates[Crate];
			mission.World.AddFrameEndTask(w => w.CreateActor(type, new TypeDictionary
			{
				new LocationInit(cell),
				new OwnerInit(w.WorldActor.Owner)
			}));
		}
	}
}
