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

namespace OpenRA.Mods.YR.Tests
{
	[TestFixture]
	public class SpeechQueueTest
	{
		[Test]
		public void SpeechesComeInTheirOrder()
		{
			var speeches = new SpeechQueue();
			speeches.Add("hello");
			speeches.Add("bye");
			Assert.That(new[] { speeches.Next(), speeches.Next(), speeches.Next() }, Is.EqualTo(new[] { "hello", "bye", null }));
		}

		[Test]
		public void OneThatWaitsOrIsSpokenIsNotTakenAgain()
		{
			var speeches = new SpeechQueue();
			speeches.Add("hello");
			speeches.Add("hello");
			Assert.That(speeches.Next(), Is.EqualTo("hello"));

			speeches.Add("hello");
			Assert.That(speeches.Next(), Is.Null);
		}

		[Test]
		public void OneThatIsOverCanBeSpokenAgain()
		{
			var speeches = new SpeechQueue();
			speeches.Add("hello");
			speeches.Next();
			speeches.Next();
			speeches.Add("hello");
			Assert.That(speeches.Next(), Is.EqualTo("hello"));
		}
	}
}
