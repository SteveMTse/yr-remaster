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

namespace OpenRA.Mods.YR.Tests
{
	/// <summary>
	/// The rows of the lobby's lists and of the dropdowns' lists, which a compact screen makes a touch target high, as
	/// PLAN's M13 asks of an iPhone's controls (docs/design/ios-layouts.md); on any other screen they stay common's.
	/// </summary>
	[TestFixture]
	public class ListRowsChromeTest
	{
		const int TouchTarget = 44;

		// ScrollPanelWidget's scroll bar, which stands at the right of its list.
		const int ScrollBarWidth = 24;

		// What a dropdown's button gives its list as DROPDOWN_WIDTH: its own width.
		static readonly Dictionary<string, int> ADropdownsWidth = new() { { "DROPDOWN_WIDTH", 160 } };

		static readonly string[] ControlTypes = { "Button", "DropDownButton", "Checkbox", "TouchCheckbox", "TextField" };

		static readonly (string File, string List)[] DropdownLists =
		{
			("dropdowns.yaml", "ScrollPanel@LABEL_DROPDOWN_TEMPLATE"),
			("dropdowns.yaml", "ScrollPanel@PLAYERACTION_DROPDOWN_TEMPLATE"),
			("dropdowns.yaml", "ScrollPanel@TEAM_DROPDOWN_TEMPLATE"),
			("dropdowns.yaml", "ScrollPanel@SPAWN_DROPDOWN_TEMPLATE"),
			("dropdowns.yaml", "ScrollPanel@SPECTATOR_DROPDOWN_TEMPLATE"),
			("dropdowns.yaml", "ScrollPanel@SPECTATOR_LABEL_DROPDOWN_TEMPLATE"),
			("lobby-players.yaml", "ScrollPanel@FACTION_DROPDOWN_TEMPLATE"),
		};

		static readonly string[] PlayerRows =
		{
			"TEMPLATE_EDITABLE_PLAYER", "TEMPLATE_NONEDITABLE_PLAYER", "TEMPLATE_EMPTY",
			"TEMPLATE_EDITABLE_SPECTATOR", "TEMPLATE_NONEDITABLE_SPECTATOR", "TEMPLATE_NEW_SPECTATOR"
		};

		// The lobby shows a player's name where it may change it and the slot's options where it may change the slot.
		static readonly string[][] PlayerRowAlternates = { new[] { "NAME", "SLOT_OPTIONS" } };

		static readonly string[] OptionRows = { "CHECKBOX_ROW_TEMPLATE", "DROPDOWN_ROW_TEMPLATE" };

		static IEnumerable<TestCaseData> On(IEnumerable<object> items, IEnumerable<Screen> screens)
		{
			return items.SelectMany(item => screens.Select(screen => item is (string file, string list)
				? new TestCaseData(file, list, screen)
				: new TestCaseData(item, screen)));
		}

		static IEnumerable<TestCaseData> DropdownListsOnCompactScreens() => On(DropdownLists.Cast<object>(), Screens.Compact);

		static IEnumerable<TestCaseData> DropdownListsOnRegularScreens() => On(DropdownLists.Cast<object>(), Screens.Regular);

		static IEnumerable<TestCaseData> PlayerRowsOnCompactScreens() => On(PlayerRows, Screens.Compact);

		// A narrow screen's columns close up (D-287), so on it only where a row's widgets stand up and down is common's.
		static IEnumerable<TestCaseData> PlayerRowsOnWideRegularScreens() =>
			On(PlayerRows, Screens.Regular.Where(s => s.Width >= CompactScreen.NarrowWidth));

		static IEnumerable<TestCaseData> PlayerRowsOnNarrowRegularScreens() =>
			On(PlayerRows, Screens.Regular.Where(s => s.Width < CompactScreen.NarrowWidth));

		static IEnumerable<TestCaseData> OptionRowsOnCompactScreens() => On(OptionRows, Screens.Compact);

		static IEnumerable<TestCaseData> OptionRowsOnRegularScreens() => On(OptionRows, Screens.Regular);

		// A list in the lobby's top panels, where LobbyLogic loads its bin.
		static LaidOutWidget LobbyList(Screen screen, string bin, string list, string folder = "yr")
		{
			var lobby = LaidOutWidget.Load("yr/lobby.yaml", "Background@SERVER_LOBBY", screen.Layout);
			var file = bin == "LOBBY_PLAYER_BIN" ? "lobby-players.yaml" : "lobby-options.yaml";
			return lobby.Get("TOP_PANELS_ROOT").LoadInside($"{folder}/{file}", $"Container@{bin}", screen.Layout).Get(list);
		}

		static LaidOutWidget PlayersRow(Screen screen, string row, string folder = "yr")
		{
			return LobbyList(screen, "LOBBY_PLAYER_BIN", "LOBBY_PLAYERS", folder).Get(row);
		}

		static LaidOutWidget OptionsRow(Screen screen, string row, string folder = "yr")
		{
			return LobbyList(screen, "LOBBY_OPTIONS_BIN", "LOBBY_OPTIONS", folder).Get(row);
		}

		static IEnumerable<LaidOutWidget> SelfAndDescendants(LaidOutWidget widget) => widget.Descendants().Prepend(widget);

		// Where each widget stands, by its id: a compact screen's checkboxes are touch checkboxes, which keep their ids.
		static IEnumerable<string> Places(LaidOutWidget widget) => SelfAndDescendants(widget).Select(w => $"{w.IdPath} at {w.ScreenBounds}");

		static IEnumerable<string> SmallControls(LaidOutWidget row)
		{
			return row.Descendants()
				.Where(w => ControlTypes.Contains(w.Type) && w.Bounds.Height < TouchTarget)
				.Select(w => $"{w.IdPath}, {w.Bounds.Height} high");
		}

		// What stands above or below a row, where the next row or the one before would draw over it.
		static IEnumerable<string> OutsideItsHeight(LaidOutWidget row)
		{
			return row.Descendants()
				.Where(w => w.ScreenBounds.Top < row.ScreenBounds.Top || w.ScreenBounds.Bottom > row.ScreenBounds.Bottom)
				.Select(w => w.ToString());
		}

		[TestCaseSource(nameof(DropdownListsOnCompactScreens))]
		public void OnACompactScreenADropdownsRowIsATouchTargetHigh(string file, string list, Screen screen)
		{
			var row = LaidOutWidget.Load($"yr/{file}", list, screen.Layout, ADropdownsWidth).Get("TEMPLATE");

			Assert.That(row.Bounds.Height, Is.GreaterThanOrEqualTo(TouchTarget));
			Assert.That(OutsideItsHeight(row), Is.Empty);
		}

		[TestCaseSource(nameof(DropdownListsOnRegularScreens))]
		public void OnARegularScreenADropdownsListStandsWhereCommonHasIt(string file, string list, Screen screen)
		{
			var ours = LaidOutWidget.Load($"yr/{file}", list, screen.Layout, ADropdownsWidth);
			var commons = LaidOutWidget.Load($"common/{file}", list, screen.Layout, ADropdownsWidth);

			Assert.That(Places(ours), Is.EqualTo(Places(commons)));
		}

		[TestCaseSource(nameof(PlayerRowsOnCompactScreens))]
		public void OnACompactScreenEachControlOfAPlayersRowIsATouchTarget(string row, Screen screen)
		{
			var template = PlayersRow(screen, row);

			Assert.That(template.Bounds.Height, Is.GreaterThanOrEqualTo(TouchTarget));
			Assert.That(SmallControls(template), Is.Empty);
			Assert.That(OutsideItsHeight(template), Is.Empty);
		}

		// A narrow screen's columns close up to fit (D-287), where the larger ready checkbox would reach under the scroll bar.
		[TestCaseSource(nameof(PlayerRowsOnCompactScreens))]
		public void OnACompactScreenAPlayersRowStandsLeftOfTheListsScrollBar(string row, Screen screen)
		{
			var list = LobbyList(screen, "LOBBY_PLAYER_BIN", "LOBBY_PLAYERS");
			var scrollBar = list.ScreenBounds.Right - ScrollBarWidth;
			var under = list.Get(row).Descendants()
				.Where(w => (ControlTypes.Contains(w.Type) || w.Type == "Image") && w.ScreenBounds.Right > scrollBar)
				.Select(w => w.ToString());

			Assert.That(under, Is.Empty);
		}

		[TestCaseSource(nameof(PlayerRowsOnCompactScreens))]
		public void OnACompactScreenAPlayersRowsControlsStandApart(string row, Screen screen)
		{
			bool AreAlternates(LaidOutWidget a, LaidOutWidget b) => PlayerRowAlternates.Any(ids => ids.Contains(a.Id) && ids.Contains(b.Id));
			var controls = PlayersRow(screen, row).Descendants().Where(w => ControlTypes.Contains(w.Type)).ToList();
			var overlaps = controls.SelectMany((a, i) => controls.Skip(i + 1)
				.Where(b => a.ScreenBounds.IntersectsWith(b.ScreenBounds) && !AreAlternates(a, b))
				.Select(b => $"{a} and {b}"));

			Assert.That(overlaps, Is.Empty);
		}

		[TestCaseSource(nameof(PlayerRowsOnWideRegularScreens))]
		public void OnAWideRegularScreenAPlayersRowStandsWhereCommonHasIt(string row, Screen screen)
		{
			Assert.That(Places(PlayersRow(screen, row)), Is.EqualTo(Places(PlayersRow(screen, row, "common"))));
		}

		[TestCaseSource(nameof(PlayerRowsOnNarrowRegularScreens))]
		public void OnANarrowRegularScreenAPlayersRowIsAsHighAsCommons(string row, Screen screen)
		{
			static IEnumerable<string> Heights(LaidOutWidget template) =>
				SelfAndDescendants(template).Select(w => $"{w.IdPath} at {w.ScreenBounds.Y}, {w.Bounds.Height} high");

			Assert.That(Heights(PlayersRow(screen, row)), Is.EqualTo(Heights(PlayersRow(screen, row, "common"))));
		}

		[TestCaseSource(nameof(OptionRowsOnCompactScreens))]
		public void OnACompactScreenEachControlOfAnOptionsRowIsATouchTarget(string row, Screen screen)
		{
			var template = OptionsRow(screen, row);

			Assert.That(SmallControls(template), Is.Empty);
			Assert.That(OutsideItsHeight(template), Is.Empty);
		}

		[TestCaseSource(nameof(OptionRowsOnRegularScreens))]
		public void OnARegularScreenAnOptionsRowStandsWhereCommonHasIt(string row, Screen screen)
		{
			Assert.That(Places(OptionsRow(screen, row)), Is.EqualTo(Places(OptionsRow(screen, row, "common"))));
		}
	}
}
