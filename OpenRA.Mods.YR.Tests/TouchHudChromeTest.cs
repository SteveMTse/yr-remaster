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
using System.Globalization;
using System.IO;
using System.Linq;
using NUnit.Framework;
using OpenRA.Mods.YR.Widgets;
using OpenRA.Mods.YR.Widgets.Logic;
using OpenRA.Primitives;

namespace OpenRA.Mods.YR.Tests
{
	/// <summary>
	/// The touch HUD's chrome and the touch controls' (docs/design/ios-layouts.md): their buttons have the HUD's flat
	/// frames and their icons are line icons, so that no faction's art is left in them (D-301); each is a touch target on
	/// a compact screen; and the control groups stand in a strip, or on the closed iPhone Duo in a pad below a Groups
	/// button, with the support powers below them (D-300).
	/// </summary>
	[TestFixture]
	public class TouchHudChromeTest
	{
		// The keys of the closed Duo's pad stand in two rows of five, 44 square and 6 apart, as the board drew them.
		const int TouchTarget = 44;
		const int PadGap = 6;

		static readonly string[] Files = { "yr/ingame-touch-hud.yaml", "yr/touch.yaml" };

		// The frames of each kind of button that isn't the HUD's own: a group's key, and the placement's marks, which
		// stand on the map with no frame.
		static readonly Dictionary<string, string> FramesOfButtons = new()
		{
			{ "ControlGroupButton", "hud-key" },
			{ "MarkButton", "" },
		};

		static IEnumerable<Screen> TouchScreens() => Screens.Compact.Concat(Screens.Regular).Where(s => s.Layout.TouchLayout);

		static IEnumerable<Screen> CompactTouchScreens() => Screens.Compact.Where(s => s.Layout.TouchLayout);

		static IEnumerable<Screen> ScreensWithTheStrip() => TouchScreens().Where(s => !FoldsGroups(s));

		static bool FoldsGroups(Screen screen) => ControlGroupStripLogic.FoldsGroups(screen.Width, screen.Height);

		static LaidOutWidget Hud(Screen screen) =>
			LaidOutWidget.Load("yr/ingame-touch-hud.yaml", "Container@TOUCH_HUD", screen.Layout);

		static LaidOutWidget Controls(Screen screen) =>
			LaidOutWidget.Load("yr/touch.yaml", "Container@TOUCH_CONTROLS", screen.Layout);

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

		// Whether a widget takes a tap within its bounds, as the engine's widgets and yr's do: a label never; a container or
		// an image, a line icon among them, only where the chrome lets no tap through; a background unless the chrome lets
		// taps through it; and any other, a button, another input or yr's ColorBackground, whatever the chrome says.
		static bool TakesTaps(MiniYamlNode widget)
		{
			var clickThrough = Field(widget, "ClickThrough");
			return TypeOf(widget) switch
			{
				"Label" => false,
				"Container" or "Image" or "LineIcon" => clickThrough != null && !bool.Parse(clickThrough),
				"Background" => clickThrough == null || !bool.Parse(clickThrough),
				_ => true,
			};
		}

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

		// The engine gives a tap to the deepest widget that takes it, so a part of a button that takes taps keeps them
		// from the button where it stands.
		[TestCaseSource(nameof(Files))]
		public void NoPartOfAButtonTakesItsTaps(string file)
		{
			var buttons = Widgets(file).Where(w => TypeOf(w).EndsWith("Button", StringComparison.Ordinal));
			foreach (var button in buttons)
				foreach (var part in SelfAndDescendants(button).Skip(1))
					Assert.That(TakesTaps(part), Is.False, $"{part.Key} takes the taps of {button.Key} in {file}");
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

		[Test]
		public void OnlyTheClosedDuoFoldsTheGroups()
		{
			Assert.That(TouchScreens().Where(FoldsGroups).Select(s => s.ToString()), Is.EqualTo(new[] { "closed iPhone Duo" }));
		}

		[Test]
		public void TheClosedDuosPadOpensBelowTheGroupsButton()
		{
			var screen = TouchScreens().Single(FoldsGroups);
			var hud = Hud(screen);
			var controls = Controls(screen);
			var minimap = hud.Get("MINIMAP_FRAME").ScreenBounds;
			var menu = hud.Get("OPTIONS_BUTTON").ScreenBounds;
			var column = hud.Get("COMMAND_COLUMN").ScreenBounds;
			var button = controls.Get("GROUPS_BUTTON").ScreenBounds;
			var pad = controls.Get("PAD").ScreenBounds;
			Assert.That(button.Location, Is.EqualTo(new int2(minimap.Right + 8, menu.Top)),
				"right of the minimap, level with the menu");
			Assert.That(button.Height, Is.EqualTo(TouchTarget));
			Assert.That(pad.Top, Is.EqualTo(button.Bottom + PadGap));

			var keys = controls.Get("PAD_KEYS");
			var key = controls.Get("PAD_KEY_TEMPLATE").Bounds.Size;
			Assert.That(key, Is.EqualTo(new Size(TouchTarget, TouchTarget)));
			Assert.That(keys.Bounds.Size, Is.EqualTo(new Size(5 * TouchTarget + 4 * PadGap, 2 * TouchTarget + PadGap)),
				"two rows of five, as far apart as the logic puts them");

			var screenBounds = new Rectangle(0, 0, screen.Width, screen.Height);
			for (var group = 0; group < 10; group++)
			{
				var place = keys.ScreenBounds.Location + ControlGroupStripLogic.PadPlace(group, key, PadGap);
				var bounds = new Rectangle(place, key);
				Assert.That(keys.ScreenBounds.Contains(bounds) && pad.Contains(bounds) && screenBounds.Contains(bounds),
					$"key {group}");
				Assert.That(bounds.IntersectsWith(menu) || bounds.IntersectsWith(column), Is.False, $"key {group}");
			}

			var hint = controls.Get("HINT").ScreenBounds;
			Assert.That(pad.Contains(hint) && hint.Top >= keys.ScreenBounds.Bottom, "the hint below the keys");
		}

		[TestCaseSource(nameof(ScreensWithTheStrip))]
		public void TheOtherScreensKeepTheStripInOneRow(Screen screen)
		{
			var hud = Hud(screen);
			var controls = Controls(screen);
			var strip = controls.Get("STRIP");
			var groups = controls.Get("GROUPS").ScreenBounds;
			var key = controls.Get("GROUP_TEMPLATE").Bounds.Size;
			var spacing = int.Parse(controls.Get("CONTROL_GROUP_STRIP").LogicArgument("Spacing"),
				NumberFormatInfo.InvariantInfo);
			var row = new Rectangle(groups.X, groups.Y, 10 * key.Width + 9 * spacing, key.Height);
			Assert.That(strip.ScreenBounds.Left, Is.GreaterThan(hud.Get("MINIMAP_FRAME").ScreenBounds.Right));
			Assert.That(row.Right, Is.LessThanOrEqualTo(hud.Get("OPTIONS_BUTTON").ScreenBounds.Left), "clear of the menu");
		}

		[TestCaseSource(nameof(TouchScreens))]
		public void TheSupportPowersStandBelowTheGroups(Screen screen)
		{
			var player = LaidOutWidget.Load("yr/ingame-player.yaml", "Container@PLAYER_WIDGETS", screen.Layout);
			var powers = player.Get("SUPPORT_POWERS").ScreenBounds;
			Assert.That(player.Get("SUPPORT_POWER_TIMER").ScreenBounds.Top, Is.EqualTo(powers.Top));

			// On the closed Duo at the left edge below the credits, where the strip stood before; elsewhere below the
			// strip.
			var folds = FoldsGroups(screen);
			var above = folds ? Hud(screen).Get("STATUS").ScreenBounds : Controls(screen).Get("STRIP").ScreenBounds;
			var gap = folds ? PadGap : 4;
			Assert.That(powers.Location, Is.EqualTo(new int2(above.Left, above.Bottom + gap)));
		}

		[TestCaseSource(nameof(CompactTouchScreens))]
		public void EachButtonIsATouchTarget(Screen screen)
		{
			foreach (var root in new[] { Hud(screen), Controls(screen) })
				foreach (var button in root.Descendants().Where(w => w.Type.EndsWith("Button", StringComparison.Ordinal)))
					Assert.That(button.Bounds.Width >= TouchTarget && button.Bounds.Height >= TouchTarget,
						$"{button.IdPath}: {button.Bounds.Size}");
		}
	}
}
