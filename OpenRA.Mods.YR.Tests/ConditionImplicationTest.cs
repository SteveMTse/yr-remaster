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
using NUnit.Framework;
using OpenRA.Mods.YR.Lint;
using OpenRA.Support;

namespace OpenRA.Mods.YR.Tests
{
	[TestFixture]
	public class ConditionImplicationTest
	{
		const string Frozen = "frozen";
		const string LowPower = "lowpower";

		// Names enough conditions to reach the helper's limit on the combinations it tries.
		static string Disjunction(int count)
		{
			var names = new string[count];
			for (var i = 0; i < count; i++)
				names[i] = "c" + (i + 1);

			return string.Join(" || ", names);
		}

		[Test]
		public void TheConditionAloneHolds()
		{
			Assert.That(ConditionImplication.HoldsWhile(new BooleanExpression(Frozen), Frozen), Is.True);
		}

		[Test]
		public void ADisjunctionWithTheConditionHolds()
		{
			Assert.That(ConditionImplication.HoldsWhile(new BooleanExpression("frozen || lowpower"), Frozen), Is.True);
		}

		[Test]
		public void AnotherConditionAloneNeitherHoldsNorFails()
		{
			Assert.Multiple(() =>
			{
				Assert.That(ConditionImplication.HoldsWhile(new BooleanExpression(LowPower), Frozen), Is.False);
				Assert.That(ConditionImplication.FailsWhile(new BooleanExpression(LowPower), Frozen), Is.False);
			});
		}

		[Test]
		public void AConjunctionWithAnotherConditionDoesNotHold()
		{
			Assert.That(ConditionImplication.HoldsWhile(new BooleanExpression("frozen && lowpower"), Frozen), Is.False);
		}

		[Test]
		public void TheConditionNegatedFails()
		{
			Assert.That(ConditionImplication.FailsWhile(new BooleanExpression("!frozen"), Frozen), Is.True);
		}

		[Test]
		public void AConjunctionOfNegationsFails()
		{
			Assert.That(ConditionImplication.FailsWhile(new BooleanExpression("!frozen && !lowpower"), Frozen), Is.True);
		}

		[Test]
		public void ADisjunctionOfNegationsDoesNotFail()
		{
			Assert.That(ConditionImplication.FailsWhile(new BooleanExpression("!lowpower || !frozen"), Frozen), Is.False);
		}

		[Test]
		public void ANullExpressionNeitherHoldsNorFails()
		{
			Assert.Multiple(() =>
			{
				Assert.That(ConditionImplication.HoldsWhile(null, Frozen), Is.False);
				Assert.That(ConditionImplication.FailsWhile(null, Frozen), Is.False);
			});
		}

		[Test]
		public void TrueHoldsAndFalseFails()
		{
			Assert.Multiple(() =>
			{
				Assert.That(ConditionImplication.HoldsWhile(new BooleanExpression("true"), Frozen), Is.True);
				Assert.That(ConditionImplication.FailsWhile(new BooleanExpression("true"), Frozen), Is.False);
				Assert.That(ConditionImplication.HoldsWhile(new BooleanExpression("false"), Frozen), Is.False);
				Assert.That(ConditionImplication.FailsWhile(new BooleanExpression("false"), Frozen), Is.True);
			});
		}

		[Test]
		public void ATautologyHoldsThoughItDoesNotNameTheCondition()
		{
			Assert.That(ConditionImplication.HoldsWhile(new BooleanExpression("lowpower || !lowpower"), Frozen), Is.True);
		}

		[Test]
		public void ANullOrEmptyConditionThrows()
		{
			var expression = new BooleanExpression("frozen || lowpower");

			Assert.Multiple(() =>
			{
				Assert.Throws<ArgumentException>(() => ConditionImplication.HoldsWhile(expression, null));
				Assert.Throws<ArgumentException>(() => ConditionImplication.FailsWhile(expression, null));
				Assert.Throws<ArgumentException>(() => ConditionImplication.HoldsWhile(expression, string.Empty));
				Assert.Throws<ArgumentException>(() => ConditionImplication.FailsWhile(expression, string.Empty));
			});
		}

		[Test]
		public void AnExpressionNamingTooManyConditionsThrows()
		{
			var tooMany = new BooleanExpression(Disjunction(17));
			var allowed = new BooleanExpression(Disjunction(16));

			Assert.Multiple(() =>
			{
				Assert.Throws<ArgumentException>(() => ConditionImplication.HoldsWhile(tooMany, Frozen));
				Assert.Throws<ArgumentException>(() => ConditionImplication.FailsWhile(tooMany, Frozen));
			});

			Assert.That(ConditionImplication.HoldsWhile(allowed, "c1"), Is.True);
		}
	}
}
