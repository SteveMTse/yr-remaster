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
using OpenRA.Mods.YR.Widgets.Logic;
using OpenRA.Widgets;

namespace OpenRA.Mods.YR.Tests
{
	[TestFixture]
	public class HideTooltipsOnTouchScreenLogicTest
	{
		// A tooltip container is a widget whose one child is the tooltip it holds; the engine's own reads the
		// game's settings, which a test has none of.
		ContainerWidget container;
		bool delayOver;
		HideTooltipsOnTouchScreenLogic logic;

		[SetUp]
		public void SetUp()
		{
			container = new ContainerWidget();
			delayOver = true;
			container.IsVisible = () => delayOver;
		}

		[TearDown]
		public void TearDown()
		{
			logic?.Dispose();
		}

		[Test]
		public void OnATouchScreenTheWorldsTooltipIsHidden()
		{
			Follow(touchScreen: true);
			Hold("WORLD_TOOLTIP");
			Assert.That(container.IsVisible(), Is.False);
		}

		[Test]
		public void OnATouchScreenAButtonsTooltipShows()
		{
			Follow(touchScreen: true);
			Hold("BUTTON_TOOLTIP");
			Assert.That(container.IsVisible(), Is.True);
		}

		[Test]
		public void TheWorldsTooltipShowsAgainOnceAButtonsTakesItsPlace()
		{
			Follow(touchScreen: true);
			Hold("WORLD_TOOLTIP");
			container.RemoveChildren();
			Hold("BUTTON_TOOLTIP");
			Assert.That(container.IsVisible(), Is.True);
		}

		[Test]
		public void AnEmptyContainerShowsAsTheEngineHasIt()
		{
			Follow(touchScreen: true);
			Assert.That(container.IsVisible(), Is.True);
			delayOver = false;
			Assert.That(container.IsVisible(), Is.False);
		}

		[Test]
		public void BeforeTheTooltipsDelayNothingShows()
		{
			Follow(touchScreen: true);
			Hold("BUTTON_TOOLTIP");
			delayOver = false;
			Assert.That(container.IsVisible(), Is.False);
		}

		[Test]
		public void WithAPointerTheWorldsTooltipShows()
		{
			Follow(touchScreen: false);
			Hold("WORLD_TOOLTIP");
			Assert.That(container.IsVisible(), Is.True);
		}

		void Follow(bool touchScreen)
		{
			var tooltips = new MiniYaml("", new[] { new MiniYamlNode("WORLD_TOOLTIP", "") });
			var args = new Dictionary<string, MiniYaml> { { "Tooltips", tooltips } };
			logic = new HideTooltipsOnTouchScreenLogic(container, args, touchScreen);
		}

		void Hold(string tooltip)
		{
			container.AddChild(new ContainerWidget { Id = tooltip });
		}
	}
}
