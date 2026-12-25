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
using OpenRA.Mods.YR.Widgets.Logic;
using OpenRA.Primitives;
using OpenRA.Support;
using OpenRA.Widgets;

namespace OpenRA.Mods.YR.Tests
{
	[TestFixture]
	public class WindowFollowerTest
	{
		// A foldable phone's closed and open screens in the UI's units, as in WidgetRelayoutTest.
		static readonly WindowLayout Closed = new(new Size(678, 466), new Rectangle(60, 0, 560, 432));
		static readonly WindowLayout Open = new(new Size(951, 669), new Rectangle(0, 0, 951, 635));

		ContainerWidget root;
		ContainerWidget window;
		WindowFollower follower;

		[SetUp]
		public void SetUp()
		{
			// The engine's root has no size, and a window as wide as the safe area, laid out on the closed screen.
			root = new ContainerWidget();
			window = new ContainerWidget
			{
				Width = new IntegerExpression("WINDOW_WIDTH"),
				Height = new IntegerExpression("WINDOW_HEIGHT"),
				Bounds = new WidgetBounds(0, 0, 560, 432)
			};

			root.AddChild(window);
			follower = new WindowFollower();
		}

		[Test]
		public void AWindowThatShowsForTheFirstTimeStaysAsItWasMade()
		{
			follower.Follow(root, Open, 1);
			Assert.That(window.Bounds.Width, Is.EqualTo(560));
		}

		[Test]
		public void AWindowIsLaidOutAgainForTheWindowAsItIsNow()
		{
			follower.Follow(root, Closed, 1);
			follower.Follow(root, Open, 1);
			Assert.That(window.Bounds.Width, Is.EqualTo(951));
			Assert.That(window.Bounds.Height, Is.EqualTo(635));

			follower.Follow(root, Open, 1);
			Assert.That(window.Bounds.Width, Is.EqualTo(951), "once");

			follower.Follow(root, Closed, 1);
			Assert.That(window.Bounds.Width, Is.EqualTo(560), "closed again");
		}

		[Test]
		public void AWindowThatAnotherCoveredIsLaidOutAsItShowsAgain()
		{
			follower.Follow(root, Closed, 1);

			// The engine takes a covered window out of its root, and puts it back as the one over it closes.
			root.HideChild(window);
			follower.Follow(root, Open, 1);
			Assert.That(window.Bounds.Width, Is.EqualTo(560), "covered");

			root.AddChild(window);
			follower.Follow(root, Open, 1);
			Assert.That(window.Bounds.Width, Is.EqualTo(951), "shown again");
		}

		[Test]
		public void ANewScaleIsTheEnginesToLayOut()
		{
			// The engine lays every widget out afresh as the player picks another scale, whose units the window's
			// size is in.
			follower.Follow(root, Closed, 1);
			window.Bounds.Width = 448;
			follower.Follow(root, new WindowLayout(new Size(542, 372), new Rectangle(48, 0, 448, 345)), 1.25f);
			Assert.That(window.Bounds.Width, Is.EqualTo(448));
		}

		[Test]
		public void ANewScaleHasTheLogicsThatPlaceWidgetsInCodePlaceThemAgain()
		{
			// The engine's layout for a new scale counts from the expressions alone, as main menu 2's list has none
			// for its entries' places.
			var scaled = new WindowLayout(new Size(542, 372), new Rectangle(48, 0, 448, 345));
			var logic = new RecordsRelayouts();
			typeof(Widget).GetProperty(nameof(Widget.LogicObjects)).SetValue(window, new ChromeLogic[] { logic });
			follower.Follow(root, Closed, 1);
			window.Bounds.Width = 448;

			follower.Follow(root, scaled, 1.25f);
			Assert.That(window.Bounds.Width, Is.EqualTo(448));
			Assert.That(logic.Calls, Is.EqualTo(new[] { (scaled, scaled) }));

			follower.Follow(root, scaled, 1.25f);
			Assert.That(logic.Calls, Has.Count.EqualTo(1));
		}

		[Test]
		public void AfterANewScaleTheWindowIsLaidOutFromWhatTheEngineMadeOfIt()
		{
			var closed = new WindowLayout(new Size(542, 372), new Rectangle(48, 0, 448, 345));
			var open = new WindowLayout(new Size(760, 535), new Rectangle(0, 0, 760, 508));
			follower.Follow(root, Closed, 1);
			window.Bounds.Width = 448;
			follower.Follow(root, closed, 1.25f);

			follower.Follow(root, open, 1.25f);
			Assert.That(window.Bounds.Width, Is.EqualTo(760));
		}

		[Test]
		public void EachWindowIsLaidOutFromWhatItWasMadeFor()
		{
			// The second window opens after the screen has opened.
			follower.Follow(root, Closed, 1);
			var later = new ContainerWidget
			{
				Width = new IntegerExpression("WINDOW_WIDTH"),
				Bounds = new WidgetBounds(0, 0, 951, 0)
			};

			root.AddChild(later);
			follower.Follow(root, Open, 1);
			Assert.That(window.Bounds.Width, Is.EqualTo(951));
			Assert.That(later.Bounds.Width, Is.EqualTo(951));

			follower.Follow(root, Closed, 1);
			Assert.That(window.Bounds.Width, Is.EqualTo(560));
			Assert.That(later.Bounds.Width, Is.EqualTo(560));
		}

		sealed class RecordsRelayouts : ChromeLogic, INotifyRelayout
		{
			// The windows that each call placed the widgets again for.
			public List<(WindowLayout Before, WindowLayout After)> Calls { get; } = new();

			void INotifyRelayout.Relayout(WindowLayout before, WindowLayout after)
			{
				Calls.Add((before, after));
			}
		}
	}
}
