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
using OpenRA.Mods.Common.Widgets;
using OpenRA.Primitives;
using OpenRA.Widgets;

namespace OpenRA.Mods.YR.Widgets
{
	public enum IconInk { Light, Dark, Grey, Amber }

	/// <summary>
	/// An icon of the touch HUD, drawn with lines in the panels' colours where an image would show faction art
	/// (docs/design/ios-layouts.md, "The touch HUD's flat buttons", D-301). The engine's logic names it as it names one
	/// of ra2's images, the icon then a state, and the button that holds it says whether it is chosen or greyed out:
	/// the icon is dark on a chosen button's amber, grey where it can't be used, amber where it calls for attention and
	/// light elsewhere.
	/// </summary>
	public class LineIconWidget : ImageWidget
	{
		// The states that the engine's logic puts at the end of an image's name.
		const string Disabled = "-disabled";
		const string Active = "-active";
		const string Alert = "-alert";
		const string Critical = "-critical";
		static readonly string[] States = { Disabled, Active, Alert, Critical, "-normal" };

		// The icon that each name stands for: the production tabs' groups, the orders' and the commands' names, the stances'
		// and the counters', as the engine's logic and the chrome give them.
		static readonly Dictionary<string, MenuIcon> Icons = new()
		{
			{ "building", MenuIcon.Building },
			{ "support", MenuIcon.Defence },
			{ "infantry", MenuIcon.Infantry },
			{ "vehicle", MenuIcon.Vehicle },
			{ "aircraft", MenuIcon.Aircraft },
			{ "ship", MenuIcon.Ship },
			{ "sell", MenuIcon.Sell },
			{ "repair", MenuIcon.Repair },
			{ "deploy", MenuIcon.Deploy },
			{ "stop", MenuIcon.Stop },
			{ "guard", MenuIcon.Guard },
			{ "attack-move", MenuIcon.AttackMove },
			{ "force-move", MenuIcon.ForceMove },
			{ "force-attack", MenuIcon.ForceAttack },
			{ "scatter", MenuIcon.Scatter },
			{ "queue-orders", MenuIcon.QueueOrders },
			{ "attack-anything", MenuIcon.AttackAnything },
			{ "defend", MenuIcon.Defend },
			{ "return-fire", MenuIcon.ReturnFire },
			{ "hold-fire", MenuIcon.HoldFire },
			{ "cash", MenuIcon.Cash },
			{ "power", MenuIcon.Bolt },
			{ "groups", MenuIcon.Grid },
			{ "chevron-down", MenuIcon.ChevronDown },
			{ "chevron-up", MenuIcon.ChevronUp },
		};

		[Desc("The ink of an icon on a button that is neither chosen nor greyed out.")]
		public readonly Color LightColor = Color.FromArgb(0xCB, 0xD5, 0xE1);

		[Desc("The ink of an icon on a chosen button's amber.")]
		public readonly Color DarkColor = Color.FromArgb(0x11, 0x18, 0x27);

		[Desc("The ink of an icon that can't be used.")]
		public readonly Color GreyColor = Color.FromArgb(0x64, 0x74, 0x8B);

		[Desc("The ink of an icon that calls for attention: a tab with something ready, or power that runs short.")]
		public readonly Color AmberColor = Color.FromArgb(0xFB, 0xBF, 0x24);

		[Desc("The icon's side, in points, in the middle of the widget, or the widget's shorter side where that is less.")]
		public readonly int IconSize = 24;

		[Desc("The width of the icon's lines, in points.")]
		public readonly float LineWidth = 2;

		// The logic names the image afresh at each frame.
		readonly CachedTransform<string, MenuIcon> icon = new(IconOf);

		public LineIconWidget() { }

		protected LineIconWidget(LineIconWidget other)
			: base(other)
		{
			LightColor = other.LightColor;
			DarkColor = other.DarkColor;
			GreyColor = other.GreyColor;
			AmberColor = other.AmberColor;
			IconSize = other.IconSize;
			LineWidth = other.LineWidth;
		}

		public override Widget Clone() { return new LineIconWidget(this); }

		/// <summary>The icon that an image of <paramref name="imageName"/> shows, whatever its state.</summary>
		public static MenuIcon IconOf(string imageName)
		{
			foreach (var state in States)
			{
				if (imageName.EndsWith(state, StringComparison.Ordinal))
				{
					imageName = imageName[..^state.Length];
					break;
				}
			}

			return Icons.TryGetValue(imageName, out var icon) ? icon : MenuIcon.None;
		}

		/// <summary>
		/// The ink of an icon named <paramref name="imageName"/> on a button that is <paramref name="highlighted"/>, that is
		/// chosen, and <paramref name="disabled"/>, whose frame is then amber or greyed out.
		/// </summary>
		public static IconInk InkOf(string imageName, bool highlighted, bool disabled)
		{
			// An order's active state is the button's chosen one.
			if (!disabled && (highlighted || imageName.EndsWith(Active, StringComparison.Ordinal)))
				return IconInk.Dark;

			if (disabled || imageName.EndsWith(Disabled, StringComparison.Ordinal))
				return IconInk.Grey;

			if (imageName.EndsWith(Alert, StringComparison.Ordinal) || imageName.EndsWith(Critical, StringComparison.Ordinal))
				return IconInk.Amber;

			return IconInk.Light;
		}

		public override void Draw()
		{
			var name = GetImageName();
			var button = Parent as ButtonWidget;
			var ink = InkOf(name, button?.IsHighlighted() ?? false, button?.IsDisabled() ?? false);
			var color = ink switch
			{
				IconInk.Dark => DarkColor,
				IconInk.Grey => GreyColor,
				IconInk.Amber => AmberColor,
				_ => LightColor,
			};

			var bounds = RenderBounds;
			var size = Math.Min(IconSize, Math.Min(bounds.Width, bounds.Height));
			var topLeft = new int2(bounds.X + (bounds.Width - size) / 2, bounds.Y + (bounds.Height - size) / 2);
			MenuIcons.Draw(icon.Update(name), topLeft, size, color, LineWidth);
		}
	}
}
