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
using OpenRA.Mods.YR.Traits;
using OpenRA.Traits;
using static OpenRA.Mods.YR.Tests.MissionRules;

namespace OpenRA.Mods.YR.Tests
{
	[TestFixture]
	public class MissionGoalsYamlTest
	{
		const string Goals = @"
Goals:
	win:
		Text: goal-win
	rescue:
		Text: goal-rescue, goal-rescue-2
		IsRequired: false
		GivenBy: a, b
		ReachedBy: c
";

		static void Check(string goals)
		{
			var info = Load<MissionGoalsInfo>(goals);
			((IRulesetLoaded<ActorInfo>)info).RulesetLoaded(null, new ActorInfo("world", info));
		}

		[Test]
		public void EveryFieldOfAGoalIsLoaded()
		{
			var rescue = Load<MissionGoalsInfo>(Goals).Goals[1];
			Assert.That(rescue.Id, Is.EqualTo("rescue"));
			Assert.That(rescue.Text, Is.EqualTo(new[] { "goal-rescue", "goal-rescue-2" }));
			Assert.That(rescue.IsRequired, Is.False);
			Assert.That(rescue.GivenBy, Is.EqualTo(new[] { "a", "b" }));
			Assert.That(rescue.ReachedBy, Is.EqualTo(new[] { "c" }));
		}

		[Test]
		public void AGoalOfWhichOnlyTheTextIsGivenIsRequiredFromTheStart()
		{
			var win = Load<MissionGoalsInfo>(Goals).Goals[0];
			Assert.That(win.IsRequired, Is.True);
			Assert.That(win.GivenBy, Is.Empty);
			Assert.That(win.ReachedBy, Is.Empty);
		}

		[Test]
		public void AGoalWithoutATextIsRefused()
		{
			var refusal = Assert.Throws<YamlException>(
				() => Load<MissionGoalsInfo>(Goals.Replace("\t\tText: goal-win\n", "")));
			Assert.That(refusal.Message, Does.Contain("MissionGoalInfo win").And.Contain("Text"));
		}

		[TestCase("\t\tText: goal-win\n", "\t\tText: goal-win\n\t\tIsRequired: false\n")]
		[TestCase("\t\tText: goal-win\n", "\t\tText: goal-win\n\t\tGivenBy: a\n")]
		public void AMissionWithoutARequiredGoalAtItsStartIsRefused(string old, string changed)
		{
			Assert.DoesNotThrow(() => Check(Goals));
			Assert.Throws<YamlException>(() => Check(Goals.Replace(old, changed)));
		}
	}
}
