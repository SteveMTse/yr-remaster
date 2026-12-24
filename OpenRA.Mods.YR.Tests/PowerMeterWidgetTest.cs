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
using System.Linq;
using NUnit.Framework;
using OpenRA.Mods.RA2.Widgets.Logic;
using OpenRA.Widgets;

namespace OpenRA.Mods.YR.Tests
{
	[TestFixture]
	public class PowerMeterWidgetTest
	{
		// A meter beside a palette of two rows, each 48 high, with bars 3 high: 32 bars from the meter's top down.
		ContainerWidget sidebar;
		PowerMeterWidget meter;

		[SetUp]
		public void SetUp()
		{
			sidebar = new ContainerWidget();
			var palette = new ContainerWidget { Id = "PALETTE" };
			palette.AddChild(new ContainerWidget { Id = "ROW", Bounds = new WidgetBounds(0, 0, 200, 48) });
			palette.AddChild(new ContainerWidget { Id = "ROW", Bounds = new WidgetBounds(0, 48, 200, 48) });
			sidebar.AddChild(palette);

			meter = new PowerMeterWidget(null) { Bounds = new WidgetBounds(100, 20, 10, 0) };
			FieldLoader.LoadField(meter, nameof(PowerMeterWidget.MeterAlongside), "ROW");
			FieldLoader.LoadField(meter, nameof(PowerMeterWidget.ParentContainer), "PALETTE");
			sidebar.AddChild(meter);
		}

		[Test]
		public void TheBarsStandAlongTheMeter()
		{
			MeasureAndBuildBars();
			Assert.That(meter.Children, Has.Count.EqualTo(32));
			Assert.That(meter.Children.Select(bar => bar.Bounds.X), Has.All.EqualTo(100));
			Assert.That(meter.Children.Select(bar => bar.Bounds.Y), Is.EqualTo(BarsDownFrom(116)));
		}

		[Test]
		public void TheBarsFollowTheMeterWhereTheLayoutMovesIt()
		{
			MeasureAndBuildBars();

			// As a mod lays its UI out again for a window of a new size.
			meter.Bounds = new WidgetBounds(300, 50, 10, 0);
			MeasureAndBuildBars();
			Assert.That(meter.Children, Has.Count.EqualTo(32));
			Assert.That(meter.Children.Select(bar => bar.Bounds.X), Has.All.EqualTo(300));
			Assert.That(meter.Children.Select(bar => bar.Bounds.Y), Is.EqualTo(BarsDownFrom(146)));
		}

		[Test]
		public void TheBarsStandWhereTheMetersBoundsSayFromTheCornerOfTheUIsRoot()
		{
			// The UI's root stands at the safe area's corner on an iPhone (D-285), and the chrome sets the meter's
			// bounds on the screen, whatever its parents' places.
			var root = new ContainerWidget { Bounds = new WidgetBounds(62, 10, 0, 0) };
			sidebar.Bounds = new WidgetBounds(234, 30, 0, 0);
			root.AddChild(sidebar);
			MeasureAndBuildBars();
			Assert.That(meter.Children.Select(bar => bar.RenderOrigin.X), Has.All.EqualTo(162));
			Assert.That(meter.Children.Select(bar => bar.RenderOrigin.Y), Is.EqualTo(BarsDownFrom(126)));

			// As the safe area changes with a foldable iPhone's screen.
			root.Bounds = new WidgetBounds(0, 0, 0, 0);
			MeasureAndBuildBars();
			Assert.That(meter.Children.Select(bar => bar.RenderOrigin.X), Has.All.EqualTo(100));
			Assert.That(meter.Children.Select(bar => bar.RenderOrigin.Y), Is.EqualTo(BarsDownFrom(116)));
		}

		[Test]
		public void TheBarsStayAsTheyAreWhileTheMeterStays()
		{
			MeasureAndBuildBars();
			var bars = meter.Children.ToList();
			MeasureAndBuildBars();
			Assert.That(meter.Children, Is.EqualTo(bars));
		}

		// What the meter does each tick before it shows the player's power.
		void MeasureAndBuildBars()
		{
			meter.GetSidebar();
			meter.CalculateMeterBarDimensions();
			meter.CheckBarNumber();
		}

		// The tops of the 32 bars, the lowest first: the meter's top plus the palette's height.
		static IEnumerable<int> BarsDownFrom(int lowest) => Enumerable.Range(0, 32).Select(i => lowest - 3 * i);
	}
}
