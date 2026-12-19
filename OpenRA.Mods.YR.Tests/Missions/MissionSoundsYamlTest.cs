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
using static OpenRA.Mods.YR.Tests.MissionRules;

namespace OpenRA.Mods.YR.Tests
{
	[TestFixture]
	public class MissionSoundsYamlTest
	{
		const string Sounds = @"
Sounds:
	Bell:
		Files: bell1.wav, bell2.wav
		Volume: 60
		IsLooped: true
		Pause: 25, 100
		IsHeardEverywhere: true
	Horn:
		Files: horn.wav
Speeches:
	Hello: hello.wav
";

		[Test]
		public void EveryFieldOfASoundIsLoaded()
		{
			var bell = Load<MissionSoundsInfo>(Sounds).Sounds[0];
			Assert.That(bell.Id, Is.EqualTo("Bell"));
			Assert.That(bell.Files, Is.EqualTo(new[] { "bell1.wav", "bell2.wav" }));
			Assert.That(bell.Volume, Is.EqualTo(60));
			Assert.That(bell.IsLooped, Is.True);
			Assert.That(bell.Pause, Is.EqualTo(new[] { 25, 100 }));
			Assert.That(bell.IsHeardEverywhere, Is.True);
		}

		[Test]
		public void ASoundOfWhichOnlyTheFileIsGivenPlaysOnceAndAsLoudAsItIs()
		{
			var horn = Load<MissionSoundsInfo>(Sounds).Sounds[1];
			Assert.That(horn.Volume, Is.EqualTo(100));
			Assert.That(horn.IsLooped, Is.False);
			Assert.That(horn.IsHeardEverywhere, Is.False);
		}

		[Test]
		public void ASoundWithoutAFileIsRefused()
		{
			Assert.That(() => Load<MissionSoundsInfo>("Sounds:\n\tBell:\n\t\tVolume: 60\n"),
				Throws.InstanceOf<YamlException>().With.Message.Contains("Files"));
		}

		[Test]
		public void ASpeechIsAFile()
		{
			Assert.That(Load<MissionSoundsInfo>(Sounds).Speeches["Hello"], Is.EqualTo("hello.wav"));
		}
	}
}
