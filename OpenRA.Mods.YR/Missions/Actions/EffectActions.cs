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
using OpenRA.Mods.Common.Effects;
using OpenRA.Mods.Common.Traits;
using OpenRA.Mods.YR.Traits;
using OpenRA.Traits;

namespace OpenRA.Mods.YR.Missions
{
	[Desc("Plays one of the original's animations once at a waypoint, with the sound that it starts with.")]
	public sealed class PlayAnimationAction : PlaceAction
	{
		/// <summary>The name of an animation's one sequence.</summary>
		public const string Sequence = "idle";

		[FieldLoader.Require]
		[MissionReference(MissionPart.Animation)]
		[Desc("The animation: an image of the mission's sequences.")]
		public readonly string Animation = null;

		[MissionReference(MissionPart.Sound)]
		[Desc("The sound that the animation starts with, if it has one.")]
		public readonly string Sound = null;

		protected override void Act(CPos cell, MissionTriggers mission)
		{
			var world = mission.World;
			world.AddFrameEndTask(w => w.Add(new SpriteEffect(
				w.Map.CenterOfCell(cell), w, Animation, Sequence, mission.Info.AnimationPalette)));

			if (Sound != null)
				mission.Sounds.PlayOnceAt(Sound, cell);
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

	[Desc("Something blows up at a waypoint. The original says by which of its weapons, but only as a number in a list that its",
		"engine makes; ours is the same for all.")]
	public sealed class ExplosionAction : PlaceAction
	{
		protected override void Act(CPos cell, MissionTriggers mission)
		{
			var world = mission.World;
			mission.Info.Explosion.Impact(Target.FromPos(world.Map.CenterOfCell(cell)), world.WorldActor);
		}
	}

	[Desc("The burn marks and craters that the player has seen the ground of are gone.")]
	public sealed class ClearSmudgesAction : MissionAction
	{
		public override void Run(MissionTrigger trigger)
		{
			// A mark under the shroud is only taken away once it is seen, and until then is looked at for every picture.
			var mission = trigger.Mission;
			var seen = mission.World.Map.AllCells.Where(mission.Human.Shroud.IsExplored).ToList();
			foreach (var layer in mission.World.WorldActor.TraitsImplementing<SmudgeLayer>())
				foreach (var cell in seen)
					layer.RemoveSmudge(cell);
		}
	}

	[Desc("Puts one of the original's particle systems at a waypoint (docs/design/mission-particles.md).")]
	public sealed class PlayParticlesAction : PlaceAction
	{
		[FieldLoader.Require]
		[MissionReference(MissionPart.ParticleSystem)]
		[Desc("The system: an actor whose rules make it one.")]
		public readonly string Particles = null;

		protected override void Act(CPos cell, MissionTriggers mission)
		{
			PutOwnerless(mission, Particles, cell);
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
			PutOwnerless(mission, mission.Info.Crates[Crate], cell);
		}
	}
}
