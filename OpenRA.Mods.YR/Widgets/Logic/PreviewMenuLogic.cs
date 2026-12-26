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
using OpenRA.Graphics;
using OpenRA.Mods.Common.Widgets;
using OpenRA.Mods.YR.Traits;
using OpenRA.Primitives;
using OpenRA.Widgets;

namespace OpenRA.Mods.YR.Widgets.Logic
{
	/// <summary>
	/// Main menu 2 (docs/design/ios-layouts.md), on the Mac and in the touch layout of iOS alike: a list of entries at the
	/// left and the chosen entry's preview at the right, in place of the classic menus. It shows wherever one of them
	/// would, and its buttons click the classic menus' buttons, so that every panel opens, and comes back to the menu,
	/// as from the classic menu (D-295). Its first entry, while one waits, is the game that iOS ended the app with in the
	/// background (D-294).
	/// </summary>
	public class PreviewMenuLogic : ChromeLogic, INotifyRelayout
	{
		// The entries that do more than click a classic button: the waiting game's, and the one whose preview shows the
		// extras' buttons in place of one.
		const string ContinueEntry = "CONTINUE";
		const string ExtrasEntry = "EXTRAS";

		// The waypoint of the menu's map that its preview shows (docs/design/ios-layouts.md, "The menu's base").
		const string FocusWaypoint = "MenuFocus";

		[FluentReference]
		const string SkirmishSaved = "label-preview-menu-skirmish-saved";

		[FluentReference]
		const string MissionSaved = "label-preview-menu-mission-saved";

		readonly ModData modData;
		readonly WorldRenderer worldRenderer;
		readonly WPos? focus;
		readonly MenuLayouts layout;
		readonly Widget menu;
		readonly Widget entriesContainer;
		readonly Widget footer;
		readonly Widget preview;
		readonly Widget caption;
		readonly LabelWidget kicker;
		readonly LabelWidget headline;
		readonly LabelWidget detail;
		readonly ButtonWidget action;
		readonly Widget extras;
		readonly FlatButtonWidget[] extrasButtons;
		readonly string headlineFont;
		readonly string compactHeadlineFont;
		readonly int spacing;
		readonly int gap;
		readonly int minTextWidth;

		// The entries shown, and the classic button that each one's preview button clicks, or null for the two above.
		// Continue, shown while a game waits, leaves them if the waiting game's save goes; the game is null without it.
		MenuEntryWidget[] entries;
		ButtonWidget[] classicButtons;
		WaitingGame waiting;

		int chosen;
		string kickerText;
		string headlineText;
		string detailText;
		string actionText;
		string shownKicker;
		string shownHeadline;
		string shownDetail;
		bool continuing;
		bool shownBefore;
		bool footerFits;

		[ObjectCreator.UseCtor]
		public PreviewMenuLogic(Widget widget, World world, WorldRenderer worldRenderer, ModData modData,
			Dictionary<string, MiniYaml> logicArgs)
		{
			this.modData = modData;
			this.worldRenderer = worldRenderer;
			focus = FindFocus(world.Map);
			layout = Game.Settings.Graphics.TouchLayout ? MenuLayouts.Touch : MenuLayouts.Classic;
			spacing = Argument(logicArgs, "Spacing", 4);
			gap = Argument(logicArgs, "Gap", 16);
			minTextWidth = Argument(logicArgs, "MinTextWidth", 240);

			// MainMenuLogic, which comes first, shows one classic menu at a time, and none behind a panel or a prompt. They
			// stay hidden, for the handlers that it gave their buttons.
			var classicMenus = widget.Get("MENUS");
			var classic = classicMenus.Children.ToArray();
			classicMenus.IsVisible = () => false;
			menu = widget.Get("PREVIEW_MENU");
			menu.IsVisible = () =>
			{
				foreach (var shown in classic)
					if (shown.IsVisible())
						return true;

				return false;
			};

			waiting = ResumableGame.FindWaitingGame(modData);
			entriesContainer = menu.Get("ENTRIES");
			var shownEntries = new List<MenuEntryWidget>();
			foreach (var entry in entriesContainer.Children.OfType<MenuEntryWidget>())
			{
				if (entry.Layouts.HasFlag(layout) && (entry.Id != ContinueEntry || waiting != null))
					shownEntries.Add(entry);
				else
					entry.IsVisible = () => false;
			}

			entries = shownEntries.ToArray();
			if (!entries.Any(e => e.Id == ContinueEntry))
				waiting = null;

			classicButtons = new ButtonWidget[entries.Length];
			for (var i = 0; i < entries.Length; i++)
			{
				// Each entry finds its place as it is asked for, which moves up if Continue leaves.
				var entry = entries[i];
				entry.IsHighlighted = () => entries[chosen] == entry;
				entry.OnClick = () => Choose(Array.IndexOf(entries, entry));

				// An entry's key, such as the Mac's Cmd+O for Load game, chooses it and does what the preview's button does.
				entry.OnKeyPress = _ => ChooseAndAct(Array.IndexOf(entries, entry));
				entry.ShowsKey = layout == MenuLayouts.Classic;
				if (entry.Id == ContinueEntry || entry.Id == ExtrasEntry)
					continue;

				if (entry.Clicks == null)
					throw new InvalidOperationException($"The main menu's entry {entry.Id} names no classic button to click.");

				classicButtons[i] = widget.Get<ButtonWidget>(entry.Clicks);
			}

			preview = menu.Get("PREVIEW");
			caption = preview.Get("CAPTION");
			kicker = caption.Get<LabelWidget>("KICKER");
			headline = caption.Get<LabelWidget>("HEADLINE");
			detail = caption.Get<LabelWidget>("DETAIL");
			kicker.GetText = () => shownKicker;
			headline.GetText = () => shownHeadline;
			detail.GetText = () => shownDetail;
			headlineFont = headline.Font;
			compactHeadlineFont = logicArgs.TryGetValue("CompactHeadlineFont", out var font) ? font.Value : headlineFont;

			action = caption.Get<ButtonWidget>("ACTION");
			action.IsVisible = () => entries[chosen].Id != ExtrasEntry;
			action.GetText = () => actionText;
			action.OnClick = Act;

			// While Continue loads its save, nothing else may start a game: the engine's Load closes its window meanwhile.
			action.IsDisabled = () =>
				continuing || (entries[chosen].Id != ContinueEntry && (classicButtons[chosen]?.IsDisabled() ?? true));

			extras = caption.Get("EXTRAS_BUTTONS");
			extras.IsVisible = () => entries[chosen].Id == ExtrasEntry;
			var shownExtras = new List<FlatButtonWidget>();
			foreach (var button in extras.Children.OfType<FlatButtonWidget>())
			{
				if (!button.Layouts.HasFlag(layout))
				{
					button.IsVisible = () => false;
					continue;
				}

				var clicked = widget.Get<ButtonWidget>(button.Clicks);
				button.OnClick = () => clicked.OnClick();
				button.IsDisabled = () => continuing || clicked.IsDisabled();
				shownExtras.Add(button);
			}

			extrasButtons = shownExtras.ToArray();

			// A keyboard chooses with its arrows and starts with Return, as the Mac's list says at its foot, where the
			// entries leave it room.
			footer = menu.Get("FOOTER");
			footer.IsVisible = () => layout == MenuLayouts.Classic && footerFits;
			menu.Get<LogicKeyListenerWidget>("KEYS").AddHandler(HandleKey);

			PlaceEntries();
			Choose(0);
			ShowFocus();
		}

		// The map's definitions say where the waypoint stands before the world spawns it, whichever of the world's traits
		// loads this menu.
		static WPos? FindFocus(Map map)
		{
			foreach (var definition in map.ActorDefinitions)
			{
				if (definition.Key != FocusWaypoint)
					continue;

				var reference = new ActorReference(definition.Value.Value, definition.Value.ToDictionary());
				return map.CenterOfCell(reference.Get<LocationInit>().Value);
			}

			return null;
		}

		// The preview is the menu's only window onto the map, and its caption covers its foot, so the view puts the focus
		// in the middle of the part above the caption rather than the screen's. It stays there as other entries change
		// the caption.
		void ShowFocus()
		{
			if (focus == null)
				return;

			var viewport = worldRenderer.Viewport;
			var screen = Game.Renderer.Resolution;
			var middle = new int2(screen.Width / 2, screen.Height / 2);
			var bounds = preview.RenderBounds;
			var open = new Rectangle(bounds.X, bounds.Y, bounds.Width, caption.Bounds.Y);
			var offset = PreviewMenuLayout.ViewOffset(open, screen);
			var centre = worldRenderer.ScreenPxPosition(focus.Value)
				+ viewport.ViewToWorldPx(middle) - viewport.ViewToWorldPx(middle + offset);
			viewport.Center(worldRenderer.ProjectedPosition(centre));
		}

		static int Argument(Dictionary<string, MiniYaml> logicArgs, string name, int fallback)
		{
			return logicArgs.TryGetValue(name, out var value) ? FieldLoader.GetValue<int>(name, value.Value) : fallback;
		}

		static string Message(string key) => string.IsNullOrEmpty(key) ? "" : FluentProvider.GetMessage(key);

		void Choose(int index)
		{
			chosen = index;
			var entry = entries[index];
			kickerText = Message(entry.Kicker);
			actionText = Message(entry.Action);
			if (entry.Id == ContinueEntry)
			{
				headlineText = waiting.Map.Title;
				detailText = FluentProvider.GetMessage(waiting.IsMission ? MissionSaved : SkirmishSaved);
			}
			else
			{
				headlineText = Message(entry.Headline);
				detailText = Message(entry.Detail);
			}

			LayOutCaption();
		}

		void ChooseAndAct(int index)
		{
			Choose(index);
			if (action.IsVisible() && !action.IsDisabled())
				action.OnClick();
		}

		void Act()
		{
			if (entries[chosen].Id != ContinueEntry)
			{
				classicButtons[chosen].OnClick();
				return;
			}

			// The Load game panel, which the menu opens, can delete or rename the save while the menu waits behind it,
			// or give another save its name: the card then names that game before a tap loads it.
			var game = ResumableGame.FindWaitingGame(modData);
			if (game == null)
			{
				DropContinue();
				return;
			}

			if (game.Map.Uid != waiting.Map.Uid)
			{
				waiting = game;
				Choose(chosen);
				return;
			}

			// The save takes a moment to load; a second tap meanwhile would start it again.
			continuing = true;
			ResumableGame.Resume(game);
		}

		// As a panel that the menu opened closes, the menu shows again: one that the Load game panel was may have
		// deleted or renamed the waiting game's save, which the menu then no longer offers.
		public override void Tick()
		{
			var shown = menu.IsVisible();
			if (shown && !shownBefore && waiting != null && InterruptedGame.Of(modData).Peek() == null)
				DropContinue();

			shownBefore = shown;
		}

		// Continue comes back only with the next menu.
		void DropContinue()
		{
			var at = Array.FindIndex(entries, e => e.Id == ContinueEntry);
			var nowChosen = PreviewMenuLayout.ChosenAfterRemoval(chosen, at, entries.Length);
			entries[at].IsVisible = () => false;
			entries = entries.Where((_, i) => i != at).ToArray();
			classicButtons = classicButtons.Where((_, i) => i != at).ToArray();
			waiting = null;
			PlaceEntries();
			Choose(nowChosen);
		}

		bool HandleKey(KeyInput e)
		{
			if (e.Event != KeyInputEvent.Down)
				return false;

			switch (e.Key)
			{
				case Keycode.UP:
					Choose(Math.Max(chosen - 1, 0));
					return true;
				case Keycode.DOWN:
					Choose(Math.Min(chosen + 1, entries.Length - 1));
					return true;
				case Keycode.RETURN:
				case Keycode.KP_ENTER:
					ChooseAndAct(chosen);
					return true;
				default:
					return false;
			}
		}

		void INotifyRelayout.Relayout(WindowLayout before, WindowLayout after)
		{
			PlaceEntries();
			LayOutCaption();
			ShowFocus();
		}

		void PlaceEntries()
		{
			var tops = PreviewMenuLayout.Stack(0, spacing, entries.Select(e => e.Bounds.Height).ToArray());
			for (var i = 0; i < entries.Length; i++)
				entries[i].Bounds.Y = tops[i];

			// In a short window the Mac's eight entries reach the list's foot, where the hint would draw over the last.
			var last = entries[^1];
			footerFits = entriesContainer.Bounds.Y + last.Bounds.Bottom <= footer.Bounds.Y;
		}

		// The caption stands at the preview's foot: the kind of the entry, its headline and a line of detail, and the
		// button that does what the entry offers, beside the text where the preview leaves the text room, else below it,
		// as wide as the text. Extras shows its buttons below the text instead, in as many rows as they need.
		void LayOutCaption()
		{
			headline.Font = CompactScreen.IsCompact(CompactScreen.ScreenHeight()) ? compactHeadlineFont : headlineFont;

			// The chrome gives the labels' left edge, which is the caption's margin at its sides and its foot, and the
			// button's width beside the text, for the window as it is now: this sets the width that the button has.
			var margin = kicker.Bounds.X;
			var width = caption.Bounds.Width - 2 * margin;
			var buttonWidth = WidgetRelayout.Evaluate(action, WindowLayout.Current,
				new Size(caption.Bounds.Width, caption.Bounds.Height)).Width;
			var showsExtras = entries[chosen].Id == ExtrasEntry;
			var beside = !showsExtras && PreviewMenuLayout.ButtonBesideText(width, buttonWidth, gap, minTextWidth);
			var textWidth = beside ? width - buttonWidth - gap : width;

			shownKicker = Fit(kicker, kickerText, textWidth);
			shownHeadline = Fit(headline, headlineText, textWidth);
			shownDetail = Fit(detail, detailText, textWidth);

			// A button taller than the text stands from the caption's top, and the text level with its foot.
			var textHeight = kicker.Bounds.Height + headline.Bounds.Height + detail.Bounds.Height;
			var top = beside ? Math.Max(0, action.Bounds.Height - textHeight) : 0;
			kicker.Bounds.Y = top;
			headline.Bounds.Y = kicker.Bounds.Bottom;
			detail.Bounds.Y = headline.Bounds.Bottom;
			var bottom = detail.Bounds.Bottom;

			if (showsExtras)
				bottom = PlaceExtras(margin, bottom + gap, width);
			else if (beside)
			{
				action.Bounds.Width = buttonWidth;
				action.Bounds.X = margin + width - buttonWidth;
				action.Bounds.Y = bottom - action.Bounds.Height;
			}
			else
			{
				action.Bounds.Width = width;
				action.Bounds.X = margin;
				action.Bounds.Y = bottom + gap;
				bottom = action.Bounds.Bottom;
			}

			caption.Bounds.Height = bottom + margin;
			caption.Bounds.Y = preview.Bounds.Height - caption.Bounds.Height;
		}

		// Sets the extras' buttons in rows from (left, top), half the caption's gap apart, and returns the rows' foot.
		int PlaceExtras(int left, int top, int width)
		{
			var height = extrasButtons.Length > 0 ? extrasButtons[0].Bounds.Height : 0;
			var corners = PreviewMenuLayout.Flow(extrasButtons.Select(b => b.Bounds.Width).ToArray(), width, height, gap / 2);
			var bottom = 0;
			for (var i = 0; i < extrasButtons.Length; i++)
			{
				extrasButtons[i].Bounds.X = corners[i].X;
				extrasButtons[i].Bounds.Y = corners[i].Y;
				bottom = Math.Max(bottom, corners[i].Y + height);
			}

			extras.Bounds = new WidgetBounds(left, top, width, bottom);
			return extras.Bounds.Bottom;
		}

		static string Fit(LabelWidget label, string text, int width)
		{
			label.Bounds.Width = width;
			return WidgetUtils.TruncateText(text, width, Game.Renderer.Fonts[label.Font]);
		}
	}
}
