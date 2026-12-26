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
using System.Linq;
using NUnit.Framework;
using OpenRA.Primitives;

namespace OpenRA.Mods.YR.Tests
{
	/// <summary>
	/// The panels that the menus open, as each class of screen lays them out (D-299; docs/design/flat-panels.md). On a
	/// compact screen each is a sheet that fills the screen, with its way back at the left of a bar of 44-point buttons
	/// at its top and its actions in a row of them at its foot; on any other screen it stays common's dialog.
	/// </summary>
	[TestFixture]
	public class PanelSheetChromeTest
	{
		/// <summary>A panel's file and the buttons of its sheet: the way back, the rest of its bar and its foot's row.</summary>
		public sealed class Sheet
		{
			public readonly string File;
			public readonly string Panel;
			public readonly string WayBack;
			public readonly string[] Bar;
			public readonly string[] Foot;

			/// <summary>Groups of widgets that share a place, of which the panel's logic shows one at a time.</summary>
			public readonly string[][] Alternates;

			/// <summary>Groups of widgets that the panel's layout puts in one place and its logic moves apart.</summary>
			public readonly string[][] Apart;

			public Sheet(string file, string panel, string wayBack,
				string[] bar = null, string[] foot = null, string[][] alternates = null, string[][] apart = null)
			{
				File = file;
				Panel = panel;
				WayBack = wayBack;
				Bar = bar ?? Array.Empty<string>();
				Foot = foot ?? Array.Empty<string>();
				Alternates = alternates ?? Array.Empty<string[]>();
				Apart = apart ?? Array.Empty<string[]>();
			}

			/// <summary>Whether <paramref name="a"/> and <paramref name="b"/> are, or stand in, different widgets of one group of alternates.</summary>
			public bool AreAlternates(LaidOutWidget a, LaidOutWidget b) => InDifferentWidgetsOf(Alternates, a, b);

			/// <summary>Whether the panel's logic moves <paramref name="a"/> and <paramref name="b"/>, or what they stand in, apart.</summary>
			public bool AreMovedApart(LaidOutWidget a, LaidOutWidget b) => InDifferentWidgetsOf(Apart, a, b);

			static bool InDifferentWidgetsOf(string[][] groups, LaidOutWidget a, LaidOutWidget b)
			{
				return groups.Any(group =>
				{
					var ofA = group.FirstOrDefault(id => a.SelfAndAncestors().Any(w => w.Id == id));
					var ofB = group.FirstOrDefault(id => b.SelfAndAncestors().Any(w => w.Id == id));
					return ofA != null && ofB != null && ofA != ofB;
				});
			}

			public override string ToString()
			{
				return File;
			}
		}

		// A bar's buttons stand this far from the sheet's top and its foot's row this far from its foot; both are a
		// touch target high.
		const int Margin = 10;
		const int TouchTarget = 44;

		static readonly string[] InvisibleTypes = { "Container", "LogicTicker", "LogicKeyListener", "TooltipContainer" };

		static readonly Sheet[] Sheets =
		{
			new("settings.yaml", "Background@SETTINGS_PANEL", "BACK_BUTTON", bar: new[] { "RESET_BUTTON" }),
			new("lobby.yaml", "Background@SERVER_LOBBY", "DISCONNECT_BUTTON",
				bar: new[]
				{
					"SKIRMISH_TABS/PLAYERS_TAB", "SKIRMISH_TABS/OPTIONS_TAB", "SKIRMISH_TABS/MUSIC_TAB",
					"MULTIPLAYER_TABS/PLAYERS_TAB", "MULTIPLAYER_TABS/OPTIONS_TAB", "MULTIPLAYER_TABS/MUSIC_TAB",
					"MULTIPLAYER_TABS/SERVERS_TAB"
				},
				foot: new[] { "CHANGEMAP_BUTTON", "SLOTS_DROPDOWNBUTTON", "RESET_OPTIONS_BUTTON", "START_GAME_BUTTON" },
				alternates: new[]
				{
					new[] { "SKIRMISH_TABS", "MULTIPLAYER_TABS" },
					new[] { "SLOTS_DROPDOWNBUTTON", "RESET_OPTIONS_BUTTON" }
				}),
			new("map-chooser.yaml", "Background@MAPCHOOSER_PANEL", "BUTTON_CANCEL",
				bar: new[] { "SYSTEM_MAPS_TAB_BUTTON", "REMOTE_MAPS_TAB_BUTTON", "USER_MAPS_TAB_BUTTON" },
				foot: new[] { "RANDOMMAP_BUTTON", "DELETE_MAP_BUTTON", "DELETE_ALL_MAPS_BUTTON", "BUTTON_OK" },
				alternates: new[]
				{
					new[] { "SYSTEM_MAPS_TAB_BUTTON", "REMOTE_MAPS_TAB_BUTTON" },
					new[] { "SYSTEM_MAPS_TAB", "REMOTE_MAPS_TAB", "USER_MAPS_TAB" }
				}),
			new("gamesave-browser.yaml", "Background@GAMESAVE_BROWSER_PANEL", "CANCEL_BUTTON",
				foot: new[] { "DELETE_ALL_BUTTON", "DELETE_BUTTON", "RENAME_BUTTON", "LOAD_BUTTON", "SAVE_BUTTON" },
				alternates: new[] { new[] { "LOAD_BUTTON", "SAVE_BUTTON" } },
				apart: new[] { new[] { "GAME_LIST", "SAVE_WIDGETS" } }),
			new("missionbrowser.yaml", "Background@MISSIONBROWSER_PANEL", "BACK_BUTTON",
				foot: new[]
				{
					"START_BRIEFING_VIDEO_BUTTON", "STOP_BRIEFING_VIDEO_BUTTON", "START_INFO_VIDEO_BUTTON", "STOP_INFO_VIDEO_BUTTON",
					"STARTGAME_BUTTON"
				},
				alternates: new[]
				{
					new[] { "START_BRIEFING_VIDEO_BUTTON", "STOP_BRIEFING_VIDEO_BUTTON" },
					new[] { "START_INFO_VIDEO_BUTTON", "STOP_INFO_VIDEO_BUTTON" },
					new[] { "MISSION_DESCRIPTION_PANEL", "MISSION_OPTIONS" },
					new[] { "MISSION_TABS", "MISSION_MINIFIED_OPTIONS" },
					new[] { "MISSION_MINIFIED_OPTIONS", "MISSION_OPTIONS" }
				}),
			new("replaybrowser.yaml", "Background@REPLAYBROWSER_PANEL", "CANCEL_BUTTON",
				bar: new[] { "FILTERS_BUTTON" },
				foot: new[]
				{
					"FILTER_AND_MANAGE_CONTAINER/MANAGEMENT/MNG_RENSEL_BUTTON", "FILTER_AND_MANAGE_CONTAINER/MANAGEMENT/MNG_DELSEL_BUTTON",
					"FILTER_AND_MANAGE_CONTAINER/MANAGEMENT/MNG_DELALL_BUTTON", "WATCH_BUTTON"
				}),
			new("multiplayer-browser.yaml", "Background@MULTIPLAYER_PANEL", "BACK_BUTTON",
				bar: new[] { "DIRECTCONNECT_BUTTON", "CREATE_BUTTON" },
				foot: new[] { "FILTERS_DROPDOWNBUTTON", "RELOAD_BUTTON", "SELECTED_SERVER/JOIN_BUTTON" }),
			new("musicplayer.yaml", "Background@MUSIC_PANEL", "BACK_BUTTON", alternates: new[] { new[] { "BUTTON_PLAY", "BUTTON_PAUSE" } }),
			new("credits.yaml", "Background@CREDITS_PANEL", "BACK_BUTTON", apart: new[] { new[] { "TAB_CONTAINER", "CREDITS_DISPLAY" } }),
		};

		static readonly Screen[] CompactScreens = Screens.Compact;

		static readonly Screen[] RegularScreens = Screens.Regular;

		static IEnumerable<TestCaseData> SheetsOn(IEnumerable<Screen> screens)
		{
			return Sheets.SelectMany(sheet => screens.Select(screen => new TestCaseData(sheet, screen)));
		}

		static IEnumerable<TestCaseData> SheetsOnCompactScreens() => SheetsOn(CompactScreens);

		static IEnumerable<TestCaseData> SheetsOnRegularScreens() => SheetsOn(RegularScreens);

		static IEnumerable<Screen> AllScreens() => CompactScreens.Concat(RegularScreens);

		static LaidOutWidget Lay(Sheet sheet, Screen screen, string folder = "yr")
		{
			return LaidOutWidget.Load($"{folder}/{sheet.File}", sheet.Panel, screen.Layout);
		}

		static Sheet SheetOf(string file)
		{
			return Sheets.Single(s => s.File == file);
		}

		static bool Inside(Rectangle inner, Rectangle outer)
		{
			return inner.Left >= outer.Left && inner.Top >= outer.Top && inner.Right <= outer.Right && inner.Bottom <= outer.Bottom;
		}

		[TestCaseSource(nameof(SheetsOnCompactScreens))]
		public void TheSheetFillsTheSafeArea(Sheet sheet, Screen screen)
		{
			Assert.That(Lay(sheet, screen).ScreenBounds, Is.EqualTo(new Rectangle(0, 0, screen.Width, screen.Height)));
		}

		[TestCaseSource(nameof(SheetsOnCompactScreens))]
		public void ItsBackdropReachesTheScreensEdges(Sheet sheet, Screen screen)
		{
			var backdrop = Lay(sheet, screen).Children[0];
			var safeArea = screen.Layout.SafeArea;
			var window = screen.Layout.Window;

			Assert.That(backdrop.Key, Is.EqualTo("ColorBackground@SHEET"), "the panel's first widget, drawn under the rest");
			Assert.That(backdrop.Field("Color"), Is.EqualTo("0B1220"), "the windows' ground, as tools/art/flat_chrome.py draws it");
			Assert.That(backdrop.HasLogic("ShowOnCompactScreenLogic"), "only a compact screen shows the backdrop");
			Assert.That(backdrop.ScreenBounds, Is.EqualTo(new Rectangle(-safeArea.Left, -safeArea.Top, window.Width, window.Height)));
		}

		[TestCaseSource(nameof(SheetsOnCompactScreens))]
		public void ItsWayBackIsTheBarsFirstButton(Sheet sheet, Screen screen)
		{
			var wayBack = Lay(sheet, screen).Get(sheet.WayBack);

			Assert.That(wayBack.Type, Is.EqualTo("SheetBarButton"));
			Assert.That(wayBack.Field("Chevron"), Is.EqualTo("True"));
			Assert.That(wayBack.ScreenBounds.Location, Is.EqualTo(new int2(0, Margin)));
			Assert.That(wayBack.ScreenBounds.Height, Is.EqualTo(TouchTarget));
		}

		[TestCaseSource(nameof(Sheets))]
		public void ItsWayBackKeepsCommonsHotkey(Sheet sheet)
		{
			var screen = CompactScreens[0];
			var ours = Lay(sheet, screen).Get(sheet.WayBack);
			var commons = Lay(sheet, screen, "common").Get(sheet.WayBack);

			Assert.That(ours.Field("Key"), Is.EqualTo(commons.Field("Key")));
		}

		[TestCaseSource(nameof(SheetsOnCompactScreens))]
		public void ItsBarAndFootAreRowsOfTouchTargets(Sheet sheet, Screen screen)
		{
			var panel = Lay(sheet, screen);
			foreach (var path in sheet.Bar)
			{
				var button = panel.Get(path).ScreenBounds;
				Assert.That((button.Top, button.Height), Is.EqualTo((Margin, TouchTarget)), $"{path}'s top and height, in the bar");
			}

			foreach (var path in sheet.Foot)
			{
				var button = panel.Get(path).ScreenBounds;
				Assert.That((button.Bottom, button.Height), Is.EqualTo((screen.Height - Margin, TouchTarget)),
					$"{path}'s foot and height, in the foot's row");
			}

			var buttons = sheet.Bar.Concat(sheet.Foot).Prepend(sheet.WayBack).Select(panel.Get).ToList();
			foreach (var button in buttons)
				Assert.That(button.ScreenBounds.Left >= 0 && button.ScreenBounds.Right <= screen.Width, $"{button} stands within the safe area's width");

			for (var i = 0; i < buttons.Count; i++)
				for (var j = i + 1; j < buttons.Count; j++)
					if (!sheet.AreAlternates(buttons[i], buttons[j]))
						Assert.That(buttons[i].ScreenBounds.IntersectsWith(buttons[j].ScreenBounds), Is.False, $"{buttons[i]} overlaps {buttons[j]}");
		}

		// What a compact screen draws of a sheet where the chrome puts it: not the containers, which draw nothing, nor what
		// scrolls inside a scroll panel or what a compact screen hides. The sheet's backdrop reaches past the safe area on
		// purpose.
		static bool StandsOnACompactScreen(LaidOutWidget widget)
		{
			return widget.Key != "ColorBackground@SHEET" && !InvisibleTypes.Contains(widget.Type) && widget.Bounds.Width > 0 && widget.Bounds.Height > 0
				&& !widget.SelfAndAncestors().Any(w => w.HasLogic("HideOnCompactScreenLogic") || (w != widget && w.Type == "ScrollPanel"));
		}

		[TestCaseSource(nameof(SheetsOnCompactScreens))]
		public void EveryWidgetItShowsLiesInsideTheSafeArea(Sheet sheet, Screen screen)
		{
			var safeArea = new Rectangle(0, 0, screen.Width, screen.Height);
			var outside = Lay(sheet, screen).Descendants()
				.Where(w => StandsOnACompactScreen(w) && !Inside(w.ScreenBounds, safeArea))
				.Select(w => w.ToString());

			Assert.That(outside, Is.Empty);
		}

		// The type of a sheet's way back changes, its id doesn't.
		[TestCaseSource(nameof(SheetsOnRegularScreens))]
		public void OnARegularScreenEveryWidgetStandsWhereCommonHasIt(Sheet sheet, Screen screen)
		{
			var ours = Lay(sheet, screen);
			var ourWidgets = ours.Descendants().Prepend(ours).ToDictionary(w => w.IdPath);
			var commons = Lay(sheet, screen, "common");
			var moved = commons.Descendants().Prepend(commons)
				.Where(w => !ourWidgets.TryGetValue(w.IdPath, out var ourWidget) || ourWidget.ScreenBounds != w.ScreenBounds)
				.Select(w => $"{w.IdPath}: common's at {w.ScreenBounds}, ours " +
					(ourWidgets.TryGetValue(w.IdPath, out var ourWidget) ? $"at {ourWidget.ScreenBounds}" : "missing"));

			Assert.That(moved, Is.Empty);
		}

		// What a sheet adds to common's panel, its backdrop, its title and the replays' filters' button and card, only a
		// compact screen shows: by its own logic, or as the button of a group that folds on a compact screen alone.
		[TestCaseSource(nameof(SheetsOnRegularScreens))]
		public void OnARegularScreenWhatTheSheetAddsIsHidden(Sheet sheet, Screen screen)
		{
			var ours = Lay(sheet, screen);
			var commons = Lay(sheet, screen, "common");
			var commonPaths = commons.Descendants().Select(w => w.IdPath).ToHashSet();
			var foldingButton = ours.HasLogic("FlyoutLogic") && ours.LogicArgument("CompactOnly") == "True" ? ours.LogicArgument("Button") : null;
			var shown = ours.Descendants()
				.Where(w => !commonPaths.Contains(w.IdPath) && w.Id != foldingButton
					&& !w.SelfAndAncestors().Any(a => a.HasLogic("ShowOnCompactScreenLogic")))
				.Select(w => w.ToString());

			Assert.That(shown, Is.Empty);
		}

		[TestCaseSource(nameof(AllScreens))]
		public void TheMusicPlayersNoteOfNoMusicStandsOverTheList(Screen screen)
		{
			var panel = Lay(SheetOf("musicplayer.yaml"), screen);

			Assert.That(Inside(panel.Get("NO_MUSIC_LABEL").ScreenBounds, panel.Get("MUSIC_LIST").ScreenBounds));
		}

		// A game's two icons share a place, as a game asks for a password or for an account.
		[TestCaseSource(nameof(AllScreens))]
		public void AServersColumnsStandApart(Screen screen)
		{
			var columns = Lay(SheetOf("multiplayer-browser.yaml"), screen).Get("SERVER_LIST/SERVER_TEMPLATE").Children;
			for (var i = 0; i < columns.Count; i++)
				for (var j = i + 1; j < columns.Count; j++)
					if (columns[i].Type != "Image" || columns[j].Type != "Image")
						Assert.That(columns[i].ScreenBounds.IntersectsWith(columns[j].ScreenBounds), Is.False, $"{columns[i]} overlaps {columns[j]}");
		}

		// The server browser's logic moves the join button to the foot of the chosen game's players where it has some
		// (ServerListLogic).
		[TestCaseSource(nameof(AllScreens))]
		public void TheJoinButtonStaysInsideTheServerBrowserBelowAGamesPlayers(Screen screen)
		{
			var panel = Lay(SheetOf("multiplayer-browser.yaml"), screen);
			var players = panel.Get("SELECTED_SERVER/CLIENT_LIST_CONTAINER").ScreenBounds;
			var join = panel.Get("SELECTED_SERVER/JOIN_BUTTON").ScreenBounds;

			Assert.That(Inside(new Rectangle(join.X, players.Bottom, join.Width, join.Height), panel.ScreenBounds));
		}

		[TestCaseSource(nameof(CompactScreens))]
		public void OnACompactScreenAGamesPlayersFillTheRoomAboveTheJoinButton(Screen screen)
		{
			var panel = Lay(SheetOf("multiplayer-browser.yaml"), screen);
			var players = panel.Get("SELECTED_SERVER/CLIENT_LIST_CONTAINER");
			var join = panel.Get("SELECTED_SERVER/JOIN_BUTTON");
			var list = players.LoadInside("yr/multiplayer-browserpanels.yaml", "ScrollPanel@MULTIPLAYER_CLIENT_LIST", screen.Layout);

			Assert.That(players.Bounds.Bottom, Is.EqualTo(join.Bounds.Top), "the join button stays where it is");
			Assert.That(list.ScreenBounds, Is.EqualTo(players.ScreenBounds));
		}

		// While a game is being saved, the saved games' logic shortens their list by the height of the name's row
		// (GameSaveBrowserLogic).
		[TestCaseSource(nameof(AllScreens))]
		public void TheSavedGamesMakeRoomForTheNameOfTheSave(Screen screen)
		{
			var panel = Lay(SheetOf("gamesave-browser.yaml"), screen);
			var list = panel.Get("GAME_LIST").ScreenBounds;
			var nameRow = panel.Get("SAVE_WIDGETS");
			var name = panel.Get("SAVE_WIDGETS/SAVE_TEXTFIELD").ScreenBounds;
			var save = panel.Get("SAVE_BUTTON").ScreenBounds;

			Assert.That(list.Bottom - nameRow.Bounds.Height, Is.LessThanOrEqualTo(name.Top), "the shortened list's foot");
			Assert.That(name.Bottom, Is.LessThanOrEqualTo(save.Top), "the name's foot");
		}

		// What a finger uses: PLAN's M13 asks each to be a touch target on an iPhone.
		static readonly string[] ControlTypes =
		{
			"Button", "SheetBarButton", "DropDownButton", "Checkbox", "TouchCheckbox", "ExponentialSlider", "TouchSlider", "TextField"
		};

		[TestCaseSource(nameof(SheetsOnCompactScreens))]
		public void EveryControlItShowsIsATouchTarget(Sheet sheet, Screen screen)
		{
			var small = Lay(sheet, screen).Descendants()
				.Where(w => ControlTypes.Contains(w.Type) && StandsOnACompactScreen(w) && w.ScreenBounds.Height < TouchTarget)
				.Select(w => $"{w.IdPath}, {w.ScreenBounds.Height} high");

			Assert.That(small, Is.Empty);
		}

		// The ids of what a compact screen folds behind a button (FlyoutLogic), which stands over the rest while it's open.
		static string[] FoldedOnACompactScreen(LaidOutWidget panel)
		{
			return panel.HasLogic("FlyoutLogic") && panel.LogicArgument("CompactOnly") == "True"
				? panel.LogicArgument("Items").Split(',', StringSplitOptions.TrimEntries)
				: Array.Empty<string>();
		}

		// A finger finds each control apart from the others and from the lists, whose drags scroll them.
		[TestCaseSource(nameof(SheetsOnCompactScreens))]
		public void NoControlItShowsOverlapsAnotherOrAList(Sheet sheet, Screen screen)
		{
			var panel = Lay(sheet, screen);
			var folded = FoldedOnACompactScreen(panel);
			bool IsFolded(LaidOutWidget w) => w.SelfAndAncestors().Any(a => folded.Contains(a.Id));

			var shown = panel.Descendants()
				.Where(w => (ControlTypes.Contains(w.Type) || w.Type == "ScrollPanel") && StandsOnACompactScreen(w))
				.ToList();
			var overlaps = shown.SelectMany((a, i) => shown.Skip(i + 1)
				.Where(b => a.ScreenBounds.IntersectsWith(b.ScreenBounds) && IsFolded(a) == IsFolded(b)
					&& !sheet.AreAlternates(a, b) && !sheet.AreMovedApart(a, b))
				.Select(b => $"{a.IdPath} at {a.ScreenBounds} and {b.IdPath} at {b.ScreenBounds}"));

			Assert.That(overlaps, Is.Empty);
		}

		[TestCaseSource(nameof(CompactScreens))]
		public void OnACompactScreenTheNameOfASaveIsATouchTarget(Screen screen)
		{
			var name = Lay(SheetOf("gamesave-browser.yaml"), screen).Get("SAVE_WIDGETS/SAVE_TEXTFIELD");

			Assert.That(name.Bounds.Height, Is.EqualTo(TouchTarget));
		}

		// Where the credits have tabs, their logic moves the text down by the tabs' height (CreditsLogic).
		[TestCaseSource(nameof(AllScreens))]
		public void TheCreditsTabsStandAboveTheirText(Screen screen)
		{
			var panel = Lay(SheetOf("credits.yaml"), screen);

			Assert.That(panel.Get("TAB_CONTAINER").ScreenBounds.Top, Is.EqualTo(panel.Get("CREDITS_DISPLAY").ScreenBounds.Top));
		}

		[TestCaseSource(nameof(CompactScreens))]
		public void OnACompactScreenTheReplaysFiltersOpenBelowTheBar(Screen screen)
		{
			var card = Lay(SheetOf("replaybrowser.yaml"), screen).Get("FILTER_AND_MANAGE_CONTAINER/FILTERS/FILTERS_CARD");

			Assert.That(card.HasLogic("ShowOnCompactScreenLogic"), "the filters' card, which only a compact screen shows");
			Assert.That(card.ScreenBounds.Top, Is.GreaterThanOrEqualTo(Margin + TouchTarget));
		}

		[TestCaseSource(nameof(CompactScreens))]
		public void OnACompactScreenTheReplaysFiltersCardHoldsThemAboveTheFoot(Screen screen)
		{
			var panel = Lay(SheetOf("replaybrowser.yaml"), screen);
			var filters = panel.Get("FILTER_AND_MANAGE_CONTAINER/FILTERS");
			var card = filters.Get("FILTERS_CARD").ScreenBounds;
			var outside = filters.Descendants()
				.Where(w => w.Id != "FILTERS_CARD" && !InvisibleTypes.Contains(w.Type) && !Inside(w.ScreenBounds, card))
				.Select(w => w.ToString());

			Assert.That(outside, Is.Empty);
			Assert.That(card.Bottom, Is.LessThanOrEqualTo(panel.Get("WATCH_BUTTON").ScreenBounds.Top));
		}
	}
}
