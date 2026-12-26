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
using System.Linq;
using NUnit.Framework;

namespace OpenRA.Mods.YR.Tests
{
	// Checkpoints keep only the newest few (D-416): which old saves go, and names that sort as their moments.
	[TestFixture]
	public class GameSaveFilesTest
	{
		const string Prefix = "checkpoint-";

		[Test]
		public void ANameCarriesThePrefixAndTheMomentToTheMillisecond()
		{
			var name = GameSaveFiles.TimestampedName(Prefix, new DateTime(2026, 12, 26, 9, 5, 7, 42));
			Assert.That(name, Is.EqualTo("checkpoint-2026-12-26-090507-042.orasav"));
		}

		[Test]
		public void NamesSortAsTheirMoments()
		{
			var earlier = GameSaveFiles.TimestampedName(Prefix, new DateTime(2026, 12, 26, 9, 59, 59, 999));
			var later = GameSaveFiles.TimestampedName(Prefix, new DateTime(2026, 12, 26, 10, 0, 0, 0));
			Assert.That(string.CompareOrdinal(earlier, later), Is.LessThan(0));
		}

		[Test]
		public void TheOldestGoBeyondTheNumberKept()
		{
			var names = new[]
			{
				"checkpoint-2026-12-26-100000-000.orasav",
				"checkpoint-2026-12-26-090000-000.orasav",
				"checkpoint-2026-12-26-110000-000.orasav",
				"checkpoint-2026-12-25-230000-000.orasav",
			};

			Assert.That(GameSaveFiles.BeyondTheNewest(names, Prefix, 2), Is.EqualTo(new[]
			{
				"checkpoint-2026-12-26-090000-000.orasav",
				"checkpoint-2026-12-25-230000-000.orasav",
			}));
		}

		[Test]
		public void OtherSavesNeverGo()
		{
			var names = new[]
			{
				"my base.orasav",
				"quicksave-2026-12-26-090000-000.orasav",
				"autosave.orasav",
				"checkpoint-2026-12-26-090000-000.resume",
				"checkpoint-2026-12-26-100000-000.orasav",
			};

			Assert.That(GameSaveFiles.BeyondTheNewest(names, Prefix, 0), Is.EqualTo(new[] { "checkpoint-2026-12-26-100000-000.orasav" }));
		}

		[Test]
		public void AnotherMapsCheckpointsNeverGo()
		{
			var names = new[]
			{
				"checkpoint-Desert-Fox-2026-12-26-090000-000.orasav",
				"checkpoint-Desert-2026-12-26-080000-000.orasav",
				"checkpoint-Desert-2026-12-26-100000-000.orasav",
			};

			Assert.That(GameSaveFiles.BeyondTheNewest(names, "checkpoint-Desert-", 0), Is.EqualTo(new[]
			{
				"checkpoint-Desert-2026-12-26-100000-000.orasav",
				"checkpoint-Desert-2026-12-26-080000-000.orasav",
			}));
		}

		[Test]
		public void AMapsPrefixKeepsLettersAndDigitsOfItsTitle()
		{
			Assert.That(GameSaveFiles.MapPrefix(Prefix, "Ice Storm (2 players)"), Is.EqualTo("checkpoint-Ice-Storm-2-players-"));
			Assert.That(GameSaveFiles.MapPrefix(Prefix, "Über  Map"), Is.EqualTo("checkpoint-ber-Map-"));
		}

		[Test]
		public void AMapsPrefixKeepsAtMostFortyCharactersOfItsTitle()
		{
			var prefix = GameSaveFiles.MapPrefix(Prefix, new string('a', 39) + " bcd");
			Assert.That(prefix, Is.EqualTo(Prefix + new string('a', 39) + "-"));
		}

		[Test]
		public void AMapWithoutLettersOrDigitsInItsTitleTakesThePrefixAlone()
		{
			Assert.That(GameSaveFiles.MapPrefix(Prefix, " ?! "), Is.EqualTo(Prefix));
		}

		[Test]
		public void ANameNoLongerThanThePrefixAndTheExtensionNeverGoes()
		{
			Assert.That(GameSaveFiles.BeyondTheNewest(new[] { "save.orasav" }, "save.", 0), Is.Empty);
		}

		[Test]
		public void NothingGoesWhileNoMoreThanTheNumberKeptAreThere()
		{
			var names = new[] { "checkpoint-2026-12-26-090000-000.orasav", "checkpoint-2026-12-26-100000-000.orasav" };
			Assert.That(GameSaveFiles.BeyondTheNewest(names, Prefix, 2), Is.Empty);
			Assert.That(GameSaveFiles.BeyondTheNewest(names, Prefix, 5), Is.Empty);
		}

		[Test]
		public void ANegativeNumberKeptKeepsNone()
		{
			var names = new[] { "checkpoint-2026-12-26-090000-000.orasav" };
			Assert.That(GameSaveFiles.BeyondTheNewest(names, Prefix, -1).Count(), Is.EqualTo(1));
		}
	}
}
