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

using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using NUnit.Framework;
using OpenRA.Mods.YR.Widgets;

namespace OpenRA.Mods.YR.Tests
{
	/// <summary>
	/// The touch HUD's chrome (docs/design/ios-layouts.md, "The touch HUD's flat buttons"; D-301): its buttons have the
	/// HUD's flat frames and its icons are line icons, so that no faction's art is left in it.
	/// </summary>
	[TestFixture]
	public class TouchHudChromeTest
	{
		static readonly string[] Files = { "yr/ingame-touch-hud.yaml", "yr/touch.yaml" };

		// The frames of each kind of button that isn't the HUD's own: a group's key, and the placement's marks, which
		// stand on the map with no frame.
		static readonly Dictionary<string, string> FramesOfButtons = new()
		{
			{ "ControlGroupButton", "hud-key" },
			{ "MarkButton", "" },
		};

		static IEnumerable<MiniYamlNode> Widgets(string file)
		{
			var path = Path.Combine(TestContext.CurrentContext.TestDirectory, "fixtures", file);
			return MiniYaml.FromFile(path).SelectMany(SelfAndDescendants);
		}

		static IEnumerable<MiniYamlNode> SelfAndDescendants(MiniYamlNode widget)
		{
			var children = widget.Value.NodeWithKeyOrDefault("Children")?.Value.Nodes ?? Enumerable.Empty<MiniYamlNode>();
			return children.SelectMany(SelfAndDescendants).Prepend(widget);
		}

		static string TypeOf(MiniYamlNode widget) => widget.Key.Split('@')[0];

		static string Field(MiniYamlNode widget, string name) => widget.Value.NodeWithKeyOrDefault(name)?.Value.Value;

		[TestCaseSource(nameof(Files))]
		public void TheHudShowsNoFactionsArt(string file)
		{
			foreach (var widget in Widgets(file))
			{
				Assert.That(TypeOf(widget), Is.Not.EqualTo("Image"), $"{widget.Key} in {file} is one of ra2's images");
				Assert.That(Field(widget, "ImageCollection"), Is.Null, $"{widget.Key} in {file} draws ra2's art");
				Assert.That(Field(widget, "Logic") ?? "", Does.Not.Contain("AddFactionSuffixLogic"),
					$"{widget.Key} in {file} takes its faction's art");
			}
		}

		[TestCaseSource(nameof(Files))]
		public void EachButtonHasTheHudsFrames(string file)
		{
			var buttons = Widgets(file).Where(w => TypeOf(w).EndsWith("Button", StringComparison.Ordinal)).ToList();
			Assert.That(buttons, Is.Not.Empty);
			foreach (var button in buttons)
			{
				// A button without the field has ra2's frames; an empty one has none.
				var background = button.Value.NodeWithKeyOrDefault("Background");
				Assert.That(background, Is.Not.Null, $"{button.Key} in {file} has ra2's frames");
				var frames = FramesOfButtons.GetValueOrDefault(TypeOf(button), "hud-button");
				Assert.That(background.Value.Value ?? "", Is.EqualTo(frames), $"{button.Key} in {file}");
			}
		}

		[TestCaseSource(nameof(Files))]
		public void EachLineIconThatTheChromeNamesHasAnIcon(string file)
		{
			foreach (var icon in Widgets(file).Where(w => TypeOf(w) == "LineIcon"))
			{
				var name = Field(icon, "ImageName");
				if (name != null)
					Assert.That(LineIconWidget.IconOf(name), Is.Not.EqualTo(MenuIcon.None), $"{icon.Key} in {file}: {name}");
			}
		}

		// The production logic names a tab's icon by the tab's group, with the state of its queues (ClassicProductionLogic).
		[Test]
		public void EachTabsGroupHasAnIcon()
		{
			var tabs = Widgets("yr/ingame-touch-hud.yaml").Where(w => TypeOf(w) == "ProductionTypeButton").ToList();
			Assert.That(tabs, Has.Count.EqualTo(6));
			foreach (var tab in tabs)
			{
				var name = Field(tab, "ProductionGroup").ToLowerInvariant();
				foreach (var state in new[] { "", "-disabled", "-alert" })
					Assert.That(LineIconWidget.IconOf(name + state), Is.Not.EqualTo(MenuIcon.None), tab.Key + state);
			}
		}
	}
}
