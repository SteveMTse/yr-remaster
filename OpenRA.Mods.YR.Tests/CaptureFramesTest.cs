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
using OpenRA.Mods.YR.Traits;
using OpenRA.Traits;

namespace OpenRA.Mods.YR.Tests
{
	// A capture tick the world never reaches, or reaches before the previous one, would leave the
	// parity run waiting for a screenshot that never comes; the rules reject such lists at load.
	[TestFixture]
	public class CaptureFramesTest
	{
		static void Load(string ticks, string recordMargin = null)
		{
			var nodes = new List<MiniYamlNode> { new("Ticks", ticks) };
			if (recordMargin != null)
				nodes.Add(new("RecordMargin", recordMargin));

			var info = FieldLoader.Load<CaptureFramesInfo>(new MiniYaml("", nodes));
			((IRulesetLoaded<ActorInfo>)info).RulesetLoaded(null, null);
		}

		[Test]
		public void IncreasingTicksFromOneAreAccepted()
		{
			Assert.DoesNotThrow(() => Load("1, 2, 250"));
		}

		[Test]
		public void ARecordMarginOfOneIsAccepted()
		{
			Assert.DoesNotThrow(() => Load("10", "1"));
		}

		[TestCase("0")]
		[TestCase("-5")]
		public void ARecordMarginBelowOneIsRejected(string recordMargin)
		{
			// The game would quit before its replay reached the last capture.
			Assert.That(() => Load("10", recordMargin), Throws.TypeOf<YamlException>().With.Message.Contains("RecordMargin"));
		}

		[Test]
		public void AnEmptyListIsRejected()
		{
			Assert.That(() => Load(""), Throws.TypeOf<YamlException>().With.Message.Contains("empty"));
		}

		[Test]
		public void TickZeroIsRejected()
		{
			// The world counts its first tick as 1, so tick 0 never comes.
			Assert.That(() => Load("0, 10"), Throws.TypeOf<YamlException>().With.Message.Contains("at least 1"));
		}

		[TestCase("10, 10")]
		[TestCase("10, 30, 20")]
		public void ATickNotAfterThePreviousOneIsRejected(string ticks)
		{
			Assert.That(() => Load(ticks), Throws.TypeOf<YamlException>().With.Message.Contains("must increase"));
		}
	}
}
