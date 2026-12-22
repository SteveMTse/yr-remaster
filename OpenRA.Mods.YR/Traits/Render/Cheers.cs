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

using System.Collections.Generic;
using System.Linq;
using OpenRA.Graphics;
using OpenRA.Mods.Common.Traits;
using OpenRA.Mods.Common.Traits.Render;
using OpenRA.Primitives;
using OpenRA.Traits;

namespace OpenRA.Mods.YR.Traits
{
	[Desc("Lets the soldier cheer. Whichever of its bodies is drawn otherwise, it is drawn cheering then, until it has done so",
		"once or has something to do.")]
	public class CheersInfo : ConditionalTraitInfo, Requires<RenderSpritesInfo>, Requires<IFacingInfo>
	{
		[Desc("The sequence that shows it. A soldier whose image has none doesn't cheer.")]
		public readonly string Sequence = "cheer";

		public override object Create(ActorInitializer init) { return new Cheers(init.Self, this); }
	}

	public class Cheers : ConditionalTrait<CheersInfo>, ITick, IRenderModifier
	{
		readonly RenderSprites sprites;
		readonly Animation animation;
		bool isCheering;

		public Cheers(Actor self, CheersInfo info)
			: base(info)
		{
			sprites = self.Trait<RenderSprites>();
			animation = new Animation(self.World, sprites.GetImage(self), RenderSprites.MakeFacingFunc(self));
		}

		/// <summary>Has the soldier cheer once.</summary>
		public void Cheer()
		{
			if (IsTraitDisabled || !animation.HasSequence(Info.Sequence))
				return;

			isCheering = true;
			animation.PlayThen(Info.Sequence, () => isCheering = false);
		}

		protected override void TraitDisabled(Actor self)
		{
			isCheering = false;
		}

		void ITick.Tick(Actor self)
		{
			isCheering &= self.IsIdle;
			if (isCheering)
				animation.Tick();
		}

		IEnumerable<IRenderable> IRenderModifier.ModifyRender(Actor self, WorldRenderer wr, IEnumerable<IRenderable> r)
		{
			// Whatever hides the soldier, such as the shroud, hides it cheering too.
			if (!isCheering || !r.Any())
				return r;

			var palette = sprites.Info.Palette ?? sprites.Info.PlayerPalette + self.Owner.InternalName;
			return animation.Render(self.CenterPosition, wr.Palette(palette));
		}

		IEnumerable<Rectangle> IRenderModifier.ModifyScreenBounds(Actor self, WorldRenderer wr, IEnumerable<Rectangle> bounds)
		{
			return bounds;
		}
	}
}
