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
	public class ActorPlaceTest
	{
		static readonly CPos Behind = new(10, 4);
		static readonly CPos Ahead = new(11, 4);

		[TestCase(false, true)]
		[TestCase(true, false)]
		public void AUnitOnItsWayTakesUpTheCellBehindUnlessItSharesCells(bool sharesCell, bool takesItUp)
		{
			Assert.That(ActorPlace.TakesUpCellBehind(Behind, Ahead, sharesCell), Is.EqualTo(takesItUp));
		}

		[TestCase(false)]
		[TestCase(true)]
		public void AUnitThatStandsInOneCellTakesUpNoOther(bool sharesCell)
		{
			Assert.That(ActorPlace.TakesUpCellBehind(Ahead, Ahead, sharesCell), Is.False);
		}
	}
}
