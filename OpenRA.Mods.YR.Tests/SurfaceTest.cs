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

namespace OpenRA.Mods.YR.Tests
{
	// What a height belongs to where a high bridge's deck lies over the ground, which the maps virus-cloud and berserk-gas
	// play out.
	[TestFixture]
	public class SurfaceTest
	{
		const int Ground = 0;
		const int Deck = 2896;

		[TestCase(2896)]
		[TestCase(3400)]
		[TestCase(1449)]
		public void AHeightCloserToTheDeckIsNearerToIt(int height)
		{
			Assert.That(Surface.IsNearer(height, Deck, Ground), Is.True);
			Assert.That(Surface.IsNearer(height, Ground, Deck), Is.False);
		}

		[TestCase(0)]
		[TestCase(-100)]
		[TestCase(1447)]
		public void AHeightCloserToTheGroundIsNearerToIt(int height)
		{
			Assert.That(Surface.IsNearer(height, Ground, Deck), Is.True);
			Assert.That(Surface.IsNearer(height, Deck, Ground), Is.False);
		}

		[Test]
		public void AHeightHalfwayIsNearerToNeither()
		{
			Assert.That(Surface.IsNearer(1448, Deck, Ground), Is.False);
			Assert.That(Surface.IsNearer(1448, Ground, Deck), Is.False);
		}

		[Test]
		public void WhereTheDeckMeetsTheGroundAHeightIsNearerToNeither()
		{
			Assert.That(Surface.IsNearer(50, Ground, Ground), Is.False);
		}
	}
}
