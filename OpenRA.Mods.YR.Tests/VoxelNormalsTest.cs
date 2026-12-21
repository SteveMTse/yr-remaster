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
using System.Linq;
using System.Reflection;
using NUnit.Framework;
using OpenRA.Mods.Cnc.FileFormats;
using OpenRA.Mods.Cnc.Traits;
using OpenRA.Mods.YR.Traits;

namespace OpenRA.Mods.YR.Tests
{
	[TestFixture]
	public class VoxelNormalsTest
	{
		const NormalType RA2 = NormalType.RedAlert2;
		const NormalType TS = NormalType.TiberianSun;

		[TestCase(TS, new[] { TS })]
		[TestCase(RA2, new[] { RA2 })]
		[TestCase(RA2, new[] { TS, RA2 })]
		[TestCase(RA2, new[] { RA2, TS })]
		public void AnImageOfBothKindsIsLitByRedAlert2s(NormalType expected, NormalType[] kinds)
		{
			Assert.That(VoxelNormals.SharedKind(kinds.ToHashSet()), Is.EqualTo(expected));
		}

		// By the engine's own tables, which no other code can see.
		[Test]
		public void EachNormalBecomesTheOneThatPointsMostNearlyTheSameWay()
		{
			var normals = Table("TSNormals");
			var others = Table("RA2Normals");
			for (var i = 0; i < normals.Length; i++)
			{
				var section = Section(TS, Column((0, 7, (byte)i)));
				VoxelNormals.TurnIntoRedAlert2s(section);

				var angles = others.Select(o => Angle(normals[i], o)).ToArray();
				Assert.That(angles[section.VoxelMap[0, 0][0].Normal], Is.EqualTo(angles.Min()), $"normal {i}");
				Assert.That(angles.Min(), Is.LessThan(8), $"normal {i}");
			}
		}

		[Test]
		public void ASectionKeepsItsShapeAndItsColours()
		{
			var section = Section(TS, Column((2, 16, 0), (5, 33, 7)), null, Column((0, 255, 15)));

			VoxelNormals.TurnIntoRedAlert2s(section);

			Assert.That(section.Type, Is.EqualTo(RA2));
			Assert.That(Voxels(section, 0), Is.EqualTo(new[] { (2, 16, 62), (5, 33, 3) }));
			Assert.That(section.VoxelMap[1, 0], Is.Null);
			Assert.That(Voxels(section, 2), Is.EqualTo(new[] { (0, 255, 8) }));
		}

		[Test]
		public void AnIndexPastTheTableIsItsLastNormal()
		{
			var section = Section(TS, Column((0, 1, 35), (1, 1, 36), (2, 1, 255)));

			VoxelNormals.TurnIntoRedAlert2s(section);

			Assert.That(Voxels(section, 0), Is.EqualTo(new[] { (0, 1, 222), (1, 1, 222), (2, 1, 222) }));
		}

		[Test]
		public void RedAlert2sNormalsStayAsTheyAre()
		{
			var section = Section(RA2, Column((0, 1, 0), (1, 1, 243)));

			VoxelNormals.TurnIntoRedAlert2s(section);

			Assert.That(section.Type, Is.EqualTo(RA2));
			Assert.That(Voxels(section, 0), Is.EqualTo(new[] { (0, 1, 0), (1, 1, 243) }));
		}

		[TestCase(null, "tank", "tank")]
		[TestCase("tanktur", "tanktur", "tanktur")]
		[TestCase(" tanktur , tankanim ", "tanktur", "tankanim")]
		public void ASequenceNamesItsVoxelAndItsAnimation(string value, string vxl, string hva)
		{
			Assert.That(UniformVoxelCache.FilesOf("tank", new MiniYaml(value)), Is.EqualTo((vxl, hva)));
		}

		static float[][] Table(string name)
		{
			var field = typeof(VoxelNormalsPalette).GetField(name, BindingFlags.NonPublic | BindingFlags.Static);
			var numbers = (float[])field.GetValue(null);
			return Enumerable.Range(0, numbers.Length / 3).Select(i => numbers[(3 * i)..(3 * i + 3)]).ToArray();
		}

		static double Angle(float[] a, float[] b)
		{
			var cosine = Dot(a, b) / Math.Sqrt(Dot(a, a) * Dot(b, b));
			return Math.Acos(Math.Min(1, cosine)) * 180 / Math.PI;
		}

		static double Dot(float[] a, float[] b)
		{
			return a.Zip(b, (x, y) => (double)x * y).Sum();
		}

		static Dictionary<byte, VxlElement> Column(params (byte Height, byte Color, byte Normal)[] voxels)
		{
			return voxels.ToDictionary(v => v.Height, v => new VxlElement(v.Color, v.Normal));
		}

		static VxlLimb Section(NormalType kind, params Dictionary<byte, VxlElement>[] columns)
		{
			var map = new Dictionary<byte, VxlElement>[columns.Length, 1];
			for (var x = 0; x < columns.Length; x++)
				map[x, 0] = columns[x];

			return new VxlLimb { Type = kind, VoxelMap = map };
		}

		static IEnumerable<(int Height, int Color, int Normal)> Voxels(VxlLimb section, int x)
		{
			return section.VoxelMap[x, 0].OrderBy(v => v.Key).Select(v => ((int)v.Key, (int)v.Value.Color, (int)v.Value.Normal));
		}
	}
}
