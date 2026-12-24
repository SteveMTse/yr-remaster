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

using NUnit.Framework;

namespace OpenRA.Mods.YR.Tests
{
	[TestFixture]
	public class PendingResumeTest
	{
		[Test]
		public void ASaveLoadedWithNothingResumedGivesNoLine()
		{
			Assert.That(new PendingResume().Loaded("map", 100, 5000), Is.Null);
		}

		[Test]
		public void TheResumedSaveGivesItsLineOnceItHasLoaded()
		{
			var pending = new PendingResume();
			pending.Start("Saves/yr/0.13/autosave.orasav", "map");

			Assert.That(pending.Loaded("map", 3000, 8250), Is.EqualTo(
				"The interrupted game's save Saves/yr/0.13/autosave.orasav is resumed at tick 3000, 8250 ms after the app's start."));
		}

		[Test]
		public void TheResumedSaveIsForgottenOnceItsLineIsGiven()
		{
			var pending = new PendingResume();
			pending.Start("autosave.orasav", "map");
			pending.Loaded("map", 3000, 8250);

			Assert.That(pending.Loaded("map", 3000, 9000), Is.Null);
		}

		[Test]
		public void ASaveOfAnotherMapIsNotTheResumedOne()
		{
			var pending = new PendingResume();
			pending.Start("autosave.orasav", "map");

			Assert.That(pending.Loaded("other map", 10, 20), Is.Null);
			Assert.That(pending.Loaded("map", 10, 20), Is.Not.Null);
		}

		[Test]
		public void ALaterResumeTakesThePlaceOfAnEarlierOne()
		{
			var pending = new PendingResume();
			pending.Start("first.orasav", "first map");
			pending.Start("second.orasav", "second map");

			Assert.That(pending.Loaded("first map", 1, 1), Is.Null);
			Assert.That(pending.Loaded("second map", 1, 1), Does.Contain("second.orasav"));
		}
	}
}
