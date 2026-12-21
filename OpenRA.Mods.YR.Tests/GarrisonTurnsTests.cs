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

namespace OpenRA.Mods.YR.Tests
{
	[TestFixture]
	public class GarrisonTurnsTests
	{
		// The places that fire, and in which tick, when every soldier's weapon is always ready and reloads so long.
		static List<(int Tick, int Place)> Run(GarrisonTurns turns, int garrison, int reload, int ticks)
		{
			var shots = new List<(int Tick, int Place)>();
			for (var tick = 0; tick < ticks; tick++)
			{
				turns.Tick();
				if (turns.Wait > 0)
					continue;

				shots.Add((tick, turns.Next));
				turns.Fired(turns.Next, garrison, reload, true);
			}

			return shots;
		}

		[Test]
		public void OneSoldierFiresAsOftenAsHisWeapon()
		{
			Assert.That(Run(new GarrisonTurns(), 1, 30, 61), Is.EqualTo(new[] { (0, 0), (30, 0), (60, 0) }));
		}

		[Test]
		public void ThreeSoldiersFireInTurnThreeTimesAsOften()
		{
			Assert.That(Run(new GarrisonTurns(), 3, 30, 41), Is.EqualTo(new[] { (0, 0), (10, 1), (20, 2), (30, 0), (40, 1) }));
		}

		[Test]
		public void AGarrisonLargerThanTheReloadFiresAtMostOnceATick()
		{
			Assert.That(Run(new GarrisonTurns(), 5, 3, 3), Is.EqualTo(new[] { (0, 0), (1, 1), (2, 2) }));
		}

		[Test]
		public void ABurstKeepsTheTurnUntilItEnds()
		{
			var turns = new GarrisonTurns();
			turns.Fired(1, 3, 4, false);
			Assert.That((turns.Next, turns.Wait), Is.EqualTo((1, 4)));

			turns.Fired(1, 3, 60, true);
			Assert.That((turns.Next, turns.Wait), Is.EqualTo((2, 20)));
		}

		// Of soldiers 0 to 3, the one whose turn it is stays the same man, unless he is the one who leaves: then it is
		// the turn of the man behind him, or of the first when there is none.
		[TestCase(2, 0, 1)]
		[TestCase(2, 1, 1)]
		[TestCase(2, 2, 2)]
		[TestCase(2, 3, 2)]
		[TestCase(3, 3, 0)]
		[TestCase(0, 0, 0)]
		public void ASoldierWhoLeavesTakesNoOnesTurn(int next, int leaves, int nextAfterwards)
		{
			var turns = new GarrisonTurns();
			turns.Fired(next, 4, 1, false);
			turns.Left(leaves, 3);
			Assert.That(turns.Next, Is.EqualTo(nextAfterwards));
		}

		[Test]
		public void TheLastToLeaveLeavesTheFirstPlaceNext()
		{
			var turns = new GarrisonTurns();
			turns.Left(0, 0);
			Assert.That(turns.Next, Is.Zero);
		}
	}
}
