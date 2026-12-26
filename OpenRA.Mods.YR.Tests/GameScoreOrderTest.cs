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

namespace OpenRA.Mods.YR.Tests
{
	// The score table at a game's end (D-418): who has a row, and the order of the rows.
	[TestFixture]
	public class GameScoreOrderTest
	{
		[Test]
		public void APlayableSideIsListedThoughItDidNothing()
		{
			Assert.That(GameScoreOrder.IsListed(nonCombatant: false, playable: true, deedsCount: 0), Is.True);
		}

		[Test]
		public void AMissionsSideIsListedOnceItFoughtOrEarned()
		{
			Assert.That(GameScoreOrder.IsListed(nonCombatant: false, playable: false, deedsCount: 1), Is.True);
			Assert.That(GameScoreOrder.IsListed(nonCombatant: false, playable: false, deedsCount: 0), Is.False);
		}

		[Test]
		public void ANonCombatantIsNeverListed()
		{
			Assert.That(GameScoreOrder.IsListed(nonCombatant: true, playable: true, deedsCount: 5), Is.False);
		}

		[Test]
		public void TheLocalPlayerComesFirstThenAlliesThenTheRest()
		{
			var local = GameScoreOrder.GroupOf(isLocal: true, isAlly: false);
			var ally = GameScoreOrder.GroupOf(isLocal: false, isAlly: true);
			var other = GameScoreOrder.GroupOf(isLocal: false, isAlly: false);
			Assert.That(local, Is.LessThan(ally));
			Assert.That(ally, Is.LessThan(other));
		}
	}
}
