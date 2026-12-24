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
using OpenRA.Mods.Cnc.Traits;
using OpenRA.Mods.YR.Lint;
using OpenRA.Mods.YR.Traits;
using OpenRA.Traits;

namespace OpenRA.Mods.YR.Tests
{
	[TestFixture]
	public class CheckMissionRadarsTest
	{
		// The engine keeps the info of the trait by which a spy darkens a building owner's map to itself, so a test names it.
		static TraitInfo Darkens(string types)
		{
			return TraitYaml.Load("OpenRA.Mods.Cnc.Traits.InfiltrateForExplorationInfo", typeof(InfiltratesInfo), ("Types", types));
		}

		static MissionRadarInfo Radar(string types)
		{
			return TraitYaml.Load<MissionRadarInfo>(("Types", types));
		}

		static List<string> Check(params ActorInfo[] actors)
		{
			var errors = new List<string>();
			CheckMissionRadars.Check(errors.Add, actors);
			return errors;
		}

		[Test]
		public void ABuildingThatTellsTheMissionOfTheSameSpiesPasses()
		{
			var errors = Check(new ActorInfo("radar", Darkens("SpyInfiltrate"), Radar("SpyInfiltrate")));
			Assert.That(errors, Is.Empty);
		}

		[Test]
		public void ABuildingWhereNoSpyDarkensTheMapIsLeftAlone()
		{
			var errors = Check(new ActorInfo("barracks"));
			Assert.That(errors, Is.Empty);
		}

		[Test]
		public void ABuildingThatTellsTheMissionNothingIsReported()
		{
			var errors = Check(new ActorInfo("radar", Darkens("SpyInfiltrate")));
			Assert.That(errors, Is.EqualTo(new[]
			{
				"Actor type `radar`: spies of the types SpyInfiltrate darken its owner's map, but it has no MissionRadar to tell a mission so."
			}));
		}

		[Test]
		public void ABuildingThatTellsTheMissionOfOtherSpiesIsReported()
		{
			var errors = Check(new ActorInfo("radar", Darkens("SpyInfiltrate"), Radar("SpyInfiltrate, Thief")));
			Assert.That(errors, Is.EqualTo(new[]
			{
				"Actor type `radar`: spies of the types SpyInfiltrate darken its owner's map, but its MissionRadar follows those of SpyInfiltrate,Thief."
			}));
		}

		[Test]
		public void ABuildingThatTellsTheMissionOfADarkeningThatNeverComesIsReported()
		{
			var errors = Check(new ActorInfo("barracks", Radar("SpyInfiltrate")));
			Assert.That(errors, Is.EqualTo(new[]
			{
				"Actor type `barracks` has a MissionRadar, but no spy darkens its owner's map there."
			}));
		}

		[Test]
		public void EachBuildingIsReportedInTurn()
		{
			var errors = Check(new ActorInfo("first", Darkens("SpyInfiltrate")), new ActorInfo("second", Radar("SpyInfiltrate")));
			Assert.That(errors, Has.Count.EqualTo(2));
			Assert.That(errors[0], Does.StartWith("Actor type `first`"));
			Assert.That(errors[1], Does.StartWith("Actor type `second`"));
		}
	}
}
