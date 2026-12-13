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
using OpenRA.Mods.Common.Traits;

namespace OpenRA.Mods.YR.Traits
{
	/// <summary>The rules check of a trait that acts on the shots of the armaments it names.</summary>
	public static class ArmamentNamesCheck
	{
		/// <summary>
		/// Refuses a name in <paramref name="names"/> that is no armament of <paramref name="ai"/>: the trait would wait
		/// for shots that never come. <paramref name="field"/> is the field that lists the names.
		/// </summary>
		public static void Require(ActorInfo ai, IEnumerable<string> names, string field)
		{
			var armaments = ai.TraitInfos<ArmamentInfo>();
			foreach (var name in names)
				if (!armaments.Any(a => a.Name == name))
					throw new YamlException($"{ai.Name} has no armament {name}, which {field} names.");
		}
	}
}
