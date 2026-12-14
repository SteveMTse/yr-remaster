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
using System.Collections.Generic;
using OpenRA.GameRules;
using OpenRA.Traits;

namespace OpenRA.Mods.YR.Tests
{
	/// <summary>
	/// Loads what a rules file describes, such as a trait's info, a weapon or a warhead, from fields as the file gives
	/// them, without a running mod.
	/// </summary>
	static class TraitYaml
	{
		/// <summary>A <typeparamref name="T"/> with the fields given, and the rest at their defaults.</summary>
		public static T Load<T>(params (string Key, string Value)[] fields) where T : new()
		{
			return FieldLoader.Load<T>(Yaml(fields));
		}

		/// <summary>
		/// An info of the type <paramref name="typeName"/> names in full, with the fields given and the rest at their
		/// defaults. A test can't refer to a type the engine keeps to itself, so it names it, and gives
		/// <paramref name="sibling"/>, any type of the same assembly.
		/// </summary>
		public static TraitInfo Load(string typeName, Type sibling, params (string Key, string Value)[] fields)
		{
			var info = Activator.CreateInstance(sibling.Assembly.GetType(typeName, throwOnError: true));
			FieldLoader.Load(info, Yaml(fields));
			return (TraitInfo)info;
		}

		/// <summary>
		/// A weapon with the fields given and <paramref name="projectile"/>, if it isn't null. Loading a projectile needs
		/// a running mod, so the projectile is set the way the weapon loader sets it.
		/// </summary>
		public static WeaponInfo Weapon(IProjectileInfo projectile, params (string Key, string Value)[] fields)
		{
			var weapon = Load<WeaponInfo>(fields);
			if (projectile != null)
				typeof(WeaponInfo).GetField(nameof(WeaponInfo.Projectile)).SetValue(weapon, projectile);

			return weapon;
		}

		static MiniYaml Yaml((string Key, string Value)[] fields)
		{
			var nodes = new List<MiniYamlNode>(fields.Length);
			foreach (var (key, value) in fields)
				nodes.Add(new MiniYamlNode(key, value));

			return new MiniYaml("", nodes);
		}
	}
}
