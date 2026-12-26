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
using OpenRA.Mods.YR.Widgets;

namespace OpenRA.Mods.YR.Tests
{
	// The touch HUD's line icons (docs/design/ios-layouts.md, "The touch HUD's flat buttons"), named as the engine's logic
	// names ra2's images: ClassicProductionLogic's tabs by their group, OrderButtonsChromeLogic's orders, and the
	// counters' icons.
	[TestFixture]
	public class LineIconWidgetTest
	{
		[TestCase("building", MenuIcon.Building)]
		[TestCase("support", MenuIcon.Defence)]
		[TestCase("ship", MenuIcon.Ship)]
		[TestCase("attack-move", MenuIcon.AttackMove)]
		[TestCase("hold-fire", MenuIcon.HoldFire)]
		[TestCase("groups", MenuIcon.Grid)]
		[TestCase("chevron-up", MenuIcon.ChevronUp)]
		public void AnImageNamesItsIcon(string name, MenuIcon icon)
		{
			Assert.That(LineIconWidget.IconOf(name), Is.EqualTo(icon));
		}

		[TestCase("infantry-disabled", MenuIcon.Infantry, TestName = "A tab with nothing to build keeps its icon")]
		[TestCase("vehicle-alert", MenuIcon.Vehicle, TestName = "A tab with something ready keeps its icon")]
		[TestCase("sell-active", MenuIcon.Sell, TestName = "An order being given keeps its icon")]
		[TestCase("power-critical", MenuIcon.Bolt, TestName = "Power that runs short keeps its icon")]
		[TestCase("cash-normal", MenuIcon.Cash, TestName = "The credits' icon is named with its state")]
		public void AStateAtTheEndOfTheNameLeavesTheIcon(string name, MenuIcon icon)
		{
			Assert.That(LineIconWidget.IconOf(name), Is.EqualTo(icon));
		}

		[TestCase("", TestName = "An image without a name shows no icon")]
		[TestCase("radar", TestName = "An image of a name without an icon shows none")]
		[TestCase("-disabled", TestName = "A state alone shows no icon")]
		[TestCase("building-disabled-alert", TestName = "Only the last state comes off the name")]
		public void ANameWithoutAnIconShowsNone(string name)
		{
			Assert.That(LineIconWidget.IconOf(name), Is.EqualTo(MenuIcon.None));
		}

		[TestCase("building", false, false, IconInk.Light, TestName = "A tab that can be chosen is light")]
		[TestCase("building", true, false, IconInk.Dark, TestName = "The chosen tab is dark on its amber")]
		[TestCase("building-alert", true, false, IconInk.Dark, TestName = "The chosen tab stays dark when something is ready")]
		[TestCase("building-alert", false, false, IconInk.Amber, TestName = "Another tab with something ready is amber")]
		[TestCase("building-disabled", false, true, IconInk.Grey, TestName = "A tab with nothing to build is grey")]
		[TestCase("sell-active", false, false, IconInk.Dark, TestName = "An order being given is dark")]
		[TestCase("power-critical", false, false, IconInk.Amber, TestName = "Power that runs short is amber")]
		[TestCase("power-normal", false, false, IconInk.Light, TestName = "Enough power is light")]
		[TestCase("deploy", false, true, IconInk.Grey, TestName = "A command that the selection can't take is grey")]
		[TestCase("guard", true, true, IconInk.Grey, TestName = "A chosen button that is greyed out is grey")]
		public void TheInkFollowsTheButtonAndTheState(string name, bool highlighted, bool disabled, IconInk ink)
		{
			Assert.That(LineIconWidget.InkOf(name, highlighted, disabled), Is.EqualTo(ink));
		}
	}
}
