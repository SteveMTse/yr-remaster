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
	public class CycleUnitsHotkeyLogicTest
	{
		static readonly uint[] Units = { 4, 9, 15, 22 };

		[TestCase(new uint[0], true, 4u, TestName = "Nothing selected: the first unit")]
		[TestCase(new uint[0], false, 22u, TestName = "Nothing selected, going back: the last unit")]
		[TestCase(new uint[] { 9 }, true, 15u, TestName = "The unit after the selected one")]
		[TestCase(new uint[] { 9 }, false, 4u, TestName = "The unit before the selected one")]
		[TestCase(new uint[] { 22 }, true, 4u, TestName = "After the last unit comes the first")]
		[TestCase(new uint[] { 4 }, false, 22u, TestName = "Before the first unit comes the last")]
		[TestCase(new uint[] { 15, 4 }, true, 22u, TestName = "After a group: the unit after its highest id")]
		[TestCase(new uint[] { 15, 9 }, false, 4u, TestName = "Before a group: the unit before its lowest id")]
		[TestCase(new uint[] { 10 }, true, 15u, TestName = "A selected actor that isn't a unit, such as a building, counts by its id")]
		[TestCase(new uint[] { 10 }, false, 9u, TestName = "Going back from an actor that isn't a unit")]
		public void ChoosesTheNextOrPreviousUnit(uint[] selected, bool forward, uint expected)
		{
			Assert.That(CycleUnitsHotkeyLogic.Choose(Units, selected, forward), Is.EqualTo(expected));
		}

		[Test]
		public void AGroupOfEveryUnitGoesRoundToTheFirstOrTheLast()
		{
			Assert.That(CycleUnitsHotkeyLogic.Choose(Units, Units, true), Is.EqualTo(4u));
			Assert.That(CycleUnitsHotkeyLogic.Choose(Units, Units, false), Is.EqualTo(22u));
		}

		[Test]
		public void ALoneUnitIsChosenAgain()
		{
			Assert.That(CycleUnitsHotkeyLogic.Choose(new uint[] { 7 }, new uint[] { 7 }, true), Is.EqualTo(7u));
			Assert.That(CycleUnitsHotkeyLogic.Choose(new uint[] { 7 }, new uint[] { 7 }, false), Is.EqualTo(7u));
		}

		[Test]
		public void WithoutUnitsNothingIsChosen()
		{
			Assert.That(CycleUnitsHotkeyLogic.Choose(System.Array.Empty<uint>(), new uint[] { 3 }, true), Is.Null);
		}
	}
}
