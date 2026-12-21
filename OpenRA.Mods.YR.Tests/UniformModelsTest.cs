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
using System.Linq;
using NUnit.Framework;
using OpenRA.Graphics;
using OpenRA.Mods.Cnc.FileFormats;
using OpenRA.Primitives;

namespace OpenRA.Mods.YR.Tests
{
	[TestFixture]
	public class UniformModelsTest
	{
		const NormalType RA2 = NormalType.RedAlert2;
		const NormalType TS = NormalType.TiberianSun;
		const float Usual = 1f / 12;
		const float Close = 0.0001f;

		// What a model was made of. Nothing here asks it for more.
		sealed class MadeModel : IModel
		{
			public VxlReader Voxel;
			public HvaReader Animation;
			public (string Vxl, string Hva) Files;

			public uint Frames => Animation.FrameCount;
			public uint Sections => (uint)Voxel.Limbs.Length;
			public float[] Size => null;
			public Rectangle AggregateBounds => Rectangle.Empty;
			public float[] TransformationMatrix(uint section, uint frame) { return null; }
			public float[] Bounds(uint frame) { return null; }
			public ModelRenderData RenderData(uint section) { return default; }

			public NormalType[] Kinds => Voxel.Limbs.Select(s => s.Type).ToArray();
			public int[] Normals => Voxel.Limbs.Select(s => (int)s.VoxelMap[0, 0][0].Normal).ToArray();
			public float[] Shift(int section) { return VoxelFiles.Matrix(Animation, 0, section)[12..15]; }
		}

		// Reads the voxels named here, each time anew as files are, and animations of as many sections as they have.
		static UniformModels Models(params (string Name, VxlLimb[] Sections)[] voxels)
		{
			var sections = voxels.ToDictionary(v => v.Name, v => v.Sections);
			return new UniformModels(
				name => VoxelFiles.Voxel(sections[name].Select(Copy).ToArray()),
				name => VoxelFiles.Animation(1, sections[name].Length),
				(voxel, animation, files) => new MadeModel { Voxel = voxel, Animation = animation, Files = files });
		}

		static VxlLimb Copy(VxlLimb section)
		{
			return VoxelFiles.Section(section.Type, section.Scale, section.VoxelMap[0, 0][0].Normal);
		}

		static VxlLimb[] Sections(params VxlLimb[] sections)
		{
			return sections;
		}

		// The models of an image whose every sequence has the name of its voxel, which has an animation of its own.
		static Dictionary<string, MadeModel> Image(UniformModels models, params string[] voxels)
		{
			return models.OfImage(voxels.ToDictionary(v => v, v => (v, v))).ToDictionary(m => m.Key, m => (MadeModel)m.Value);
		}

		[Test]
		public void EachSequenceGetsTheVoxelAndTheAnimationThatItNames()
		{
			var models = Models(
				("body", Sections(VoxelFiles.Section(RA2, Usual, 1))),
				("barrel", Sections(VoxelFiles.Section(RA2, Usual, 2), VoxelFiles.Section(RA2, Usual, 3))));

			var image = models.OfImage(new() { ["idle"] = ("body", "body"), ["gun"] = ("body", "barrel") });

			var gun = (MadeModel)image["gun"];
			Assert.That(image.Keys, Is.EquivalentTo(new[] { "idle", "gun" }));
			Assert.That(gun.Files, Is.EqualTo(("body", "barrel")));
			Assert.That(gun.Normals, Is.EqualTo(new[] { 1 }));
			Assert.That(gun.Animation.LimbCount, Is.EqualTo(2));
		}

		[Test]
		public void EverySectionGetsTheUsualScaleAndKeepsItsShift()
		{
			var models = Models(("body", Sections(VoxelFiles.Section(RA2, Usual, 1), VoxelFiles.Section(RA2, 2 * Usual, 1))));

			var body = Image(models, "body")["body"];

			Assert.That(body.Voxel.Limbs.Select(s => s.Scale), Is.All.EqualTo(Usual).Within(Close));
			Assert.That(body.Shift(0), Is.EqualTo(new[] { 10f, 20, 30 }).Within(Close));
			Assert.That(body.Shift(1), Is.EqualTo(new[] { 20f, 40, 60 }).Within(Close));
		}

		[Test]
		public void AllTheVoxelsOfAnImageGetRedAlert2sNormalsIfOneHasThem()
		{
			var models = Models(
				("body", Sections(VoxelFiles.Section(TS, Usual, 0))),
				("barrel", Sections(VoxelFiles.Section(RA2, Usual, 5))));

			var image = Image(models, "body", "barrel");

			Assert.That(image["body"].Kinds, Is.EqualTo(new[] { RA2 }));
			Assert.That(image["body"].Normals, Is.EqualTo(new[] { 62 }));
			Assert.That(image["barrel"].Kinds, Is.EqualTo(new[] { RA2 }));
			Assert.That(image["barrel"].Normals, Is.EqualTo(new[] { 5 }));
		}

		[Test]
		public void AVoxelWithBothKindsOfNormalsGetsRedAlert2s()
		{
			var models = Models(("body", Sections(VoxelFiles.Section(TS, Usual, 0), VoxelFiles.Section(RA2, Usual, 5))));

			var body = Image(models, "body")["body"];

			Assert.That(body.Kinds, Is.EqualTo(new[] { RA2, RA2 }));
			Assert.That(body.Normals, Is.EqualTo(new[] { 62, 5 }));
		}

		[Test]
		public void AnImageOfTiberianSunsNormalsKeepsThem()
		{
			var models = Models(
				("body", Sections(VoxelFiles.Section(TS, Usual, 0))),
				("barrel", Sections(VoxelFiles.Section(TS, Usual, 5))));

			var image = Image(models, "body", "barrel");

			Assert.That(image["body"].Kinds.Concat(image["barrel"].Kinds), Is.All.EqualTo(TS));
			Assert.That(image["barrel"].Normals, Is.EqualTo(new[] { 5 }));
		}

		[Test]
		public void ImagesThatDrawAVoxelTheSameWayShareItsModel()
		{
			var models = Models(("body", Sections(VoxelFiles.Section(TS, 2 * Usual, 0))));

			var first = Image(models, "body")["body"];
			var second = Image(models, "body")["body"];

			Assert.That(second, Is.SameAs(first));
			Assert.That(first.Shift(0), Is.EqualTo(new[] { 20f, 40, 60 }).Within(Close));
		}

		[TestCase(true)]
		[TestCase(false)]
		public void AnImageWhoseNormalsWereChangedSharesNoModelWithOneThatKeepsThem(bool changedFirst)
		{
			var models = Models(
				("body", Sections(VoxelFiles.Section(TS, Usual, 0))),
				("barrel", Sections(VoxelFiles.Section(RA2, Usual, 5))));

			var first = changedFirst ? Image(models, "body", "barrel") : Image(models, "body");
			var second = changedFirst ? Image(models, "body") : Image(models, "body", "barrel");

			var (changed, kept) = changedFirst ? (first, second) : (second, first);
			Assert.That(changed["body"].Kinds, Is.EqualTo(new[] { RA2 }));
			Assert.That(kept["body"].Kinds, Is.EqualTo(new[] { TS }));
			Assert.That(kept["body"].Normals, Is.EqualTo(new[] { 0 }));
		}
	}
}
