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
using OpenRA.Mods.Common.Widgets;
using OpenRA.Primitives;
using OpenRA.Widgets;

namespace OpenRA.Mods.YR.Widgets
{
	/// <summary>The layouts that show a main menu's entry or button: the classic one of the Mac, the touch one of iOS.</summary>
	[Flags]
	public enum MenuLayouts { Classic = 1, Touch = 2 }

	/// <summary>
	/// An entry of the main menu's list (docs/design/ios-layouts.md, "Main menu 2"): a flat row with an icon and a
	/// name, shown chosen in its highlighted state, with a bar at its left, and where it shows its key, the key at its
	/// right. It carries what the menu's preview shows of it, and the classic menu's button whose click it stands for
	/// (D-295).
	/// </summary>
	public class MenuEntryWidget : ButtonWidget
	{
		public MenuIcon Icon = MenuIcon.None;
		public int IconSize = 22;
		public int IconLeft = 18;
		public float IconLineWidth = 1.8f;
		public int BarWidth = 4;
		public int BarInset = 12;
		public Color ChosenColor = Color.FromArgb(0x1F, 0x29, 0x37);
		public Color HoverColor = Color.FromArgb(0x16, 0x1F, 0x2E);
		public Color BarColor = Color.FromArgb(0xF5, 0x9E, 0x0B);
		public Color InkColor = Color.FromArgb(0x94, 0xA3, 0xB8);
		public Color ChosenInkColor = Color.FromArgb(0xF8, 0xFA, 0xFC);

		/// <summary>Whether the entry shows its <see cref="ButtonWidget.Key"/> at its right, as the Mac's list does.</summary>
		public bool ShowsKey = false;
		public string KeyFont = "Small";
		public int KeyRight = 18;
		public int KeySignGap = 2;
		public float KeySignLineWidth = 1.2f;

		[FluentReference]
		public string Kicker = null;

		[FluentReference]
		public string Headline = null;

		[FluentReference]
		public string Detail = null;

		[FluentReference]
		public string Action = null;

		/// <summary>The id of the classic menu's button that does what the preview's button does for this entry.</summary>
		public string Clicks = null;

		public MenuLayouts Layouts = MenuLayouts.Classic | MenuLayouts.Touch;

		// The key's name as last drawn, kept with the key that it names, so that drawing it makes nothing new.
		Hotkey namedKey = Hotkey.Invalid;
		string keyName;

		[ObjectCreator.UseCtor]
		public MenuEntryWidget(ModData modData)
			: base(modData)
		{
			Align = TextAlign.Left;
			VisualHeight = 0;
			GetColor = () => IsHighlighted() ? ChosenInkColor : InkColor;
		}

		protected MenuEntryWidget(MenuEntryWidget other)
			: base(other)
		{
			Icon = other.Icon;
			IconSize = other.IconSize;
			IconLeft = other.IconLeft;
			IconLineWidth = other.IconLineWidth;
			BarWidth = other.BarWidth;
			BarInset = other.BarInset;
			ChosenColor = other.ChosenColor;
			HoverColor = other.HoverColor;
			BarColor = other.BarColor;
			InkColor = other.InkColor;
			ChosenInkColor = other.ChosenInkColor;
			ShowsKey = other.ShowsKey;
			KeyFont = other.KeyFont;
			KeyRight = other.KeyRight;
			KeySignGap = other.KeySignGap;
			KeySignLineWidth = other.KeySignLineWidth;
			Kicker = other.Kicker;
			Headline = other.Headline;
			Detail = other.Detail;
			Action = other.Action;
			Clicks = other.Clicks;
			Layouts = other.Layouts;
			GetColor = () => IsHighlighted() ? ChosenInkColor : InkColor;
		}

		public override void DrawBackground(Rectangle rect, bool disabled, bool pressed, bool hover, bool highlighted)
		{
			var renderer = Game.Renderer.RgbaColorRenderer;
			if (highlighted || hover)
				renderer.FillRect(new float3(rect.Left, rect.Top, 0), new float3(rect.Right, rect.Bottom, 0),
					highlighted ? ChosenColor : HoverColor);

			if (highlighted)
				renderer.FillRect(new float3(rect.Left, rect.Top + BarInset, 0),
					new float3(rect.Left + BarWidth, rect.Bottom - BarInset, 0), BarColor);

			var iconTop = rect.Top + (rect.Height - IconSize) / 2;
			MenuIcons.Draw(Icon, new int2(rect.Left + IconLeft, iconTop), IconSize,
				highlighted ? ChosenInkColor : InkColor, IconLineWidth);

			if (ShowsKey)
				DrawKey(rect);
		}

		// The key at the entry's right, in the dim ink on either ground. The command key is drawn as its sign, which the
		// game's fonts lack, and any other modifier by its name.
		void DrawKey(Rectangle rect)
		{
			var key = Key.GetValue();
			if (!key.IsValid())
				return;

			var commandKey = key.Modifiers == Modifiers.Meta;
			if (key != namedKey)
			{
				namedKey = key;
				keyName = commandKey ? KeycodeExts.DisplayString(key.Key) : key.DisplayString();
			}

			var font = Game.Renderer.Fonts[KeyFont];
			var size = font.Measure(keyName);
			var left = rect.Right - KeyRight - size.X;
			var top = rect.Top + (rect.Height - size.Y) / 2;
			font.DrawText(keyName, new float2(left, top), InkColor);
			if (commandKey)
				MenuIcons.Draw(MenuIcon.Command, new int2(left - KeySignGap - size.Y, top), size.Y, InkColor, KeySignLineWidth);
		}

		public override Widget Clone() { return new MenuEntryWidget(this); }
	}
}
