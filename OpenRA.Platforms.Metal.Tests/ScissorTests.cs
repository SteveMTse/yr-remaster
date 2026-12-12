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
using OpenRA.Primitives;

namespace OpenRA.Platforms.Metal.Tests
{
	// Guards how a scissor in the engine's effective pixels becomes one in the drawable's native pixels: scaled only
	// when the two sizes differ, rounded as Math.Round does, and never of negative size.
	[TestFixture]
	public class ScissorTests
	{
		static readonly Size Window = new(100, 50);
		static readonly Size Retina = new(200, 100);

		[Test]
		public void EqualWindowAndSurfaceSizesLeaveTheRectangleAlone() =>
			Assert.That(MetalGraphicsContext.SurfaceScissor(new Rectangle(3, 4, 5, 6), Window, Window, 2f),
				Is.EqualTo(new Rectangle(3, 4, 5, 6)));

		[Test]
		public void AScaleOfTwoDoublesEveryValue() =>
			Assert.That(MetalGraphicsContext.SurfaceScissor(new Rectangle(10, 20, 30, 40), Window, Retina, 2f),
				Is.EqualTo(new Rectangle(20, 40, 60, 80)));

		[Test]
		public void HalvesRoundToEvenAsMathRoundDoes() =>
			Assert.That(MetalGraphicsContext.SurfaceScissor(new Rectangle(3, 5, 1, 7), Window, Retina, 1.5f),
				Is.EqualTo(new Rectangle(4, 8, 2, 10)));

		[Test]
		public void ANegativeSizeBecomesZeroBeforeScaling() =>
			Assert.That(MetalGraphicsContext.SurfaceScissor(new Rectangle(10, 10, -4, -1), Window, Retina, 2f),
				Is.EqualTo(new Rectangle(20, 20, 0, 0)));
	}
}
