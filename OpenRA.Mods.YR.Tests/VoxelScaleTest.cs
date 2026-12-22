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
using OpenRA.Mods.Cnc.FileFormats;

namespace OpenRA.Mods.YR.Tests
{
	[TestFixture]
	public class VoxelScaleTest
	{
		const float Close = 0.0001f;

		[Test]
		public void EverySectionGetsTheUsualScale()
		{
			var sections = new[] { 1f / 12, 1f / 24, 0.5f }.Select(scale => new VxlLimb { Scale = scale }).ToArray();

			var factors = VoxelScale.MakeUsual(sections);

			Assert.That(sections.Select(s => s.Scale), Is.All.EqualTo(1f / 12).Within(Close));
			Assert.That(factors, Is.EqualTo(new[] { 1f, 0.5f, 6f }).Within(Close));
		}

		[Test]
		public void OnlyShiftsAreMultipliedAndEachByItsSectionsFactor()
		{
			var animation = VoxelFiles.Animation(frames: 2, sections: 2);

			VoxelScale.MultiplyShifts(animation, new[] { 1f, 0.5f });

			for (var frame = 0; frame < 2; frame++)
			{
				Assert.That(VoxelFiles.Matrix(animation, frame, 0),
					Is.EqualTo(new[] { 2f, 0, 0, 0, 0, 2, 0, 0, 0, 0, 2, 0, 10, 20, 30, 1 }));
				Assert.That(VoxelFiles.Matrix(animation, frame, 1),
					Is.EqualTo(new[] { 2f, 0, 0, 0, 0, 2, 0, 0, 0, 0, 2, 0, 5, 10, 15, 1 }));
			}
		}
	}
}
