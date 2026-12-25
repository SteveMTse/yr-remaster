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

using NUnit.Framework;
using OpenRA.Mods.YR.Widgets;
using OpenRA.Primitives;
using OpenRA.Widgets;

namespace OpenRA.Mods.YR.Tests
{
	[TestFixture]
	public class ColorBackgroundWidgetTest
	{
		static ColorBackgroundWidget Veil()
		{
			var veil = new ColorBackgroundWidget { Bounds = new WidgetBounds(0, 0, 200, 100) };
			FieldLoader.LoadField(veil, "Color", "0B122099");
			return veil;
		}

		static MouseInput Press(int x, int y)
		{
			return new MouseInput(MouseInputEvent.Down, MouseButton.Left, new int2(x, y), int2.Zero, Modifiers.None, 1);
		}

		// The game menu's veil stands over the world, which would take a press that the veil let through as an order.
		[Test]
		public void ItTakesThePressesInsideItAndNoneOutside()
		{
			var veil = Veil();

			Assert.That(veil.HandleMouseInput(Press(100, 50)), Is.True);
			Assert.That(veil.HandleMouseInput(Press(250, 50)), Is.False);
		}

		[Test]
		public void ItsColorKeepsItsAlpha()
		{
			Assert.That(Veil().Color, Is.EqualTo(Color.FromArgb(0x99, 0x0B, 0x12, 0x20)));
		}

		[Test]
		public void ACloneHasItsColor()
		{
			var veil = Veil();

			Assert.That(((ColorBackgroundWidget)veil.Clone()).Color, Is.EqualTo(veil.Color));
		}
	}
}
