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
	/// <summary>The closed iPhone Duo's pad of control groups, as the Duo closes and opens (D-300).</summary>
	[TestFixture]
	public class GroupPadTest
	{
		static GroupPad OpenPad()
		{
			var pad = new GroupPad(true);
			pad.Toggle();
			return pad;
		}

		[Test]
		public void OnTheClosedScreenThePadStartsClosed()
		{
			var pad = new GroupPad(true);
			Assert.That(pad.FoldsGroups, Is.True);
			Assert.That(pad.IsOpen, Is.False);
		}

		[Test]
		public void ATapOnTheGroupsButtonOpensThePadAndASecondClosesIt()
		{
			var pad = OpenPad();
			Assert.That(pad.IsOpen, Is.True);
			pad.Toggle();
			Assert.That(pad.IsOpen, Is.False);
		}

		[Test]
		public void APickClosesThePad()
		{
			var pad = OpenPad();
			pad.Close();
			Assert.That(pad.IsOpen, Is.False);
		}

		[Test]
		public void WithTheStripThePadNeverOpens()
		{
			var pad = new GroupPad(false);
			pad.Toggle();
			Assert.That(pad.FoldsGroups, Is.False);
			Assert.That(pad.IsOpen, Is.False);
		}

		[Test]
		public void TheDuoOpeningSwapsThePadForTheStripWithThePadClosed()
		{
			var pad = OpenPad();
			pad.Relayout(false);
			Assert.That(pad.FoldsGroups, Is.False);
			Assert.That(pad.IsOpen, Is.False);
		}

		[Test]
		public void TheDuoClosingAgainShowsTheGroupsButtonWithThePadClosed()
		{
			var pad = OpenPad();
			pad.Relayout(false);
			pad.Relayout(true);
			Assert.That(pad.FoldsGroups, Is.True);
			Assert.That(pad.IsOpen, Is.False);
		}

		[Test]
		public void ARelayoutThatStillFoldsTheGroupsLeavesThePadOpen()
		{
			var pad = OpenPad();
			pad.Relayout(true);
			Assert.That(pad.IsOpen, Is.True);
		}
	}
}
