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
using OpenRA.Mods.RA2.Traits;

namespace OpenRA.Mods.YR.Tests
{
	// A controller's pips: as many as its rules give, else as its capacity, else, for a controller without a limit, one
	// for each unit it holds (D-062).
	[TestFixture]
	public class WithMindControllerPipsDecorationTest
	{
		[TestCase(5, 3, 1, ExpectedResult = 5)]
		[TestCase(5, 0, 7, ExpectedResult = 5)]
		public int APipCountTheRulesGiveIsKept(int pipCount, int capacity, int controlled)
		{
			return WithMindControllerPipsDecoration.PipsShown(pipCount, capacity, controlled);
		}

		[TestCase(0, 3, 0, ExpectedResult = 3)]
		[TestCase(0, 3, 2, ExpectedResult = 3)]
		[TestCase(-1, 2, 5, ExpectedResult = 2)]
		public int WithoutOneTheCapacityIsShown(int pipCount, int capacity, int controlled)
		{
			return WithMindControllerPipsDecoration.PipsShown(pipCount, capacity, controlled);
		}

		[TestCase(0, 0, 0, ExpectedResult = 0)]
		[TestCase(0, 0, 4, ExpectedResult = 4)]
		[TestCase(0, -1, 9, ExpectedResult = 9)]
		public int AControllerWithoutALimitShowsAPipForEachUnitItHolds(int pipCount, int capacity, int controlled)
		{
			return WithMindControllerPipsDecoration.PipsShown(pipCount, capacity, controlled);
		}
	}
}
