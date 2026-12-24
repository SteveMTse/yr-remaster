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
		// Placements as the drawer sees them: the order generator in use, told apart by identity alone.
		static readonly object First = new();
		static readonly object Second = new();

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
			drawer.Update(false, null);
			drawer.Update(false, First);
			Assert.That(drawer.IsOpen, Is.True);
		}

		[Test]
		public void TheStartOfAPlacementClosesTheDrawer()
		{
			var drawer = OpenDrawer();
			drawer.Update(true, null);
			Assert.That(drawer.IsOpen, Is.True);

			drawer.Update(true, First);
			Assert.That(drawer.IsOpen, Is.False);
		}

		[Test]
		public void ADrawerOpenedDuringAPlacementStaysOpen()
		{
			var drawer = OpenDrawer();
			drawer.Update(true, First);
			drawer.Toggle();
			drawer.Update(true, First);
			drawer.Update(true, First);
			Assert.That(drawer.IsOpen, Is.True);
		}

		[Test]
		public void ThePlacementsEndLeavesTheDrawerAsItIs()
		{
			var drawer = OpenDrawer();
			drawer.Update(true, First);
			drawer.Update(true, null);
			Assert.That(drawer.IsOpen, Is.False);

			drawer.Toggle();
			drawer.Update(true, First);
			drawer.Toggle();
			drawer.Update(true, null);
			Assert.That(drawer.IsOpen, Is.True);
		}

		[Test]
		public void TheNextPlacementClosesTheDrawerAgain()
		{
			var drawer = OpenDrawer();
			drawer.Update(true, First);
			drawer.Toggle();
			drawer.Update(true, null);
			drawer.Update(true, First);
			Assert.That(drawer.IsOpen, Is.False);
		}

		[Test]
		public void APlacementUnderwayAsTheDrawerOpensDoesntCloseIt()
		{
			// A building picked up with the drawer closed, as when a hotkey starts the placement.
			var drawer = new SidebarDrawer(true);
			drawer.Update(true, First);
			drawer.Toggle();
			drawer.Update(true, First);
			Assert.That(drawer.IsOpen, Is.True);
		}

		[Test]
		public void PickingAnotherStructureWhilePlacingClosesTheDrawerAgain()
		{
			// The player opens the drawer during a placement and taps another structure that is ready.
			var drawer = OpenDrawer();
			drawer.Update(true, First);
			drawer.Toggle();
			drawer.Update(true, First);
			Assert.That(drawer.IsOpen, Is.True);

			drawer.Update(true, Second);
			Assert.That(drawer.IsOpen, Is.False);
		}

		[Test]
		public void AScreenThatTurnsCompactStartsTheDrawerClosed()
		{
			// A foldable iPhone that closes onto its smaller screen.
			var drawer = new SidebarDrawer(false);
			drawer.Update(true, null);
			Assert.That(drawer.IsCompact, Is.True);
			Assert.That(drawer.IsOpen, Is.False);

			drawer.Toggle();
			Assert.That(drawer.IsOpen, Is.True);
		}

		[Test]
		public void AScreenThatIsNoLongerCompactKeepsTheSidebarOpen()
		{
			// The same iPhone opening onto its larger screen while the drawer is closed.
			var drawer = new SidebarDrawer(true);
			drawer.Update(false, null);
			Assert.That(drawer.IsCompact, Is.False);
			Assert.That(drawer.IsOpen, Is.True);

			drawer.Toggle();
			drawer.Update(false, First);
			Assert.That(drawer.IsOpen, Is.True);
		}

		[Test]
		public void APlacementUnderwayAsTheScreenTurnsCompactIsNoNewPlacement()
		{
			var drawer = new SidebarDrawer(false);
			drawer.Update(false, First);
			drawer.Update(true, First);
			Assert.That(drawer.IsOpen, Is.False);

			drawer.Toggle();
			drawer.Update(true, First);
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
