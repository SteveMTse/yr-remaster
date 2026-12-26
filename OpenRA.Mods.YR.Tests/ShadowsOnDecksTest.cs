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
using OpenRA.Mods.YR.Traits;

namespace OpenRA.Mods.YR.Tests
{
	// Where a shadow falls near a high bridge (D-422): on a deck below the thing that stands, else on the ground.
	// Heights are of the test's own: the deck 2896 above ground at 0.
	[TestFixture]
	public class ShadowsOnDecksTest
	{
		const int Deck = 2896;

		[Test]
		public void AThingOnTheDeckCastsItsShadowOnTheDeck()
		{
			Assert.That(ShadowsOnDecks.ShadowDepth(Deck, Deck, Deck, false), Is.EqualTo(0));
		}

		[Test]
		public void AThingOverTheDeckCastsItsShadowOnTheDeck()
		{
			Assert.That(ShadowsOnDecks.ShadowDepth(Deck + 1000, Deck + 1000, Deck, false), Is.EqualTo(1000));
		}

		[Test]
		public void AThingBeneathTheDeckCastsItsShadowOnTheGroundEvenNearTheDeck()
		{
			Assert.That(ShadowsOnDecks.ShadowDepth(Deck - 100, Deck - 100, Deck, false), Is.EqualTo(Deck - 100));
			Assert.That(ShadowsOnDecks.ShadowDepth(0, 0, Deck, false), Is.EqualTo(0));
		}

		[Test]
		public void AThingOverADestroyedPartCastsItsShadowOnTheGround()
		{
			Assert.That(ShadowsOnDecks.ShadowDepth(Deck + 1000, Deck + 1000, Deck, true), Is.EqualTo(Deck + 1000));
		}

		[Test]
		public void WithoutADeckTheShadowFallsOnTheGround()
		{
			Assert.That(ShadowsOnDecks.ShadowDepth(500, 500, null, false), Is.EqualTo(500));
		}

		[Test]
		public void ADeckBelowTheGroundOfAHillTakesNoShadow()
		{
			Assert.That(ShadowsOnDecks.ShadowDepth(Deck + 100, 50, Deck, false), Is.EqualTo(50));
		}
	}
}
