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
using OpenRA.Primitives;

namespace OpenRA.Mods.YR.Tests
{
	[TestFixture]
	public class MissionViewTest
	{
		// From column 10 to 29 and row 40 to 69 of an isometric map.
		static readonly Rectangle Bounds = new(10, 40, 20, 30);

		[TestCase(20000, 40000, 20000, 40000)]
		[TestCase(14479, 40000, 14480, 40000)]
		[TestCase(41991, 40000, 41991, 40000)]
		[TestCase(41992, 40000, 41991, 40000)]
		[TestCase(20000, 28959, 20000, 28960)]
		[TestCase(20000, 50680, 20000, 50679)]
		[TestCase(-1, 99999, 14480, 50679)]
		public void TheViewStaysInItsPartOfTheMap(int x, int y, int keptX, int keptY)
		{
			Assert.That(MissionView.Within(Bounds, new WPos(x, y, 5)), Is.EqualTo(new WPos(keptX, keptY, 5)));
		}

		[Test]
		public void WithoutAPartItGoesAnywhere()
		{
			Assert.That(MissionView.Within(Rectangle.Empty, new WPos(-1, 99999, 0)), Is.EqualTo(new WPos(-1, 99999, 0)));
		}
	}
}
