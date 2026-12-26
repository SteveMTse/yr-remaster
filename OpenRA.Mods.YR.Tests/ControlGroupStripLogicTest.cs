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
using OpenRA.Mods.YR.Widgets.Logic;
using OpenRA.Primitives;

namespace OpenRA.Mods.YR.Tests
{
	/// <summary>
	/// The control groups' strip, and the closed iPhone Duo's Groups button and pad (D-300): which screens fold the
	/// groups, the button's count, the second tap that shows a group, and where the pad's keys stand.
	/// </summary>
	[TestFixture]
	public class ControlGroupStripLogicTest
	{
		[TestCase(594, 433, ExpectedResult = true, Description = "the closed iPhone Duo's safe area")]
		[TestCase(699, 599, ExpectedResult = true, Description = "the largest screen that folds them")]
		[TestCase(700, 599, ExpectedResult = false, Description = "a compact screen as wide as the narrow rule's border")]
		[TestCase(699, 600, ExpectedResult = false, Description = "a narrow screen that isn't compact")]
		[TestCase(832, 419, ExpectedResult = false, Description = "the iPhone 17 Pro Max's safe area")]
		[TestCase(951, 648, ExpectedResult = false, Description = "the open iPhone Duo's safe area")]
		public bool ACompactNarrowScreenFoldsTheGroups(int width, int height)
		{
			return ControlGroupStripLogic.FoldsGroups(width, height);
		}

		[TestCase(new[] { 0, 0, 0, 0, 0, 0, 0, 0, 0, 0 }, ExpectedResult = 0, Description = "no group holds units")]
		[TestCase(new[] { 3, 0, 1, 0, 0, 0, 0, 0, 0, 12 }, ExpectedResult = 3, Description = "the groups, not their units")]
		[TestCase(new[] { 1, 1, 1, 1, 1, 1, 1, 1, 1, 1 }, ExpectedResult = 10, Description = "every group")]
		public int TheButtonCountsTheGroupsThatHoldUnits(int[] unitCounts)
		{
			return ControlGroupStripLogic.GroupsInUse(unitCounts);
		}

		[TestCase(new uint[] { 4, 7 }, new uint[] { 7, 4 }, ExpectedResult = true, Description = "the group, reordered")]
		[TestCase(new uint[] { 4 }, new uint[] { 4, 7 }, ExpectedResult = false, Description = "a part of the group")]
		[TestCase(new uint[] { 4, 7, 9 }, new uint[] { 4, 7 }, ExpectedResult = false, Description = "more than the group")]
		[TestCase(new uint[] { 4, 8 }, new uint[] { 4, 7 }, ExpectedResult = false, Description = "as many, but others")]
		[TestCase(new uint[] { }, new uint[] { 4 }, ExpectedResult = false, Description = "nothing selected: a first tap")]
		[TestCase(new uint[] { }, new uint[] { }, ExpectedResult = false, Description = "an empty group: nothing to show")]
		public bool ATapOnTheGroupThatIsTheSelectionShowsIt(uint[] selection, uint[] group)
		{
			return ControlGroupStripLogic.ShowsGroup(selection, group);
		}

		[TestCase(0, 0, 0, Description = "1 at the top left")]
		[TestCase(4, 200, 0, Description = "5 at the end of the first row")]
		[TestCase(5, 0, 50, Description = "6 below 1")]
		[TestCase(9, 200, 50, Description = "0 below 5")]
		public void ThePadsKeysStandInRowsOfFive(int group, int x, int y)
		{
			Assert.That(ControlGroupStripLogic.PadPlace(group, new Size(44, 44), 6), Is.EqualTo(new int2(x, y)));
		}
	}
}
