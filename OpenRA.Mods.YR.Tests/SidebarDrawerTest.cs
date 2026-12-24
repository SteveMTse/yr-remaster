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
	public class SidebarDrawerTest
	{
		[Test]
		public void OnACompactScreenTheDrawerStartsClosed()
		{
			var drawer = new SidebarDrawer(true);
			Assert.That(drawer.IsCompact, Is.True);
			Assert.That(drawer.IsOpen, Is.False);
		}

		[Test]
		public void ATapOnTheTabOpensTheDrawerAndASecondClosesIt()
		{
			var drawer = new SidebarDrawer(true);
			drawer.Toggle();
			Assert.That(drawer.IsOpen, Is.True);
			drawer.Toggle();
			Assert.That(drawer.IsOpen, Is.False);
		}

		[Test]
		public void OnAWideScreenTheSidebarStaysOpen()
		{
			var drawer = new SidebarDrawer(false);
			Assert.That(drawer.IsCompact, Is.False);
			Assert.That(drawer.IsOpen, Is.True);

			drawer.Toggle();
			drawer.Update(false);
			drawer.Update(true);
			Assert.That(drawer.IsOpen, Is.True);
		}

		[Test]
		public void TheStartOfAPlacementClosesTheDrawer()
		{
			var drawer = OpenDrawer();
			drawer.Update(false);
			Assert.That(drawer.IsOpen, Is.True);

			drawer.Update(true);
			Assert.That(drawer.IsOpen, Is.False);
		}

		[Test]
		public void ADrawerOpenedDuringAPlacementStaysOpen()
		{
			var drawer = OpenDrawer();
			drawer.Update(true);
			drawer.Toggle();
			drawer.Update(true);
			drawer.Update(true);
			Assert.That(drawer.IsOpen, Is.True);
		}

		[Test]
		public void ThePlacementsEndLeavesTheDrawerAsItIs()
		{
			var drawer = OpenDrawer();
			drawer.Update(true);
			drawer.Update(false);
			Assert.That(drawer.IsOpen, Is.False);

			drawer.Toggle();
			drawer.Update(true);
			drawer.Toggle();
			drawer.Update(false);
			Assert.That(drawer.IsOpen, Is.True);
		}

		[Test]
		public void TheNextPlacementClosesTheDrawerAgain()
		{
			var drawer = OpenDrawer();
			drawer.Update(true);
			drawer.Toggle();
			drawer.Update(false);
			drawer.Update(true);
			Assert.That(drawer.IsOpen, Is.False);
		}

		[Test]
		public void APlacementUnderwayAsTheDrawerOpensDoesntCloseIt()
		{
			// A building picked up with the drawer closed, as when a hotkey starts the placement.
			var drawer = new SidebarDrawer(true);
			drawer.Update(true);
			drawer.Toggle();
			drawer.Update(true);
			Assert.That(drawer.IsOpen, Is.True);
		}

		static SidebarDrawer OpenDrawer()
		{
			var drawer = new SidebarDrawer(true);
			drawer.Toggle();
			return drawer;
		}
	}
}
