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

using OpenRA.Graphics;
using OpenRA.Mods.Common.Traits;
using OpenRA.Mods.Common.Traits.Render;
using OpenRA.Traits;

namespace OpenRA.Mods.YR.Traits.Render
{
	[Desc("Draws an overlay that goes up while the trait is enabled, stays up, and comes down again once it is disabled,",
		"as a tank bunker's walls do. It turns round at whatever height it has reached, and isn't drawn once it is down.")]
	public class WithRaisedOverlayInfo : ConditionalTraitInfo, Requires<RenderSpritesInfo>
	{
		[FieldLoader.Require]
		[SequenceReference]
		[Desc("The overlay on its way up. Its last frame is held while it is up, and it plays backwards on its way down.",
			"The sequence that a damage state puts in its place must have as many frames.")]
		public readonly string Sequence = null;

		public override object Create(ActorInitializer init) { return new WithRaisedOverlay(init.Self, this); }
	}

	public class WithRaisedOverlay : ConditionalTrait<WithRaisedOverlayInfo>, INotifyDamageStateChanged
	{
		readonly Animation overlay;

		public WithRaisedOverlay(Actor self, WithRaisedOverlayInfo info)
			: base(info)
		{
			var renderSprites = self.Trait<RenderSprites>();
			overlay = new Animation(self.World, renderSprites.GetImage(self));
			overlay.PlayFetchDirection(RenderSprites.NormalizeSequence(overlay, self.GetDamageState(), info.Sequence),
				() => NextStep(!IsTraitDisabled, overlay.CurrentFrame, overlay.CurrentSequence.Length));

			renderSprites.Add(new AnimationWithOffset(overlay, null,
				() => IsTraitDisabled && overlay.CurrentFrame == 0,
				p => RenderUtils.ZOffsetFromCenter(self, p, 1)));
		}

		/// <summary>The step from a frame to the next: 1 up, -1 down, or 0 at the top or the bottom.</summary>
		public static int NextStep(bool isRaised, int frame, int length)
		{
			if (isRaised)
				return frame < length - 1 ? 1 : 0;

			return frame > 0 ? -1 : 0;
		}

		void INotifyDamageStateChanged.DamageStateChanged(Actor self, AttackInfo e)
		{
			overlay.ReplaceAnim(RenderSprites.NormalizeSequence(overlay, e.DamageState, overlay.CurrentSequence.Name));
		}
	}
}
