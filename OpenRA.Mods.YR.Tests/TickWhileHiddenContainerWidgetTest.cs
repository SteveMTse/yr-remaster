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
	public class TickWhileHiddenContainerWidgetTest
	{
		TickWhileHiddenContainerWidget container;
		CountingWidget held;

		[SetUp]
		public void SetUp()
		{
			container = new TickWhileHiddenContainerWidget { Bounds = new WidgetBounds(0, 0, 100, 100) };
			held = new CountingWidget { Bounds = new WidgetBounds(0, 0, 100, 100) };
			container.AddChild(held);
		}

		[Test]
		public void AHiddenContainerStillTicksWhatItHolds()
		{
			container.IsVisible = () => false;
			container.TickOuter();
			Assert.That(held.Ticks, Is.EqualTo(1));
		}

		[Test]
		public void AShownContainerTicksWhatItHoldsAsAnyOther()
		{
			container.TickOuter();
			Assert.That(held.Ticks, Is.EqualTo(1));
		}

		[Test]
		public void AWidgetThatIsHiddenItselfStillStops()
		{
			held.IsVisible = () => false;
			container.TickOuter();
			Assert.That(held.Ticks, Is.Zero);
		}

		[Test]
		public void AHiddenContainerDrawsNothing()
		{
			container.IsVisible = () => false;
			container.DrawOuter();
			Assert.That(held.Draws, Is.Zero);

			container.IsVisible = () => true;
			container.DrawOuter();
			Assert.That(held.Draws, Is.EqualTo(1));
		}

		[Test]
		public void AHiddenContainerTakesNoInput()
		{
			container.IsVisible = () => false;
			var press = new MouseInput(MouseInputEvent.Down, MouseButton.Left, new int2(50, 50), int2.Zero, Modifiers.None, 1);
			Assert.That(container.HandleMouseInputOuter(press), Is.False);
			Assert.That(held.Presses, Is.Zero);
		}

		[Test]
		public void ACloneTicksWhileHiddenToo()
		{
			var clone = new TickWhileHiddenContainerWidget().Clone();
			Assert.That(clone, Is.TypeOf<TickWhileHiddenContainerWidget>());
		}

		sealed class CountingWidget : Widget
		{
			public int Ticks;
			public int Draws;
			public int Presses;

			public override void Tick() { Ticks++; }

			public override void Draw() { Draws++; }

			public override bool HandleMouseInput(MouseInput mi)
			{
				Presses++;
				return true;
			}
		}
	}
}
