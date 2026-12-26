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
using NUnit.Framework;
using OpenRA.Mods.YR.Lint;
using OpenRA.Traits;

namespace OpenRA.Mods.YR.Tests
{
	// Random must be able to deal each country a player can pick, the Yuri side's as well (D-409).
	[TestFixture]
	public class CheckRandomFactionsTest
	{
		static FactionInfo Faction(string name, string members = "", bool selectable = true)
		{
			var info = new FactionInfo();
			var yaml = $"InternalName: {name}\nSelectable: {selectable}\n" + (members.Length > 0 ? $"RandomFactionMembers: {members}\n" : "");
			FieldLoader.Load(info, new MiniYaml("", MiniYaml.FromString(yaml, "test.yaml")));
			return info;
		}

		static List<string> Check(params FactionInfo[] factions)
		{
			var errors = new List<string>();
			CheckRandomFactions.Check(errors.Add, factions);
			return errors;
		}

		[Test]
		public void ACountryThatRandomDealsPasses()
		{
			Assert.That(Check(Faction("Random", "america, yuri"), Faction("america"), Faction("yuri")), Is.Empty);
		}

		[Test]
		public void ACountryLeftOutOfRandomIsReported()
		{
			var errors = Check(Faction("Random", "america"), Faction("america"), Faction("yuri"));
			Assert.That(errors, Has.Count.EqualTo(1));
			Assert.That(errors[0], Does.Contain("`yuri`"));
		}

		[Test]
		public void ARandomChoiceMayDealThroughAnother()
		{
			Assert.That(Check(Faction("Random", "random-allies, yuri"), Faction("random-allies", "america, germany"),
				Faction("america"), Faction("germany"), Faction("yuri")), Is.Empty);
		}

		[Test]
		public void AChoiceThePlayerCannotPickDealsNothing()
		{
			var errors = Check(Faction("Random", "america", selectable: false), Faction("america"));
			Assert.That(errors, Has.Count.EqualTo(1));
		}

		[Test]
		public void ACountryThePlayerCannotPickNeedNotBeDealt()
		{
			Assert.That(Check(Faction("Random", "america"), Faction("america"), Faction("hidden", selectable: false)), Is.Empty);
		}

		[Test]
		public void RandomChoicesThatNameEachOtherEnd()
		{
			Assert.That(Check(Faction("a", "b, america"), Faction("b", "a"), Faction("america")), Is.Empty);
		}

		[Test]
		public void EachCountryIsReportedOnceInOrdinalOrder()
		{
			var errors = Check(Faction("Random", "america"), Faction("america"), Faction("zulu"), Faction("alpha"), Faction("zulu"));
			Assert.That(errors, Has.Count.EqualTo(2));
			Assert.That(errors[0], Does.Contain("`alpha`"));
			Assert.That(errors[1], Does.Contain("`zulu`"));
		}
	}
}
