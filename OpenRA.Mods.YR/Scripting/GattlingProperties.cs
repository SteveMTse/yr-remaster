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
	[ScriptPropertyGroup("Combat")]
	public class GattlingProperties : ScriptActorProperties, Requires<GattlingInfo>
	{
		readonly Gattling gattling;

		public GattlingProperties(ScriptContext context, Actor self)
			: base(context, self)
		{
			gattling = self.Trait<Gattling>();
		}

		// Scripts can't read an actor's conditions, which a test of when a gattling changes stage needs.
		[Desc("The gattling's stage, counted from one.")]
		public int GattlingStage => gattling.Stage;
	}
}
