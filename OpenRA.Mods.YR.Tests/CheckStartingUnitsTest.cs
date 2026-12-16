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
using OpenRA.Mods.Common.Traits;
using OpenRA.Mods.YR.Lint;
using OpenRA.Traits;

namespace OpenRA.Mods.YR.Tests
{
	[TestFixture]
	public class CheckStartingUnitsTest
	{
		static List<string> Check(string defaultClass, FactionInfo[] factions, params StartingUnitsInfo[] groups)
		{
			var errors = new List<string>();
			CheckStartingUnits.Check(errors.Add, factions, groups, defaultClass);
			return errors;
		}

		static FactionInfo Faction(string name, bool selectable = true, string members = null)
		{
			var fields = new List<(string, string)> { ("InternalName", name), ("Selectable", selectable ? "true" : "false") };
			if (members != null)
				fields.Add(("RandomFactionMembers", members));

			return TraitYaml.Load<FactionInfo>(fields.ToArray());
		}

		static StartingUnitsInfo Group(string className, string factions = null)
		{
			return factions != null
				? TraitYaml.Load<StartingUnitsInfo>(("Class", className), ("Factions", factions))
				: TraitYaml.Load<StartingUnitsInfo>(("Class", className));
		}

		[Test]
		public void AFactionWithAGroupOfEveryClassIsLeftAlone()
		{
			var errors = Check("none", new[] { Faction("yuri") }, Group("none", "yuri"), Group("light", "yuri"));
			Assert.That(errors, Is.Empty);
		}

		[Test]
		public void AFactionLackingAClassIsReportedNamingIt()
		{
			var factions = new[] { Faction("russia"), Faction("yuri") };
			var errors = Check("none", factions, Group("none", "russia, yuri"), Group("light", "russia"));
			Assert.That(errors, Is.EqualTo(new[] { "Faction yuri has no starting units of class light." }));
		}

		[Test]
		public void AFactionLackingSeveralClassesIsReportedOnceWithThemInOrdinalOrder()
		{
			var factions = new[] { Faction("russia"), Faction("yuri") };
			var errors = Check("none", factions, Group("none", "russia"), Group("light", "russia"), Group("heavy", "russia"));
			Assert.That(errors, Is.EqualTo(new[] { "Faction yuri has no starting units of classes heavy, light, none." }));
		}

		[Test]
		public void TheDefaultClassCountsThoughNoGroupHasIt()
		{
			var errors = Check("none", new[] { Faction("yuri") }, Group("light", "yuri"));
			Assert.That(errors, Is.EqualTo(new[] { "Faction yuri has no starting units of class none." }));
		}

		[Test]
		public void AGroupThatListsNoFactionsIsForNone()
		{
			var errors = Check("none", new[] { Faction("yuri") }, Group("none"), Group("light"));
			Assert.That(errors, Is.EqualTo(new[] { "Faction yuri has no starting units of classes light, none." }));
		}

		[Test]
		public void AFactionThatIsNotSelectableIsLeftAlone()
		{
			var errors = Check("none", new[] { Faction("yuri", selectable: false) }, Group("none", "russia"));
			Assert.That(errors, Is.Empty);
		}

		[Test]
		public void AFactionThatPicksOthersAtRandomIsLeftAlone()
		{
			var factions = new[] { Faction("Random", members: "yuri"), Faction("yuri") };
			var errors = Check("none", factions, Group("none", "yuri"));
			Assert.That(errors, Is.Empty);
		}

		[Test]
		public void FactionsAreReportedInOrdinalOrder()
		{
			var factions = new[] { Faction("yuri"), Faction("Zed"), Faction("america") };
			var errors = Check("none", factions, Group("none", "russia"));
			Assert.That(errors, Is.EqualTo(new[]
			{
				"Faction Zed has no starting units of class none.",
				"Faction america has no starting units of class none.",
				"Faction yuri has no starting units of class none.",
			}));
		}

		[Test]
		public void FactionNamesMatchCaseSensitively()
		{
			var errors = Check("none", new[] { Faction("yuri") }, Group("none", "Yuri"));
			Assert.That(errors, Is.EqualTo(new[] { "Faction yuri has no starting units of class none." }));
		}

		[Test]
		public void ClassesMatchCaseSensitively()
		{
			var factions = new[] { Faction("russia"), Faction("yuri") };
			var errors = Check("none", factions, Group("none", "russia, yuri"), Group("light", "russia"), Group("Light", "yuri"));
			Assert.That(errors, Is.EqualTo(new[]
			{
				"Faction russia has no starting units of class Light.",
				"Faction yuri has no starting units of class light.",
			}));
		}
	}
}
