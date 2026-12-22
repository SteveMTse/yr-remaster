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

using System.Linq;
using NUnit.Framework;
using OpenRA.Mods.YR.Missions;
using OpenRA.Mods.YR.Traits;

namespace OpenRA.Mods.YR.Tests
{
	// A mission's data is written by the importer and by hand, and none of it may be left out in silence.
	[TestFixture]
	public class MissionYamlTest
	{
		const string Sound = @"
Tags:
	bridge:
		Repeat: OnceAll
		Cells: 3,4, 5,6
		Actors: Unit1, Structure2
		Triggers:
			crossed:
				Name: The bridge
				House: Blue
				Enabled: false
				Difficulties: easy, hard
				Events:
					0: EnteredBy
						House: Red
					1: TimeElapsed
						Seconds: 30
				Actions:
					0: SetLocal
						Variable: 2
			second:
				House: Red
				Events:
					0: Destroyed
				Actions:
					0: EnableTrigger
						Trigger: crossed
Waypoints:
	7: 40,52
Locals: 1, 3
";

		static MissionTriggersInfo Load(string text)
		{
			var info = new MissionTriggersInfo();
			FieldLoader.Load(info, new MiniYaml("", MiniYaml.FromString(text, "triggers.yaml")));
			return info;
		}

		static string Refusal(string text)
		{
			return Assert.Throws<YamlException>(() => Load(text)).Message;
		}

		[Test]
		public void EveryPartIsLoaded()
		{
			var info = Load(Sound);
			Assert.That(info.Waypoints[7], Is.EqualTo(new CPos(40, 52)));
			Assert.That(info.Locals, Is.EqualTo(new[] { 1, 3 }));

			var tag = info.Tags.Single();
			Assert.That(tag.Id, Is.EqualTo("bridge"));
			Assert.That(tag.Repeat, Is.EqualTo(MissionRepeat.OnceAll));
			Assert.That(tag.Cells, Is.EqualTo(new[] { new CPos(3, 4), new CPos(5, 6) }));
			Assert.That(tag.Actors, Is.EqualTo(new[] { "Unit1", "Structure2" }));

			var crossed = tag.Triggers[0];
			Assert.That(crossed.Id, Is.EqualTo("crossed"));
			Assert.That(crossed.Name, Is.EqualTo("The bridge"));
			Assert.That(crossed.House, Is.EqualTo("Blue"));
			Assert.That(crossed.Enabled, Is.False);
			Assert.That(crossed.Difficulties, Is.EquivalentTo(new[] { "easy", "hard" }));
			Assert.That(((EnteredByEvent)crossed.Events[0]).House, Is.EqualTo("Red"));
			Assert.That(((TimeElapsedEvent)crossed.Events[1]).Seconds, Is.EqualTo(30));
			Assert.That(((SetLocalAction)crossed.Actions[0]).Variable, Is.EqualTo(2));

			var second = tag.Triggers[1];
			Assert.That(second.Enabled, Is.True);
			Assert.That(second.Difficulties, Is.Empty);
			Assert.That(((EnableTriggerAction)second.Actions[0]).Trigger, Is.EqualTo("crossed"));
		}

		[Test]
		public void AMissionWithoutDataHasNoTags()
		{
			Assert.That(Load("").Tags, Is.Empty);
		}

		[TestCase("Repeat:", "Repeats:", "triggers.yaml:4", "MissionTagInfo has no field Repeats")]
		[TestCase("Enabled:", "Enable:", "triggers.yaml:11", "MissionTriggerInfo has no field Enable")]
		[TestCase("Seconds:", "Second:", "triggers.yaml:17", "TimeElapsedEvent has no field Second")]
		public void AFieldThatNothingReadsIsRefused(string field, string mistyped, string line, string reason)
		{
			Assert.That(Refusal(Sound.Replace(field, mistyped)), Does.Contain(line).And.Contain(reason));
		}

		[TestCase("0: EnteredBy", "0: EnteredTwice")]
		[TestCase("0: EnteredBy", "0: ByHouse", Description = "what several events share is none itself")]
		[TestCase("0: SetLocal", "0: EnteredBy")]
		public void SomethingThatNothingPlaysIsRefused(string part, string other)
		{
			var name = other.Split(' ')[1];
			Assert.That(Refusal(Sound.Replace(part, other)), Does.Contain("triggers.yaml:").And.Contain($"nothing plays {name}"));
		}

		[Test]
		public void APartThatIsMissingInTheOrderIsRefused()
		{
			var refusal = Refusal(Sound.Replace("1: TimeElapsed", "2: TimeElapsed"));
			Assert.That(refusal, Does.Contain("triggers.yaml:16").And.Contain("Events has 2 where 1 comes next"));
		}

		[Test]
		public void AFieldThatIsNeededIsMissed()
		{
			var refusal = Refusal(Sound.Replace("						Seconds: 30\n", ""));
			Assert.That(refusal, Does.Contain("triggers.yaml:16").And.Contain("Seconds"));
		}

		[Test]
		public void ATriggerWithoutAHouseIsRefused()
		{
			var refusal = Refusal(Sound.Replace("				House: Blue\n", ""));
			Assert.That(refusal, Does.Contain("crossed").And.Contain("House"));
		}
	}
}
