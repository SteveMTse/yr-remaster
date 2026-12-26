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

namespace OpenRA.Mods.YR.Tests
{
	[TestFixture]
	public class StackLogicTest
	{
		// The settings' tabs: 25 high and 10 apart, as common's stride of 35 stacks them, and a compact screen's 44.
		[TestCase(new[] { 25, 25, 25 }, 0, 10, new[] { 0, 35, 70 })]
		[TestCase(new[] { 44, 44, 44, 44, 44 }, 0, 10, new[] { 0, 54, 108, 162, 216 })]
		[TestCase(new[] { 31, 44 }, 7, 4, new[] { 7, 42 })]
		[TestCase(new[] { 20 }, 12, 10, new[] { 12 })]
		[TestCase(new int[0], 5, 10, new int[0])]
		public void EachStandsAGapBelowTheOneAbove(int[] heights, int top, int gap, int[] expected)
		{
			Assert.That(StackLogic.Tops(heights, top, gap), Is.EqualTo(expected));
		}
	}
}
