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

using System;
using NUnit.Framework;

namespace OpenRA.Mods.YR.Tests
{
	[TestFixture]
	public class StrikeTeamTests
	{
		static readonly object[] SlotCases =
		{
			new object[] { 1, new[] { 0 } },
			new object[] { 2, new[] { -1, 1 } },
			new object[] { 3, new[] { -1, 0, 1 } },
			new object[] { 4, new[] { -2, -1, 1, 2 } },
			new object[] { 5, new[] { -2, -1, 0, 1, 2 } },
		};

		[Test]
		public void HeadingPointsAlongTheFacing()
		{
			Assert.Multiple(() =>
			{
				Assert.That(StrikeTeam.Heading(new WAngle(0)), Is.EqualTo(new WVec(0, -1024, 0)));
				Assert.That(StrikeTeam.Heading(new WAngle(512)), Is.EqualTo(new WVec(0, 1024, 0)));
			});
		}

		[Test]
		public void EntryIsBehindTheTargetAgainstTheHeading()
		{
			var target = new WPos(5000, 6000, 700);
			var distance = new WDist(3000);

			Assert.Multiple(() =>
			{
				Assert.That(StrikeTeam.Entry(target, new WVec(0, -1024, 0), distance),
					Is.EqualTo(new WPos(5000, 9000, 700)));
				Assert.That(StrikeTeam.Entry(target, new WVec(0, 1024, 0), distance),
					Is.EqualTo(new WPos(5000, 3000, 700)));
			});
		}

		[TestCaseSource(nameof(SlotCases))]
		public void SlotsAreTheEnginesSquadPositions(int size, int[] expected)
		{
			Assert.That(StrikeTeam.Slots(size), Is.EqualTo(expected));
		}

		[TestCase(0)]
		[TestCase(-1)]
		public void SlotsNeedAPlane(int size)
		{
			Assert.Throws<ArgumentOutOfRangeException>(() => StrikeTeam.Slots(size));
		}

		[Test]
		public void EntryOffsetsSpreadTheTeamAcrossItsHeading()
		{
			var squadOffset = new WVec(200, 300, 0);

			Assert.Multiple(() =>
			{
				Assert.That(StrikeTeam.EntryOffset(-2, squadOffset, WAngle.Zero), Is.EqualTo(new WVec(-600, -400, 0)));
				Assert.That(StrikeTeam.EntryOffset(0, squadOffset, WAngle.Zero), Is.EqualTo(WVec.Zero));
				Assert.That(StrikeTeam.EntryOffset(1, squadOffset, WAngle.Zero), Is.EqualTo(new WVec(300, -200, 0)));
				Assert.That(StrikeTeam.EntryOffset(1, squadOffset, new WAngle(512)), Is.EqualTo(new WVec(-300, 200, 0)));
			});
		}
	}
}
