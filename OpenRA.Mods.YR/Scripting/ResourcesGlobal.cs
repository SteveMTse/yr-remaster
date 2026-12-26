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
using OpenRA.Mods.Common.Traits;
using OpenRA.Scripting;

namespace OpenRA.Mods.YR.Scripting
{
	// For test maps that lay ore and watch it grow (D-414). The engine's scripts can't see a cell's resources.
	[ScriptGlobal("Resources")]
	public class ResourcesGlobal : ScriptGlobal
	{
		readonly IResourceLayer resources;

		public ResourcesGlobal(ScriptContext context)
			: base(context)
		{
			resources = context.World.WorldActor.Trait<IResourceLayer>();
		}

		[Desc("The type of resource in the cell, or an empty string for none.")]
		public string TypeAt(CPos cell)
		{
			return resources.GetResource(cell).Type ?? "";
		}

		[Desc("How dense the resource in the cell is, or 0 for none.")]
		public int DensityAt(CPos cell)
		{
			return resources.GetResource(cell).Density;
		}

		[Desc("Lays the resource in the empty cell, as dense as given or as dense as it gets, if it may lie there; returns",
			"how dense it is then, or 0 where it may not lie.")]
		public int Lay(string type, CPos cell, int density)
		{
			resources.ClearResources(cell);

			// The layer makes a new patch a step dense before it adds to it.
			resources.AddResource(type, cell, Math.Max(density, 1) - 1);
			return resources.GetResource(cell).Density;
		}
	}
}
