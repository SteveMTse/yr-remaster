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
using NUnit.Framework;
using OpenRA.Mods.Cnc.FileFormats;
using OpenRA.Mods.Cnc.Traits.Render;
using OpenRA.Mods.YR.Lint;
using OpenRA.Traits;

namespace OpenRA.Mods.YR.Tests
{
	[TestFixture]
	public class CheckVoxelNormalsTest
	{
		const NormalType RA2 = NormalType.RedAlert2;
		const NormalType TS = NormalType.TiberianSun;

		static readonly Dictionary<string, NormalType> Palettes = new()
		{
			["normals"] = RA2,
			["ts-normals"] = TS,
		};

		[Test]
		public void AVoxelOfItsPalettesKindIsLeftAlone()
		{
			var files = new Dictionary<string, NormalType[]> { ["tank"] = new[] { RA2 } };

			Assert.That(Check("tank:\n\tidle:\n", files, Voxels("tank")), Is.Empty);
		}

		[Test]
		public void AVoxelOfTheOtherKindIsReported()
		{
			var files = new Dictionary<string, NormalType[]> { ["tank"] = new[] { RA2 } };

			var errors = Check("tank:\n\tidle:\n", files, Voxels("tank", palette: "ts-normals"));

			Assert.That(errors, Has.Count.EqualTo(1));
			Assert.That(errors[0], Does.Contain("tank").And.Contain("ts-normals").And.Contain(nameof(NormalType.TiberianSun))
				.And.Contain(nameof(NormalType.RedAlert2)));
		}

		[Test]
		public void AnActorDrawsTheImageItNames()
		{
			var files = new Dictionary<string, NormalType[]> { ["tank"] = new[] { TS } };

			var errors = Check("tank:\n\tidle:\n", files, Voxels("tank.test", image: "tank"));

			Assert.That(errors, Has.Count.EqualTo(1));
			Assert.That(errors[0], Does.StartWith("tank.test:"));
		}

		[Test]
		public void ASequenceWithoutAValueDrawsTheImagesOwnVoxel()
		{
			var files = new Dictionary<string, NormalType[]> { ["tank"] = new[] { TS } };

			var errors = Check("tank:\n\tidle:\n\tturret: tanktur\n", files, Voxels("tank"));

			Assert.That(errors, Has.Count.EqualTo(1));
			Assert.That(errors[0], Does.Contain("voxel tank,"));
		}

		[Test]
		public void ASequenceWithAnAnimationDrawsTheVoxelItNamesFirst()
		{
			var files = new Dictionary<string, NormalType[]> { ["tanktur"] = new[] { TS } };

			var errors = Check("tank:\n\tturret: tanktur, tankanim\n", files, Voxels("tank"));

			Assert.That(errors, Has.Count.EqualTo(1));
			Assert.That(errors[0], Does.Contain("voxel tanktur,"));
		}

		[Test]
		public void AnActorIsReportedOnceForAllItsVoxels()
		{
			var files = new Dictionary<string, NormalType[]> { ["tank"] = new[] { TS }, ["tanktur"] = new[] { TS, TS } };

			var errors = Check("tank:\n\tidle:\n\tdie: tank\n\tturret: tanktur\n", files, Voxels("tank"));

			Assert.That(errors, Has.Count.EqualTo(1));
			Assert.That(errors[0], Does.Contain("voxels tank, tanktur,"));
		}

		[Test]
		public void EachActorDrawingAVoxelIsReported()
		{
			var files = new Dictionary<string, NormalType[]> { ["tank"] = new[] { TS } };

			var errors = Check("tank:\n\tidle:\n", files, Voxels("tank"), Voxels("tank.test", image: "tank"));

			Assert.That(errors, Has.Count.EqualTo(2));
		}

		// All of it is loaded with Red Alert 2's normals.
		[Test]
		public void AnImageWhoseVoxelsAreOfBothKindsNeedsRedAlert2sPalette()
		{
			var files = new Dictionary<string, NormalType[]> { ["tank"] = new[] { TS }, ["tanktur"] = new[] { RA2 } };
			const string Sequences = "tank:\n\tidle:\n\tturret: tanktur\n";

			Assert.That(Check(Sequences, files, Voxels("tank", palette: "normals")), Is.Empty);
			var errors = Check(Sequences, files, Voxels("tank", palette: "ts-normals"));
			Assert.That(errors, Has.Count.EqualTo(1));
			Assert.That(errors[0], Does.Contain("voxels tank, tanktur,").And.Contain(nameof(NormalType.RedAlert2)));
		}

		[Test]
		public void AVoxelWhoseSectionsAreOfBothKindsNeedsItToo()
		{
			var files = new Dictionary<string, NormalType[]> { ["tank"] = new[] { TS, RA2 } };

			Assert.That(Check("tank:\n\tidle:\n", files, Voxels("tank", palette: "normals")), Is.Empty);
			Assert.That(Check("tank:\n\tidle:\n", files, Voxels("tank", palette: "ts-normals")), Has.Count.EqualTo(1));
		}

		[Test]
		public void EachVoxelIsReadOncePerActor()
		{
			var files = new Dictionary<string, NormalType[]> { ["tank"] = new[] { TS } };
			var reads = new List<string>();
			var sequences = MiniYaml.FromString("tank:\n\tidle:\n\tdie: tank\n\tmuzzle: tank, tankanim\n", "voxels.yaml")
				.ToDictionary(n => n.Key);

			CheckVoxelNormals.Check(_ => { }, new[] { Voxels("tank") }, sequences, Palettes, file =>
			{
				reads.Add(file);
				return files[file];
			});

			Assert.That(reads, Is.EqualTo(new[] { "tank" }));
		}

		[Test]
		public void AVoxelTheModLacksIsPassedOver()
		{
			var files = new Dictionary<string, NormalType[]> { ["tanktur"] = new[] { RA2 } };

			var errors = Check("tank:\n\tidle:\n\tturret: tanktur\n", files, Voxels("tank", palette: "ts-normals"));

			Assert.That(errors, Has.Count.EqualTo(1));
			Assert.That(errors[0], Does.Contain("voxel tanktur,"));
			Assert.That(Check("tank:\n\tidle:\n", files, Voxels("tank", palette: "ts-normals")), Is.Empty);
		}

		[Test]
		public void AnImageWithoutModelSequencesIsPassedOver()
		{
			var files = new Dictionary<string, NormalType[]> { ["tank"] = new[] { TS } };

			Assert.That(Check("other:\n\tidle:\n", files, Voxels("tank")), Is.Empty);
		}

		[Test]
		public void APaletteNoNormalsPaletteDefinesIsPassedOver()
		{
			var files = new Dictionary<string, NormalType[]> { ["tank"] = new[] { TS } };

			Assert.That(Check("tank:\n\tidle:\n", files, Voxels("tank", palette: "custom")), Is.Empty);
		}

		[Test]
		public void AnActorWithoutVoxelsIsLeftAlone()
		{
			var files = new Dictionary<string, NormalType[]> { ["tank"] = new[] { TS } };

			Assert.That(Check("tank:\n\tidle:\n", files, new ActorInfo("tank", Array.Empty<TraitInfo>())), Is.Empty);
		}

		static List<string> Check(string modelSequences, Dictionary<string, NormalType[]> files, params ActorInfo[] actors)
		{
			var sequences = MiniYaml.FromString(modelSequences, "voxels.yaml").ToDictionary(n => n.Key);
			var errors = new List<string>();
			CheckVoxelNormals.Check(errors.Add, actors, sequences, Palettes,
				file => files.TryGetValue(file, out var kinds) ? kinds : null);

			return errors;
		}

		static ActorInfo Voxels(string actor, string image = null, string palette = null)
		{
			var fields = new List<(string Key, string Value)>();
			if (image != null)
				fields.Add(("Image", image));

			if (palette != null)
				fields.Add(("NormalsPalette", palette));

			return new ActorInfo(actor, TraitYaml.Load<RenderVoxelsInfo>(fields.ToArray()));
		}
	}
}
