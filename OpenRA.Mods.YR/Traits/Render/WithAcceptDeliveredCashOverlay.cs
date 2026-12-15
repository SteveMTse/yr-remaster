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
	[Desc("Plays an overlay once each time the actor accepts delivered cash, such as a unit ground in it, unless it is still",
		"playing, and grants a condition while it plays.")]
	public class WithAcceptDeliveredCashOverlayInfo : PausableConditionalTraitInfo, Requires<RenderSpritesInfo>, Requires<BodyOrientationInfo>
	{
		[SequenceReference]
		[Desc("Sequence to play once for each delivery.")]
		public readonly string Sequence = "active";

		[Desc("Position relative to the body.")]
		public readonly WVec Offset = WVec.Zero;

		[PaletteReference(nameof(IsPlayerPalette))]
		[Desc("Custom palette name.")]
		public readonly string Palette = null;

		[Desc("Custom palette is a player palette BaseName.")]
		public readonly bool IsPlayerPalette = false;

		[GrantedConditionReference]
		[Desc("Condition to grant while the overlay plays.")]
		public readonly string Condition = null;

		public override object Create(ActorInitializer init) { return new WithAcceptDeliveredCashOverlay(init.Self, this); }
	}

	public class WithAcceptDeliveredCashOverlay : PausableConditionalTrait<WithAcceptDeliveredCashOverlayInfo>, INotifyCashTransfer,
		INotifyDamageStateChanged
	{
		readonly Animation overlay;
		bool playing;
		int conditionToken = Actor.InvalidConditionToken;

		public WithAcceptDeliveredCashOverlay(Actor self, WithAcceptDeliveredCashOverlayInfo info)
			: base(info)
		{
			var rs = self.Trait<RenderSprites>();
			var body = self.Trait<BodyOrientation>();

			overlay = new Animation(self.World, rs.GetImage(self), () => IsTraitPaused);

			var anim = new AnimationWithOffset(overlay,
				() => body.LocalToWorld(info.Offset.Rotate(body.QuantizeOrientation(self.Orientation))),
				() => IsTraitDisabled || !playing,
				p => RenderUtils.ZOffsetFromCenter(self, p, 1));

			rs.Add(anim, info.Palette, info.IsPlayerPalette);
		}

		void INotifyCashTransfer.OnAcceptingCash(Actor self, Actor donor)
		{
			if (IsTraitDisabled || playing)
				return;

			playing = true;
			conditionToken = self.GrantCondition(Info.Condition);
			overlay.PlayThen(RenderSprites.NormalizeSequence(overlay, self.GetDamageState(), Info.Sequence),
				() =>
				{
					playing = false;
					RevokeCondition(self);
				});
		}

		void INotifyCashTransfer.OnDeliveringCash(Actor self, Actor acceptor) { }

		void INotifyDamageStateChanged.DamageStateChanged(Actor self, AttackInfo e)
		{
			if (!playing)
				return;

			overlay.ReplaceAnim(RenderSprites.NormalizeSequence(overlay, e.DamageState, Info.Sequence));
		}

		protected override void TraitDisabled(Actor self)
		{
			playing = false;
			RevokeCondition(self);
		}

		void RevokeCondition(Actor self)
		{
			if (conditionToken == Actor.InvalidConditionToken)
				return;

			conditionToken = self.RevokeCondition(conditionToken);
		}
	}
}
