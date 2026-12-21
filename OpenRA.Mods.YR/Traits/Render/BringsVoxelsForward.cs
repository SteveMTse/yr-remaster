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
using OpenRA.Primitives;
using OpenRA.Traits;

namespace OpenRA.Mods.YR.Traits.Render
{
	[Desc("Draws the actor's voxels at least as near to the viewer as a point in front of its middle. A building's sprite",
		"has the depth of its front walls, so it would hide a voxel turret that stands on it.")]
	public class BringsVoxelsForwardInfo : TraitInfo, IRenderActorPreviewVoxelsInfo, Requires<RenderVoxelsInfo>
	{
		[FieldLoader.Require]
		[Desc("How far in front of the actor's middle the point is. A building's front corner is 362 in front of its middle",
			"for each cell of its width and each of its depth.")]
		public readonly WDist Distance = WDist.Zero;

		public override object Create(ActorInitializer init) { return new BringsVoxelsForward(init.Self, this); }

		public IEnumerable<ModelAnimation> RenderPreviewVoxels(IModelCache cache, ActorPreviewInitializer init,
			RenderVoxelsInfo rv, string image, Func<WRot> orientation, int facings, PaletteReference p)
		{
			yield return PointBehind();
		}

		/// <summary>
		/// An empty model as far behind the actor's middle as its voxels are to come forward, since the engine brings an
		/// actor's voxels forward by as much as the furthest of them reaches back. North and down by the same distance is
		/// the same place on the screen, so it changes nothing but their depth.
		/// </summary>
		public ModelAnimation PointBehind()
		{
			var offset = new WVec(0, -Distance.Length, -Distance.Length);
			return new ModelAnimation(new EmptyModel(), () => offset, () => WRot.None, () => false, () => 0, false);
		}

		sealed class EmptyModel : IModel
		{
			static readonly float[] Point = { 0, 0, 0 };
			static readonly float[] NoBounds = { 0, 0, 0, 0, 0, 0 };

			uint IModel.Frames => 1;
			uint IModel.Sections => 0;
			float[] IModel.Size => Point;
			Rectangle IModel.AggregateBounds => Rectangle.Empty;

			float[] IModel.Bounds(uint frame) { return NoBounds; }

			float[] IModel.TransformationMatrix(uint section, uint frame)
			{
				throw new InvalidOperationException("An empty model has no sections.");
			}

			ModelRenderData IModel.RenderData(uint section)
			{
				throw new InvalidOperationException("An empty model has no sections.");
			}
		}
	}

	public class BringsVoxelsForward
	{
		public BringsVoxelsForward(Actor self, BringsVoxelsForwardInfo info)
		{
			self.Trait<RenderVoxels>().Add(info.PointBehind());
		}
	}
}
