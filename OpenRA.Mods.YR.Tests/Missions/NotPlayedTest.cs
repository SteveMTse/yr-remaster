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
using OpenRA.Mods.YR.Missions;
using static OpenRA.Mods.YR.Tests.MissionRules;

namespace OpenRA.Mods.YR.Tests
{
	// A mission whose import allowed for what nothing plays yet: that does nothing, and is named once.
	[TestFixture]
	public class NotPlayedTest
	{
		[Test]
		public void AnEventThatNothingPlaysIsNeverMet()
		{
			var mission = Play(Tag("t", "Once", Trigger("a", "NotPlayed Name=LowPower", "SetLocal Variable=1")));
			mission.Tick(3);
			Assert.That(mission.Locals[1], Is.False);
			Assert.That(mission.NotPlayed, Is.EqualTo(new[] { "LowPowerEvent" }));
		}

		[Test]
		public void AnActionThatNothingPlaysLetsTheOthersRun()
		{
			const string Actions = "NotPlayed Name=Win, NotPlayed Name=Win, NotPlayed Name=Lose, SetLocal Variable=1";
			var mission = Play(Tag("t", "Once", Trigger("a", "TimeElapsed Seconds=0", Actions)));
			Assert.That(mission.NotPlayed, Is.Empty);
			mission.Tick(2);
			Assert.That(mission.Locals[1], Is.True);
			Assert.That(mission.NotPlayed, Is.EqualTo(new[] { "WinAction", "LoseAction" }));
		}

		[Test]
		public void ATeamGoesOnFromAStepThatNothingPlays()
		{
			var mission = Play();
			var team = new MissionTeam(TeamType("e1"), Script("NotPlayed Name=Attack, SetLocal Variable=1"), mission, null, null);
			team.Join(Carrier(1), "e1");
			team.Tick();
			Assert.That(mission.NotPlayed, Is.EqualTo(new[] { "AttackStep" }));
			team.Tick();
			Assert.That(mission.Locals[1], Is.True);
		}
	}
}
