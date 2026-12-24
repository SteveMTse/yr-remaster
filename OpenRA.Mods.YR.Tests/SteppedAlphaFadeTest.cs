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
using OpenRA.Mods.YR.Graphics;

namespace OpenRA.Mods.YR.Tests
{
	[TestFixture]
	sealed class SteppedAlphaFadeTest
	{
		/// <summary>A sequence's fields: its file and these.</summary>
		static MiniYaml Fields(params string[] fields)
		{
			var text = "idle:\n\tFilename: fade.shp\n" + string.Concat(fields.Select(field => $"\t{field}\n"));
			return MiniYaml.FromString(text, "test.yaml")[0].Value;
		}

		/// <summary>A sequence with these fields besides its file, as far as its constructor reads them.</summary>
		static TheaterSpriteSequence Sequence(params string[] fields)
		{
			return new TheaterSpriteSequence(null, null, "fade", "idle", Fields(fields), null);
		}

		// A frame takes the step of the quarter that it begins in, so three frames never reach the last.
		[TestCase(1, new[] { 1f })]
		[TestCase(2, new[] { 1f, 0.5f })]
		[TestCase(3, new[] { 1f, 0.75f, 0.5f })]
		[TestCase(4, new[] { 1f, 0.75f, 0.5f, 0.25f })]
		[TestCase(5, new[] { 1f, 1f, 0.75f, 0.5f, 0.25f })]
		[TestCase(6, new[] { 1f, 1f, 0.75f, 0.5f, 0.5f, 0.25f })]
		[TestCase(7, new[] { 1f, 1f, 0.75f, 0.75f, 0.5f, 0.5f, 0.25f })]
		[TestCase(8, new[] { 1f, 1f, 0.75f, 0.75f, 0.5f, 0.5f, 0.25f, 0.25f })]
		public void EachQuarterOfTheFramesIsAQuarterMoreSeeThrough(int length, float[] expected)
		{
			var alphas = Enumerable.Range(0, length).Select(frame => TheaterSpriteSequence.SteppedAlpha(frame, length));
			Assert.That(alphas, Is.EqualTo(expected));
		}

		[Test]
		public void ASequenceThatFadesInStepsIsDrawnSoAndAnotherOpaque()
		{
			var fading = Sequence("Length: 4", "SteppedAlphaFade: true");
			var steady = Sequence("Length: 4");
			Assert.That(Enumerable.Range(0, 4).Select(fading.GetAlpha), Is.EqualTo(new[] { 1f, 0.75f, 0.5f, 0.25f }));
			Assert.That(Enumerable.Range(0, 4).Select(steady.GetAlpha), Is.EqualTo(new[] { 1f, 1f, 1f, 1f }));
		}

		[TestCase("Alpha: 0.5")]
		[TestCase("AlphaFade: true")]
		[TestCase("Reverses: true")]
		public void AFadeInStepsTakesNoOtherAlphaAndDoesNotPlayBackwards(string other)
		{
			Assert.Throws<YamlException>(() => Sequence("SteppedAlphaFade: true", other));
		}

		[TestCase("SteppedAlphaFade: true")]
		[TestCase("SteppedAlphaFade: false", "Alpha: 0.5")]
		[TestCase("Alpha: 0.5")]
		public void AFadeInStepsOrAnotherAlphaAloneIsTaken(params string[] fields)
		{
			Assert.DoesNotThrow(() => Sequence(fields));
		}

		[Test]
		public void AFadeInStepsMayComeFromTheImagesDefaultsAndIsRefusedThereWithAnotherAlpha()
		{
			var defaults = MiniYaml.FromString("Defaults:\n\tSteppedAlphaFade: true\n", "test.yaml")[0].Value;
			var fading = new TheaterSpriteSequence(null, null, "fade", "idle", Fields("Length: 4"), defaults);
			Assert.That(Enumerable.Range(0, 4).Select(fading.GetAlpha), Is.EqualTo(new[] { 1f, 0.75f, 0.5f, 0.25f }));
			Assert.Throws<YamlException>(() => new TheaterSpriteSequence(null, null, "fade", "idle", Fields("Alpha: 0.5"), defaults));
		}
	}
}
