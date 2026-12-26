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
using KeyLayout = OpenRA.Mods.YR.Widgets.Logic.HotkeyLayoutLogic.KeyLayout;

namespace OpenRA.Mods.YR.Tests
{
	[TestFixture]
	public class HotkeyLayoutLogicTest
	{
		static readonly Hotkey D = new(Keycode.D, Modifiers.None);
		static readonly Hotkey F = new(Keycode.F, Modifiers.None);
		static readonly Hotkey N = new(Keycode.N, Modifiers.None);

		// The original's layout gives deploy D and follow F, the engine's the other way round, and next unit only in the original's.
		static readonly Dictionary<string, Hotkey> Defaults = new() { ["Deploy"] = D, ["Guard"] = F, ["NextUnit"] = N };
		static readonly Dictionary<string, Hotkey> OpenRA = new() { ["Deploy"] = F, ["Guard"] = D, ["NextUnit"] = Hotkey.Invalid };

		static KeyLayout LayoutOf(Hotkey deploy, Hotkey guard, Hotkey nextUnit)
		{
			var keys = new Dictionary<string, Hotkey> { ["Deploy"] = deploy, ["Guard"] = guard, ["NextUnit"] = nextUnit };
			return HotkeyLayoutLogic.LayoutOf(keys, Defaults, OpenRA);
		}

		[Test]
		public void TheDefaultsAreTheOriginalLayout()
		{
			Assert.That(LayoutOf(D, F, N), Is.EqualTo(KeyLayout.Original));
		}

		[Test]
		public void TheEnginesKeysAreTheOpenRALayout()
		{
			Assert.That(LayoutOf(F, D, Hotkey.Invalid), Is.EqualTo(KeyLayout.OpenRA));
		}

		[Test]
		public void AKeyOfNeitherMakesItCustom()
		{
			Assert.That(LayoutOf(D, F, Hotkey.Invalid), Is.EqualTo(KeyLayout.Custom));
			Assert.That(LayoutOf(new Hotkey(Keycode.X, Modifiers.None), D, Hotkey.Invalid), Is.EqualTo(KeyLayout.Custom));
		}
	}
}
