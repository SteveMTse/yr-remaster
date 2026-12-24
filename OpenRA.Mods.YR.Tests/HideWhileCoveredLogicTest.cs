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
using OpenRA.Mods.YR.Widgets.Logic;
using OpenRA.Widgets;

namespace OpenRA.Mods.YR.Tests
{
	[TestFixture]
	public class HideWhileCoveredLogicTest
	{
		// The observer's chrome on a phone 750 wide: the statistics at the top left, with a table and a graph that
		// their own logic shows through Visible, and the radar's column at the right, the view's selector below it.
		ContainerWidget statistics;
		ContainerWidget table;
		ContainerWidget graph;
		ContainerWidget radar;
		ContainerWidget selector;
		HideWhileCoveredLogic logic;

		[SetUp]
		public void SetUp()
		{
			var root = new ContainerWidget { Bounds = new WidgetBounds(0, 0, 750, 382) };
			radar = Add(root, "RADAR", new WidgetBounds(545, 5, 200, 200));
			selector = Add(root, "SELECTOR", new WidgetBounds(545, 210, 200, 74));
			statistics = Add(root, "STATISTICS", new WidgetBounds(5, 5, 740, 250));
			table = Add(statistics, "TABLE", new WidgetBounds(0, 74, 400, 246));
			graph = Add(statistics, "GRAPH", new WidgetBounds(0, 49, 740, 271));
			table.Visible = false;
			graph.Visible = false;
		}

		[TearDown]
		public void TearDown()
		{
			logic?.Dispose();
		}

		[Test]
		public void ATableThatReachesTheRadarHidesIt()
		{
			Follow();
			Show(table, 700);
			Assert.That(radar.IsVisible(), Is.False);
		}

		[Test]
		public void ATableClearOfTheRadarLeavesIt()
		{
			Follow();
			Show(table, 400);
			Assert.That(radar.IsVisible(), Is.True);
		}

		[Test]
		public void AHiddenTableHidesNothing()
		{
			Follow();
			table.Bounds.Width = 700;
			Assert.That(radar.IsVisible(), Is.True);
		}

		[Test]
		public void AGraphHidesTheWholeColumn()
		{
			Follow();
			graph.Visible = true;
			Assert.That(radar.IsVisible(), Is.False);
			Assert.That(selector.IsVisible(), Is.False);
		}

		[Test]
		public void TheRadarFollowsTheTableThatShows()
		{
			Follow();
			Show(table, 700);
			Show(table, 400);
			Assert.That(radar.IsVisible(), Is.True);

			table.Visible = false;
			graph.Visible = true;
			Assert.That(radar.IsVisible(), Is.False);
		}

		[Test]
		public void EachWidgetHidesOnlyWhereItIsCovered()
		{
			table.Bounds.Height = 120;
			Follow();
			Show(table, 700);
			Assert.That(radar.IsVisible(), Is.False);
			Assert.That(selector.IsVisible(), Is.True);
		}

		[Test]
		public void TheStatisticsPlaceCountsWithItsParts()
		{
			Follow();
			Show(table, 539);
			Assert.That(radar.IsVisible(), Is.True);

			statistics.Bounds.X = 10;
			Assert.That(radar.IsVisible(), Is.False);
		}

		[Test]
		public void ACoveredWidgetKeepsItsOwnCondition()
		{
			var selectorShown = false;
			selector.IsVisible = () => selectorShown;
			Follow();
			Assert.That(selector.IsVisible(), Is.False);

			selectorShown = true;
			Assert.That(selector.IsVisible(), Is.True);
		}

		void Follow()
		{
			var args = new Dictionary<string, MiniYaml>
			{
				{ "Parts", Ids("TABLE", "GRAPH") },
				{ "Beside", Ids("RADAR", "SELECTOR") },
			};

			logic = new HideWhileCoveredLogic(statistics, args);
		}

		static MiniYaml Ids(params string[] ids)
		{
			return new MiniYaml("", ids.Select(id => new MiniYamlNode(id, "")));
		}

		static void Show(Widget part, int width)
		{
			part.Bounds.Width = width;
			part.Visible = true;
		}

		static ContainerWidget Add(Widget parent, string id, WidgetBounds bounds)
		{
			var child = new ContainerWidget { Id = id, Bounds = bounds };
			parent.AddChild(child);
			return child;
		}
	}
}
