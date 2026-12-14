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
		public void SixteenOtherConditionsAreTheMost()
		{
			// The same expression names seventeen conditions besides the frozen one, and sixteen besides its own first.
			var expression = new BooleanExpression(Disjunction(17));

			Assert.Multiple(() =>
			{
				Assert.Throws<ArgumentException>(() => ConditionImplication.HoldsWhile(expression, Frozen));
				Assert.Throws<ArgumentException>(() => ConditionImplication.FailsWhile(expression, Frozen));
				Assert.That(ConditionImplication.HoldsWhile(expression, "c1"), Is.True);
			});
		}

		[Test]
		public void AComparisonWithTheConditionNeitherHoldsNorFails()
		{
			Assert.Multiple(() =>
			{
				Assert.That(ConditionImplication.HoldsWhile(new BooleanExpression("frozen > 0"), Frozen), Is.False);
				Assert.That(ConditionImplication.HoldsWhile(new BooleanExpression("frozen != 0"), Frozen), Is.False);
				Assert.That(ConditionImplication.FailsWhile(new BooleanExpression("frozen == 0"), Frozen), Is.False);
			});
		}

		[Test]
		public void AComparisonOfAnotherConditionDoesNotFail()
		{
			Assert.That(ConditionImplication.FailsWhile(new BooleanExpression("!frozen && lowpower < 2"), Frozen), Is.False);
		}

		[Test]
		public void ParenthesesAreFollowed()
		{
			Assert.Multiple(() =>
			{
				Assert.That(ConditionImplication.HoldsWhile(new BooleanExpression("(frozen || lowpower) && (frozen || !lowpower)"), Frozen), Is.True);
				Assert.That(ConditionImplication.FailsWhile(new BooleanExpression("!(frozen || lowpower)"), Frozen), Is.True);
			});
		}

		[Test]
		public void ANameWithADashOrDigitsIsACondition()
		{
			Assert.Multiple(() =>
			{
				Assert.That(ConditionImplication.HoldsWhile(new BooleanExpression("build-incomplete || frozen"), Frozen), Is.True);
				Assert.That(ConditionImplication.FailsWhile(new BooleanExpression("!rank2 && !frozen"), Frozen), Is.True);
			});
		}

		[Test]
		public void ACountingExpressionIsRefusedBeforeItsConditionsAreCounted()
		{
			// The comparison is refused before the conditions are counted, so the seventeen others don't make it throw.
			var expression = new BooleanExpression(Disjunction(17) + " || frozen > 0");

			Assert.Multiple(() =>
			{
				Assert.That(ConditionImplication.HoldsWhile(expression, Frozen), Is.False);
				Assert.That(ConditionImplication.FailsWhile(expression, Frozen), Is.False);
			});
		}
	}
}
