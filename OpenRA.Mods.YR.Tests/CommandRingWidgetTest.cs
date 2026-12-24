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
using OpenRA.Widgets;

namespace OpenRA.Mods.YR.Tests
{
	[TestFixture]
	public class CommandRingWidgetTest
	{
		// A widget is asked about the mouse where it or a visible child is, and the closed ring's buttons stay where
		// it last opened, or at first over the strip at the top left: there the ring took the taps meant for what lies
		// under them, as the device test found.
		[Test]
		public void AClosedRingTakesNoInputOverItsButtons()
		{
			var ring = new CommandRingWidget(null) { Bounds = new WidgetBounds(0, 0, 1000, 800) };
			ring.AddChild(new ContainerWidget { Id = "RING", Bounds = new WidgetBounds(0, 0, 140, 140) });

			Assert.That(ring.EventBoundsContains(new int2(70, 70)), Is.False);
			Assert.That(ring.EventBoundsContains(new int2(500, 400)), Is.False);
		}
	}
}
