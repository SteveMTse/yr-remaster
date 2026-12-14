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

namespace OpenRA.Mods.YR.Tests
{
	/// <summary>Loads a trait's info, or an armament's, from fields as a rules file gives them.</summary>
	static class TraitYaml
	{
		/// <summary>A <typeparamref name="T"/> with the fields given, and the rest at their defaults.</summary>
		public static T Load<T>(params (string Key, string Value)[] fields) where T : new()
		{
			var nodes = new List<MiniYamlNode>(fields.Length);
			foreach (var (key, value) in fields)
				nodes.Add(new MiniYamlNode(key, value));

			return FieldLoader.Load<T>(new MiniYaml("", nodes));
		}
	}
}
