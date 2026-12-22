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
using OpenRA.Graphics;
using OpenRA.Mods.Cnc.Traits.Render;
using OpenRA.Mods.Common.Graphics;
using OpenRA.Mods.Common.Traits;
using OpenRA.Traits;

namespace OpenRA.Mods.YR.Traits.Render
{
	[Desc("Renders a voxel that turns about the actor's middle all the time, whatever the actor does.")]
	public class WithSpinningVoxelInfo : ConditionalTraitInfo, IRenderActorPreviewVoxelsInfo, Requires<RenderVoxelsInfo>
	{
		[Desc("Voxel sequence name to use.")]
		public readonly string Sequence = "turret";

		[FieldLoader.Require]
		[Desc("How far the voxel turns each tick.")]
		public readonly WAngle TurnSpeed = default;

		[Desc("Defines if the voxel should have a shadow.")]
		public readonly bool ShowShadow = true;

		public override object Create(ActorInitializer init) { return new WithSpinningVoxel(init.Self, this); }

		public IEnumerable<ModelAnimation> RenderPreviewVoxels(IModelCache cache, ActorPreviewInitializer init,
			RenderVoxelsInfo rv, string image, Func<WRot> orientation, int facings, PaletteReference p)
		{
			if (!EnabledByDefault)
				yield break;

			var body = init.Actor.TraitInfo<BodyOrientationInfo>();
			yield return new ModelAnimation(cache.GetModelSequence(image, Sequence), () => WVec.Zero,
				() => body.QuantizeOrientation(orientation(), facings), () => false, () => 0, ShowShadow);
		}
	}

	public class WithSpinningVoxel : ConditionalTrait<WithSpinningVoxelInfo>
	{
		public WithSpinningVoxel(Actor self, WithSpinningVoxelInfo info)
			: base(info)
		{
			var body = self.Trait<BodyOrientation>();
			var voxels = self.Trait<RenderVoxels>();
			var model = voxels.Renderer.ModelCache.GetModelSequence(voxels.Image, info.Sequence);

			// The world's clock stops with a paused game, and the voxel with it.
			WRot Spin() => WRot.FromYaw(new WAngle(self.World.WorldTick * info.TurnSpeed.Angle));
			voxels.Add(new ModelAnimation(model, () => WVec.Zero,
				() => Spin().Rotate(body.QuantizeOrientation(self.Orientation)), () => IsTraitDisabled, () => 0, info.ShowShadow));
		}
	}
}
