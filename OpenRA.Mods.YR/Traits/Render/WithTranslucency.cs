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
using OpenRA.Primitives;
using OpenRA.Traits;

namespace OpenRA.Mods.YR.Traits.Render
{
	[Desc("Draws the actor see-through, with nothing else changed: unlike Cloak, it hides the actor from no one.")]
	public class WithTranslucencyInfo : ConditionalTraitInfo
	{
		[Desc("How opaque to draw the actor: 0 is invisible and 1 is as usual. Decorations, such as selection boxes, are",
			"drawn as usual.")]
		public readonly float Alpha = 0.5f;

		public override object Create(ActorInitializer init) { return new WithTranslucency(this); }

		public override void RulesetLoaded(Ruleset rules, ActorInfo ai)
		{
			base.RulesetLoaded(rules, ai);

			if (Alpha < 0 || Alpha > 1)
				throw new YamlException($"{ai.Name}: {nameof(Alpha)} must be from 0 to 1, but was {Alpha}.");
		}
	}

	public class WithTranslucency : ConditionalTrait<WithTranslucencyInfo>, IRenderModifier
	{
		public WithTranslucency(WithTranslucencyInfo info)
			: base(info) { }

		IEnumerable<IRenderable> IRenderModifier.ModifyRender(Actor self, WorldRenderer wr, IEnumerable<IRenderable> r)
		{
			if (IsTraitDisabled)
				return r;

			// Multiplies rather than sets, so that an actor another modifier already draws see-through stays fainter.
			return r.Select(renderable => !renderable.IsDecoration && renderable is IModifyableRenderable modifyable
				? modifyable.WithAlpha(modifyable.Alpha * Info.Alpha)
				: renderable);
		}

		IEnumerable<Rectangle> IRenderModifier.ModifyScreenBounds(Actor self, WorldRenderer wr, IEnumerable<Rectangle> bounds)
		{
			return bounds;
		}
	}
}
