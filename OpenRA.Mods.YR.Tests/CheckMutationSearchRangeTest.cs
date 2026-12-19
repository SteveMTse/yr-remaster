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
using OpenRA.Mods.YR.Traits;

namespace OpenRA.Mods.YR.Tests
{
	[TestFixture]
	public class CheckMutationSearchRangeTest
	{
		static MutatesOnDeathInfo Mutation(string searchRange)
		{
			return TraitYaml.Load<MutatesOnDeathInfo>(
				("Actor", "brute"),
				("DeathTypes", "MutationDeath"),
				("Image", "mutation"),
				("SearchRange", searchRange));
		}

		static List<string> Check(int maximum, params ActorInfo[] actors)
		{
			var errors = new List<string>();
			CheckMutationSearchRange.Check(errors.Add, actors, maximum);
			return errors;
		}

		[Test]
		public void AnActorThatDoesntMutateIsLeftAlone()
		{
			var errors = Check(0, new ActorInfo("conscript"));
			Assert.That(errors, Is.Empty);
		}

		[Test]
		public void ARangeBelowTheMaximumPasses()
		{
			var errors = Check(50, new ActorInfo("conscript", Mutation("2")));
			Assert.That(errors, Is.Empty);
		}

		[Test]
		public void ARangeAsFarAsTheMaximumPasses()
		{
			var errors = Check(50, new ActorInfo("conscript", Mutation("50")));
			Assert.That(errors, Is.Empty);
		}

		[Test]
		public void ARangeOnePastTheMaximumIsReported()
		{
			var errors = Check(50, new ActorInfo("conscript", Mutation("51")));
			Assert.That(errors, Is.EqualTo(new[]
			{
				"Actor type `conscript` searches 51 cells for a place for its mutation, more than the map grid's MaximumTileSearchRange of 50."
			}));
		}

		[Test]
		public void NoRangeWithinNoMaximumPasses()
		{
			var errors = Check(0, new ActorInfo("conscript", Mutation("0")));
			Assert.That(errors, Is.Empty);
		}

		[Test]
		public void EachActorPastTheMaximumIsReportedInTurn()
		{
			var errors = Check(5, new ActorInfo("first", Mutation("8")), new ActorInfo("second", Mutation("9")));
			Assert.That(errors, Is.EqualTo(new[]
			{
				"Actor type `first` searches 8 cells for a place for its mutation, more than the map grid's MaximumTileSearchRange of 5.",
				"Actor type `second` searches 9 cells for a place for its mutation, more than the map grid's MaximumTileSearchRange of 5."
			}));
		}

		[Test]
		public void OnlyTheMutationPastTheMaximumIsReported()
		{
			var errors = Check(5, new ActorInfo("conscript", Mutation("3"), Mutation("6")));
			Assert.That(errors, Is.EqualTo(new[]
			{
				"Actor type `conscript` searches 6 cells for a place for its mutation, more than the map grid's MaximumTileSearchRange of 5."
			}));
		}

		[Test]
		public void TheDefaultRangeIsChecked()
		{
			var mutation = TraitYaml.Load<MutatesOnDeathInfo>(
				("Actor", "brute"),
				("DeathTypes", "MutationDeath"),
				("Image", "mutation"));
			var errors = Check(1, new ActorInfo("conscript", mutation));
			Assert.That(errors, Is.EqualTo(new[]
			{
				"Actor type `conscript` searches 2 cells for a place for its mutation, more than the map grid's MaximumTileSearchRange of 1."
			}));
		}
	}
}
