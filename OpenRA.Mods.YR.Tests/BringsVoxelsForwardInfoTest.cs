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
using OpenRA.Graphics;
using OpenRA.Mods.YR.Traits.Render;

namespace OpenRA.Mods.YR.Tests
{
	// That the voxels really come forward, and by enough, only a look at the game can tell.
	[TestFixture]
	public class BringsVoxelsForwardInfoTest
	{
		static ModelAnimation PointBehind(string distance)
		{
			return TraitYaml.Load<BringsVoxelsForwardInfo>(("Distance", distance)).PointBehind();
		}

		[TestCase("0c768", 768)]
		[TestCase("1c512", 1536)]
		public void ThePointLiesAsFarBelowTheActorAsBehindItSoThatItsPlaceOnTheScreenStays(string distance, int length)
		{
			Assert.That(PointBehind(distance).OffsetFunc(), Is.EqualTo(new WVec(0, -length, -length)));
		}

		[Test]
		public void ThePointIsPartOfTheVoxelsThoughItDrawsNothing()
		{
			var point = PointBehind("1c0");
			Assert.That(point.IsVisible, Is.True);
			Assert.That(point.ShowShadow, Is.False);
			Assert.That(point.Model.Sections, Is.Zero);
			Assert.That(point.Model.Bounds(0), Is.EqualTo(new float[6]));
		}

		[Test]
		public void TheDistanceIsNeeded()
		{
			Assert.Throws<FieldLoader.MissingFieldsException>(() => TraitYaml.Load<BringsVoxelsForwardInfo>());
		}
	}
}
