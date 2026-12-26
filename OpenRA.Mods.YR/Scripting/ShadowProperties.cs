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

using OpenRA.Scripting;

namespace OpenRA.Mods.YR.Scripting
{
	[ScriptPropertyGroup("General")]
	public class ShadowProperties : ScriptActorProperties
	{
		public ShadowProperties(ScriptContext context, Actor self)
			: base(context, self) { }

		[Desc("How far below the actor its shadow falls: its height above the surface beneath it, the ground or a bridge's deck.",
			"For test maps: it is the drawing's, which a mission's logic should not depend on.")]
		public int ShadowDepth => Self.World.DistanceAboveShadowSurface(Self.CenterPosition).Length;
	}
}
