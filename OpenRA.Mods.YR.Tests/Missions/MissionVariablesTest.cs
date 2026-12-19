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
using OpenRA.Mods.YR.Missions;

namespace OpenRA.Mods.YR.Tests
{
	[TestFixture]
	public class MissionVariablesTest
	{
		static MissionVariables None()
		{
			return new MissionVariables(Array.Empty<int>());
		}

		[Test]
		public void OneThatNothingSetIsOff()
		{
			var variables = new MissionVariables(new[] { 4 });
			Assert.That(variables[4], Is.True);
			Assert.That(variables[0], Is.False);
		}

		[Test]
		public void OneCanBeTurnedOnAndOff()
		{
			var variables = None();
			variables[7] = true;
			Assert.That(variables[7], Is.True);

			variables[7] = false;
			Assert.That(variables[7], Is.False);
		}

		[Test]
		public void SettingOneToWhatItIsLeavesNoTrace()
		{
			var variables = None();
			variables[7] = false;
			Assert.That(variables.History, Is.Zero);

			variables[7] = true;
			var history = variables.History;
			variables[7] = true;
			Assert.That(variables.History, Is.EqualTo(history));
		}

		[Test]
		public void TheHistoryTellsWhatChangedAndInWhichOrder()
		{
			var first = None();
			first[0] = true;
			first[1] = true;

			var second = None();
			second[1] = true;
			second[0] = true;

			var third = None();
			third[0] = true;
			third[0] = false;

			Assert.That(new[] { first.History, second.History, third.History, None().History }, Is.Unique);
		}
	}
}
