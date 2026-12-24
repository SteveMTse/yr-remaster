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

using System.Collections.Generic;
using NUnit.Framework;
using OpenRA.Mods.YR.Widgets;
using OpenRA.Widgets;

namespace OpenRA.Mods.YR.Tests
{
	[TestFixture]
	public class MinimapTouchWidgetTest
	{
		Settings oldSettings;
		RecordedMinimap minimap;
		MinimapTouchWidget touch;

		[SetUp]
		public void SetUp()
		{
			oldSettings = Game.Settings;
			Game.Settings = new Settings(null, new Arguments());
			Game.Settings.Game.UseClassicMouseStyle = true;
			minimap = new RecordedMinimap { Id = "RADAR_MINIMAP", Bounds = new WidgetBounds(100, 50, 200, 150) };
			Ui.Root.AddChild(minimap);
			touch = new MinimapTouchWidget();
		}

		[TearDown]
		public void TearDown()
		{
			Ui.ResetAll();
			Ui.MouseFocusWidget = null;
			Game.Settings = oldSettings;
		}

		[Test]
		public void TheMinimapsBoundsAreTheWidgets()
		{
			Assert.That(touch.EventBoundsContains(new int2(150, 100)), Is.True);
			Assert.That(touch.EventBoundsContains(new int2(299, 199)), Is.True);
			Assert.That(touch.EventBoundsContains(new int2(99, 100)), Is.False);
			Assert.That(touch.EventBoundsContains(new int2(300, 100)), Is.False);
			Assert.That(touch.EventBoundsContains(new int2(150, 49)), Is.False);
			Assert.That(touch.EventBoundsContains(new int2(150, 200)), Is.False);
		}

		[Test]
		public void AHiddenMinimapTakesNothing()
		{
			minimap.Visible = false;
			Assert.That(touch.EventBoundsContains(new int2(150, 100)), Is.False);
		}

		[Test]
		public void AMinimapInAHiddenContainerTakesNothing()
		{
			// The iPhone's drawer hides the container around the minimap, whose own flag stays as it was.
			Ui.Root.RemoveChild(minimap);
			var drawer = new ContainerWidget { Visible = false };
			drawer.AddChild(minimap);
			Ui.Root.AddChild(drawer);
			Assert.That(touch.EventBoundsContains(new int2(150, 100)), Is.False);

			drawer.Visible = true;
			Assert.That(touch.EventBoundsContains(new int2(150, 100)), Is.True);
		}

		[Test]
		public void WithNoMinimapTheWidgetTakesNothing()
		{
			var widget = new MinimapTouchWidget { Minimap = "NO_SUCH_MINIMAP" };
			Assert.That(widget.EventBoundsContains(new int2(150, 100)), Is.False);
		}

		[Test]
		public void ATouchScreenOnlyWidgetTakesNothingOffIOS()
		{
			var widget = new MinimapTouchWidget { TouchScreenOnly = true };
			Assert.That(widget.EventBoundsContains(new int2(150, 100)), Is.False);
			Assert.That(touch.EventBoundsContains(new int2(150, 100)), Is.True);
		}

		[Test]
		public void ACopyTakesTapsWhereItsOriginalDoes()
		{
			var original = new MinimapTouchWidget { Minimap = "INGAME_RADAR", TouchScreenOnly = true };
			var copy = (MinimapTouchWidget)original.Clone();
			Assert.That(copy.Minimap, Is.EqualTo("INGAME_RADAR"));
			Assert.That(copy.TouchScreenOnly, Is.True);
		}

		[Test]
		public void ATapReachesTheMinimapAsTheCancelButton()
		{
			Assert.That(Give(MouseInputEvent.Down, MouseButton.Left, 150, 100), Is.True);
			Assert.That(Give(MouseInputEvent.Up, MouseButton.Left, 150, 100), Is.True);
			Assert.That(minimap.Inputs, Is.EqualTo(new[] { "down right 150,100", "up right 150,100" }));
		}

		[Test]
		public void ADragStaysWithTheMinimapPastItsEdge()
		{
			Give(MouseInputEvent.Down, MouseButton.Left, 150, 100);
			Assert.That(Ui.MouseFocusWidget, Is.SameAs(touch));
			Assert.That(Give(MouseInputEvent.Move, MouseButton.Left, 400, 300), Is.True);
			Give(MouseInputEvent.Up, MouseButton.Left, 400, 300);
			Assert.That(Ui.MouseFocusWidget, Is.Null);
			var expected = new[] { "down right 150,100", "move right 400,300", "up right 400,300" };
			Assert.That(minimap.Inputs, Is.EqualTo(expected));
		}

		[Test]
		public void TheCancelButtonIsLeftToWhatLiesBeneath()
		{
			Assert.That(Give(MouseInputEvent.Down, MouseButton.Right, 150, 100), Is.False);
			Assert.That(Give(MouseInputEvent.Up, MouseButton.Right, 150, 100), Is.False);
			Assert.That(minimap.Inputs, Is.Empty);
			Assert.That(Ui.MouseFocusWidget, Is.Null);
		}

		[Test]
		public void AMoveWithNoButtonIsLeftAlone()
		{
			Assert.That(Give(MouseInputEvent.Move, MouseButton.None, 150, 100), Is.False);
			Assert.That(minimap.Inputs, Is.Empty);
		}

		[Test]
		public void AScrollIsLeftAlone()
		{
			Assert.That(Give(MouseInputEvent.Scroll, MouseButton.None, 150, 100), Is.False);
			Assert.That(minimap.Inputs, Is.Empty);
		}

		[Test]
		public void TheModernStyleSwapsTheButtons()
		{
			Game.Settings.Game.UseClassicMouseStyle = false;
			Assert.That(Give(MouseInputEvent.Down, MouseButton.Right, 150, 100), Is.True);
			Assert.That(minimap.Inputs, Is.EqualTo(new[] { "down left 150,100" }));
			Assert.That(Give(MouseInputEvent.Down, MouseButton.Left, 160, 110), Is.False);
			Assert.That(minimap.Inputs, Is.EqualTo(new[] { "down left 150,100" }));
		}

		[Test]
		public void AnotherMinimapIsFoundByItsId()
		{
			var other = new RecordedMinimap { Id = "OTHER_MINIMAP", Bounds = new WidgetBounds(400, 300, 100, 100) };
			Ui.Root.AddChild(other);
			var widget = new MinimapTouchWidget { Minimap = "OTHER_MINIMAP" };
			Assert.That(widget.EventBoundsContains(new int2(450, 350)), Is.True);
			Assert.That(widget.EventBoundsContains(new int2(150, 100)), Is.False);
			widget.HandleMouseInput(Input(MouseInputEvent.Down, MouseButton.Left, 450, 350));
			Assert.That(other.Inputs, Is.EqualTo(new[] { "down right 450,350" }));
			Assert.That(minimap.Inputs, Is.Empty);
		}

		[Test]
		public void ACloneLooksForTheSameMinimap()
		{
			var widget = new MinimapTouchWidget { Minimap = "OTHER_MINIMAP" };
			var clone = (MinimapTouchWidget)widget.Clone();
			Assert.That(clone.Minimap, Is.EqualTo("OTHER_MINIMAP"));
			Assert.That(clone.IgnoreMouseOver, Is.True);
		}

		bool Give(MouseInputEvent e, MouseButton button, int x, int y) =>
			touch.HandleMouseInput(Input(e, button, x, y));

		static MouseInput Input(MouseInputEvent e, MouseButton button, int x, int y)
		{
			var tapCount = e == MouseInputEvent.Down || e == MouseInputEvent.Up ? 1 : 0;
			return new MouseInput(e, button, new int2(x, y), int2.Zero, Modifiers.None, tapCount);
		}

		sealed class RecordedMinimap : ContainerWidget
		{
			public readonly List<string> Inputs = new();

			public override bool HandleMouseInput(MouseInput mi)
			{
				Inputs.Add($"{mi.Event} {mi.Button} {mi.Location.X},{mi.Location.Y}".ToLowerInvariant());
				return true;
			}
		}
	}
}
