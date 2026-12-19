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

using OpenRA.Mods.YR.Traits;
using OpenRA.Scripting;
using OpenRA.Traits;

namespace OpenRA.Mods.YR.Scripting
{
	[ScriptPropertyGroup("Movement")]
	public class TractableProperties : ScriptActorProperties, Requires<TractableInfo>
	{
		readonly Tractable tractable;

		public TractableProperties(ScriptContext context, Actor self)
			: base(context, self)
		{
			tractable = self.Trait<Tractable>();
		}

		[Desc("Whether a tractor beam has lifted the vehicle and it hasn't come down again yet.")]
		public bool IsLifted => tractable.IsLifted;

		[Desc("The actor whose tractor beam holds the vehicle, or nil while none does.")]
		public Actor LiftedBy => tractable.Holder;
	}
}
