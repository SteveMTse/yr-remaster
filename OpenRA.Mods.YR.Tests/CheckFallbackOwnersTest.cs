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
using OpenRA.Mods.RA2.Traits;
using OpenRA.Mods.YR.Lint;

namespace OpenRA.Mods.YR.Tests
{
	[TestFixture]
	public class CheckFallbackOwnersTest
	{
		static List<string> Check(string[] players, params ActorInfo[] actors)
		{
			var errors = new List<string>();
			CheckFallbackOwners.Check(errors.Add, actors, new HashSet<string>(players));
			return errors;
		}

		static ActorInfo Controllable(string actor, string fallbackOwner = null)
		{
			var info = fallbackOwner != null
				? TraitYaml.Load<MindControllableInfo>(("FallbackOwner", fallbackOwner))
				: TraitYaml.Load<MindControllableInfo>();
			return new ActorInfo(actor, info);
		}

		static string[] Report(string player, string actor, string more = "")
		{
			return new[] { $"The map has no player named {player}, the FallbackOwner of {actor}'s MindControllable{more}." };
		}

		[Test]
		public void AFallbackOwnerTheMapHasIsLeftAlone()
		{
			Assert.That(Check(new[] { "Neutral", "Creeps" }, Controllable("e1", "Creeps")), Is.Empty);
		}

		[Test]
		public void AFallbackOwnerTheMapLacksIsReported()
		{
			Assert.That(Check(new[] { "Neutral" }, Controllable("e1", "Creeps")), Is.EqualTo(Report("Creeps", "e1")));
		}

		[Test]
		public void TheDefaultFallbackOwnerIsCreeps()
		{
			Assert.That(Check(new[] { "Neutral" }, Controllable("e1")), Is.EqualTo(Report("Creeps", "e1")));
			Assert.That(Check(new[] { "Creeps" }, Controllable("e1")), Is.Empty);
		}

		[Test]
		public void ANameSeveralActorsGiveIsReportedOnceWithTheFirstAndHowManyMore()
		{
			var errors = Check(new[] { "Neutral" }, Controllable("e3", "Creeps"), Controllable("e1", "Creeps"), Controllable("e2", "Creeps"));
			Assert.That(errors, Is.EqualTo(Report("Creeps", "e1", " and 2 more")));
		}

		[Test]
		public void TheActorNamedIsTheFirstInOrdinalOrder()
		{
			var errors = Check(new[] { "Neutral" }, Controllable("e1", "Creeps"), Controllable("E2", "Creeps"));
			Assert.That(errors, Is.EqualTo(Report("Creeps", "E2", " and 1 more")));
		}

		[Test]
		public void MissingNamesAreReportedInOrdinalOrder()
		{
			var errors = Check(new[] { "Neutral" }, Controllable("e1", "apple"), Controllable("e2", "Zed"));
			Assert.That(errors, Has.Count.EqualTo(2));
			Assert.That(errors[0], Does.StartWith("The map has no player named Zed,"));
			Assert.That(errors[1], Does.StartWith("The map has no player named apple,"));
		}

		[Test]
		public void NamesAreComparedByCase()
		{
			Assert.That(Check(new[] { "creeps" }, Controllable("e1", "Creeps")), Is.EqualTo(Report("Creeps", "e1")));
		}

		[Test]
		public void AnActorWithoutTheTraitIsLeftAlone()
		{
			Assert.That(Check(new[] { "Neutral" }, new ActorInfo("e1")), Is.Empty);
		}

		[Test]
		public void AnActorWhoseTwoTraitsGiveOneNameIsCountedOnce()
		{
			var twice = new ActorInfo("e2",
				TraitYaml.Load<MindControllableInfo>(("FallbackOwner", "Creeps")),
				TraitYaml.Load<MindControllableInfo>(("FallbackOwner", "Creeps")));

			var errors = Check(new[] { "Neutral" }, Controllable("e1", "Creeps"), twice);
			Assert.That(errors, Is.EqualTo(Report("Creeps", "e1", " and 1 more")));
		}

		[Test]
		public void NoActorsGiveNoReports()
		{
			Assert.That(Check(new[] { "Neutral" }), Is.Empty);
		}
	}
}
