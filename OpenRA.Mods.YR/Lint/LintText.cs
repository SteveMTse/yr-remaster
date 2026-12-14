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

using OpenRA.Support;
using OpenRA.Traits;

namespace OpenRA.Mods.YR.Lint
{
	/// <summary>Names a trait and a condition in a lint's message as the rules write them.</summary>
	static class LintText
	{
		/// <summary>The info's type name without "Info", then any instance name after an @.</summary>
		public static string TraitKey(TraitInfo info)
		{
			var key = info.GetType().Name[..^"Info".Length];
			return string.IsNullOrEmpty(info.InstanceName) ? key : $"{key}@{info.InstanceName}";
		}

		/// <summary>The expression's text in quotes, or "empty" if the rules give none.</summary>
		public static string ExpressionText(BooleanExpression expression)
		{
			return expression == null ? "empty" : $"'{expression.Expression}'";
		}
	}
}
