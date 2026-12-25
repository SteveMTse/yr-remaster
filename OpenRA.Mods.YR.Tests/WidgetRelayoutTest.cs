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
using System.IO;
using System.Linq;
using NUnit.Framework;
using OpenRA.Mods.YR.Widgets;
using OpenRA.Primitives;
using OpenRA.Support;
using OpenRA.Widgets;

namespace OpenRA.Mods.YR.Tests
{
	[TestFixture]
	public class WidgetRelayoutTest
	{
		// A foldable phone's two screens in the UI's units: the closed one, compact, with a camera's housing at the
		// left and rounded corners at the right, and the open one, with a home indicator along the bottom.
		static readonly WindowLayout Closed = new(new Size(678, 466), new Rectangle(60, 0, 560, 432));
		static readonly WindowLayout Open = new(new Size(951, 669), new Rectangle(0, 0, 951, 635));

		[Test]
		public void AWindowInTheMiddleMovesToTheMiddleOfTheNewSafeArea()
		{
			var window = Make("(WINDOW_WIDTH - WIDTH) / 2", "(WINDOW_HEIGHT - HEIGHT) / 2", "400", "300",
				80, 66, 400, 300);
			WidgetRelayout.Relayout(window, Closed, Open);
			Assert.That(BoundsOf(window), Is.EqualTo(new Rectangle(275, 167, 400, 300)));

			WidgetRelayout.Relayout(window, Open, Closed);
			Assert.That(BoundsOf(window), Is.EqualTo(new Rectangle(80, 66, 400, 300)));
		}

		[Test]
		public void WhatALogicDidToAWidgetStays()
		{
			// A logic moved it 10 to the right of where its expressions put it.
			var window = Make("(WINDOW_WIDTH - WIDTH) / 2", "(WINDOW_HEIGHT - HEIGHT) / 2", "400", "300",
				90, 66, 400, 300);
			WidgetRelayout.Relayout(window, Closed, Open);
			Assert.That(BoundsOf(window), Is.EqualTo(new Rectangle(285, 167, 400, 300)));
		}

		[Test]
		public void AChildFollowsItsParentsNewSize()
		{
			var parent = Make(null, null, "WINDOW_WIDTH", "WINDOW_HEIGHT", 0, 0, 560, 432);
			var child = Make("PARENT_WIDTH - WIDTH - 10", "5", "100", "PARENT_HEIGHT - 10", 450, 5, 100, 422);
			parent.AddChild(child);

			WidgetRelayout.Relayout(parent, Closed, Open);
			Assert.That(BoundsOf(parent), Is.EqualTo(new Rectangle(0, 0, 951, 635)));
			Assert.That(BoundsOf(child), Is.EqualTo(new Rectangle(841, 5, 100, 625)));
		}

		[Test]
		public void AChildOfAParentThatALogicResizedGrowsByAsMuchAsItsParent()
		{
			// The child was laid out in its parent 560 wide, which a logic then made 500 wide.
			var parent = Make(null, null, "WINDOW_WIDTH", "100", 0, 0, 500, 100);
			var child = Make(null, null, "PARENT_WIDTH - 20", "10", 0, 0, 540, 10);
			parent.AddChild(child);

			WidgetRelayout.Relayout(parent, Closed, Open);
			Assert.That(parent.Bounds.Width, Is.EqualTo(891));
			Assert.That(child.Bounds.Width, Is.EqualTo(931));
		}

		[Test]
		public void TheCompactRuleTakesTheOtherSizeAcrossItsLine()
		{
			var bar = Make(null, null, "100", "300 * (WINDOW_HEIGHT >= 600) + 200 * (WINDOW_HEIGHT < 600)",
				0, 0, 100, 200);
			WidgetRelayout.Relayout(bar, Closed, Open);
			Assert.That(bar.Bounds.Height, Is.EqualTo(300));

			WidgetRelayout.Relayout(bar, Open, Closed);
			Assert.That(bar.Bounds.Height, Is.EqualTo(200));
		}

		[Test]
		public void AWidgetOverTheWholeWindowReachesTheNewWindowsEdges()
		{
			var world = Make("0 - SAFE_INSET_LEFT", "0 - SAFE_INSET_TOP",
				"WINDOW_WIDTH + SAFE_INSET_LEFT + SAFE_INSET_RIGHT",
				"WINDOW_HEIGHT + SAFE_INSET_TOP + SAFE_INSET_BOTTOM",
				-60, 0, 678, 466);
			WidgetRelayout.Relayout(world, Closed, Open);
			Assert.That(BoundsOf(world), Is.EqualTo(new Rectangle(0, 0, 951, 669)));
		}

		[Test]
		public void AWidgetMadeInCodeKeepsItsBoundsAndItsChildrenFollowTheWindow()
		{
			var made = new ContainerWidget { Bounds = new WidgetBounds(5, 5, 50, 50) };
			var child = Make(null, null, "WINDOW_WIDTH", "10", 0, 0, 560, 10);
			made.AddChild(child);

			WidgetRelayout.Relayout(made, Closed, Open);
			Assert.That(BoundsOf(made), Is.EqualTo(new Rectangle(5, 5, 50, 50)));
			Assert.That(child.Bounds.Width, Is.EqualTo(951));
		}

		[Test]
		public void AVariableOnlyItsMakerKnewCountsAsNothingInBothWindows()
		{
			// A dropdown's panel, which its button made 180 wide in the middle of the closed screen.
			var panel = Make("(WINDOW_WIDTH - DROPDOWN_WIDTH) / 2", "0", "DROPDOWN_WIDTH", "50", 190, 0, 180, 50);
			WidgetRelayout.Relayout(panel, Closed, Open);
			Assert.That(BoundsOf(panel), Is.EqualTo(new Rectangle(385, 0, 180, 50)));
		}

		[Test]
		public void HiddenWidgetsAreLaidOutToo()
		{
			var parent = Make(null, null, "WINDOW_WIDTH", "WINDOW_HEIGHT", 0, 0, 560, 432);
			var tab = Make(null, null, "PARENT_WIDTH", "PARENT_HEIGHT", 0, 0, 560, 432);
			tab.IsVisible = () => false;
			parent.AddChild(tab);

			WidgetRelayout.Relayout(parent, Closed, Open);
			Assert.That(BoundsOf(tab), Is.EqualTo(new Rectangle(0, 0, 951, 635)));
		}

		[Test]
		public void AWidgetWithoutAParentIsLaidOutInTheSafeArea()
		{
			var lone = Make(null, null, "PARENT_WIDTH", "PARENT_HEIGHT", 0, 0, 560, 432);
			WidgetRelayout.Relayout(lone, Closed, Open);
			Assert.That(BoundsOf(lone), Is.EqualTo(new Rectangle(0, 0, 951, 635)));
		}

		[Test]
		public void AWindowOfTheUIsRootSeesItsParentAsTheRootHasIt()
		{
			// The engine's root has no size: its windows lay themselves out by the window's variables.
			var root = new ContainerWidget();
			var window = Make("PARENT_WIDTH + 10", null, "WINDOW_WIDTH", "10", 10, 0, 560, 10);
			root.AddChild(window);

			WidgetRelayout.Relayout(window, Closed, Open);
			Assert.That(BoundsOf(window), Is.EqualTo(new Rectangle(10, 0, 951, 10)));
		}

		[Test]
		public void ALogicThatPlacesWidgetsInCodePlacesThemOnceTheLayoutIsDone()
		{
			var parent = Make(null, null, "WINDOW_WIDTH", "10", 0, 0, 560, 10);
			var child = Make(null, null, "PARENT_WIDTH", "10", 0, 0, 560, 10);
			parent.AddChild(child);
			var logic = new PlacesInCode(child);
			typeof(Widget).GetProperty(nameof(Widget.LogicObjects)).SetValue(parent, new ChromeLogic[] { logic });

			WidgetRelayout.Relayout(parent, Closed, Open);
			Assert.That(logic.Calls, Is.EqualTo(new[] { (Closed, Open, 951) }));
		}

		[Test]
		public void TheTouchLayoutIsPartOfTheWindowsLayout()
		{
			var touch = new WindowLayout(new Size(678, 466), new Rectangle(60, 0, 560, 432), true);
			Assert.That(touch, Is.Not.EqualTo(Closed));
			Assert.That(touch, Is.EqualTo(new WindowLayout(new Size(678, 466), new Rectangle(60, 0, 560, 432), true)));
			Assert.That(touch.GetHashCode(), Is.Not.EqualTo(Closed.GetHashCode()));
		}

		[Test]
		public void ALayoutThatTakesTheTouchLayoutMovesAsItChanges()
		{
			var widget = Make("100 * TOUCH_LAYOUT", "0", "10", "10", 0, 0, 10, 10);
			var touch = new WindowLayout(new Size(678, 466), new Rectangle(60, 0, 560, 432), true);
			WidgetRelayout.Relayout(widget, Closed, touch);
			Assert.That(widget.Bounds.X, Is.EqualTo(100));
		}

		[Test]
		public void TheSupportPowersKeepTheirPlacesThroughAFold()
		{
			// The touch HUD's support powers (mods/yr/chrome/ingame-player.yaml): at 148 on the closed screen, below the
			// credits, as a button opens the groups in a pad there, and at 56 on the open one, below the strip.
			var path = Path.Combine(TestContext.CurrentContext.TestDirectory, "fixtures", "yr", "ingame-player.yaml");
			var y = MiniYaml.FromFile(path).Single(n => n.Key == "Container@PLAYER_WIDGETS").Value.NodeWithKey("Children").Value
				.NodeWithKey("Container@SUPPORT_POWERS").Value.NodeWithKey("Y").Value.Value;
			var closed = new WindowLayout(new Size(678, 466), new Rectangle(60, 0, 560, 432), true);
			var open = new WindowLayout(new Size(951, 669), new Rectangle(0, 0, 951, 635), true);
			var powers = Make("12", y, "48", "200", 12, 148, 48, 200);

			WidgetRelayout.Relayout(powers, closed, open);
			Assert.That(powers.Bounds.Y, Is.EqualTo(56));

			WidgetRelayout.Relayout(powers, open, closed);
			Assert.That(powers.Bounds.Y, Is.EqualTo(148));
		}

		static ContainerWidget Make(string x, string y, string width, string height, int left, int top, int w, int h)
		{
			return new ContainerWidget
			{
				X = Expression(x),
				Y = Expression(y),
				Width = Expression(width),
				Height = Expression(height),
				Bounds = new WidgetBounds(left, top, w, h)
			};
		}

		static IntegerExpression Expression(string expression)
		{
			return expression != null ? new IntegerExpression(expression) : null;
		}

		static Rectangle BoundsOf(Widget widget) => widget.Bounds.ToRectangle();

		sealed class PlacesInCode : ChromeLogic, INotifyRelayout
		{
			readonly Widget child;

			public PlacesInCode(Widget child)
			{
				this.child = child;
			}

			// The windows that each call laid the widget out for, and its child's width then.
			public List<(WindowLayout Before, WindowLayout After, int ChildWidth)> Calls { get; } = new();

			void INotifyRelayout.Relayout(WindowLayout before, WindowLayout after)
			{
				Calls.Add((before, after, child.Bounds.Width));
			}
		}
	}
}
