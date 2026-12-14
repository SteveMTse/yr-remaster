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
using System.Linq;
using OpenRA.Support;

namespace OpenRA.Mods.YR.Lint
{
	/// <summary>
	/// Evaluates a <see cref="BooleanExpression"/> for every combination of the conditions it names,
	/// so the rules can be checked for what they imply while a single condition is granted.
	/// </summary>
	public static class ConditionImplication
	{
		const int MaxOtherConditions = 16;

		/// <summary>
		/// True if the expression is true for every combination of the other conditions it names,
		/// while the given condition is granted.
		/// </summary>
		public static bool HoldsWhile(BooleanExpression expression, string condition)
		{
			return AlwaysEvaluatesTo(expression, condition, true);
		}

		/// <summary>
		/// True if the expression is false for every combination of the other conditions it names,
		/// while the given condition is granted.
		/// </summary>
		public static bool FailsWhile(BooleanExpression expression, string condition)
		{
			return AlwaysEvaluatesTo(expression, condition, false);
		}

		static bool AlwaysEvaluatesTo(BooleanExpression expression, string condition, bool expected)
		{
			if (string.IsNullOrEmpty(condition))
				throw new ArgumentException("The condition to check must be named.", nameof(condition));

			if (expression == null)
				return false;

			var others = OtherConditions(expression, condition);
			var symbols = new Dictionary<string, int> { [condition] = 1 };
			var combinations = 1 << others.Count;
			for (var combination = 0; combination < combinations; combination++)
			{
				// The rules read a condition only as granted or not, so each of the others is one bit.
				for (var i = 0; i < others.Count; i++)
					symbols[others[i]] = (combination >> i) & 1;

				if (expression.Evaluate(symbols) != expected)
					return false;
			}

			return true;
		}

		static List<string> OtherConditions(BooleanExpression expression, string condition)
		{
			var others = expression.Variables.Distinct().Where(v => v != condition).ToList();
			if (others.Count > MaxOtherConditions)
				throw new ArgumentException(
					$"The expression '{expression.Expression}' names too many conditions to check every combination.",
					nameof(expression));

			return others;
		}
	}
}
