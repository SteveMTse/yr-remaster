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

using System.Linq;
using NUnit.Framework;
using OpenRA.Graphics;
using OpenRA.Mods.YR.Traits;

namespace OpenRA.Mods.YR.Tests
{
	[TestFixture]
	public class CompletesNormalsPaletteTest
	{
		// What a palette holds once it is completed, whose first entries are these normals and whose others are 0, as
		// VoxelNormalsPalette leaves them.
		static uint[] Completed(params uint[] normals)
		{
			var palette = CompletesNormalsPalette.Complete(new ImmutablePalette(normals));
			return Enumerable.Range(0, Palette.Size).Select(i => palette[i]).ToArray();
		}

		[Test]
		public void EveryEntryPastTheTableHoldsItsLastNormal()
		{
			var entries = Completed(0xFF102030, 0xFF405060, 0xFF708090);
			Assert.That(entries.Take(3), Is.EqualTo(new[] { 0xFF102030, 0xFF405060, 0xFF708090 }));
			Assert.That(entries.Skip(3), Is.All.EqualTo(0xFF708090));
		}

		[Test]
		public void AFullTableKeepsEveryNormal()
		{
			var normals = Enumerable.Range(0, Palette.Size).Select(i => 0xFF000000 | (uint)i).ToArray();
			Assert.That(Completed(normals), Is.EqualTo(normals));
		}

		[Test]
		public void APaletteWithoutNormalsStaysEmpty()
		{
			Assert.That(Completed(), Is.All.Zero);
		}
	}
}
