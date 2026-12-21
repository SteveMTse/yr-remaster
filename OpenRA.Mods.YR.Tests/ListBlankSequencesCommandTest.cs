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
using NUnit.Framework;
using OpenRA.Graphics;
using OpenRA.Mods.YR.UtilityCommands;
using OpenRA.Primitives;

namespace OpenRA.Mods.YR.Tests
{
	[TestFixture]
	public class ListBlankSequencesCommandTest
	{
		static readonly Rectangle Corner = new(2, 1, 3, 4);

		/// <summary>A sequence of the sprites it is given, one row for each of its facings.</summary>
		sealed class FakeSequence : ISpriteSequence
		{
			readonly Sprite[][] sprites;

			public FakeSequence(params Sprite[][] sprites)
			{
				this.sprites = sprites;
			}

			public string Name => "fake";
			public int Length => sprites[0].Length;
			public int Facings => sprites.Length;
			public int Tick => throw new NotSupportedException();
			public int ZOffset => throw new NotSupportedException();
			public int ShadowZOffset => throw new NotSupportedException();
			public Rectangle Bounds => throw new NotSupportedException();
			public bool IgnoreWorldTint => throw new NotSupportedException();
			public float Scale => throw new NotSupportedException();

			public Sprite GetSprite(int frame, WAngle facing)
			{
				return sprites[facing.Angle * sprites.Length / 1024][frame];
			}

			public void ResolveSprites(SpriteCache cache) { throw new NotSupportedException(); }
			public Sprite GetSprite(int frame) { throw new NotSupportedException(); }

			public (Sprite Sprite, WAngle Rotation) GetSpriteWithRotation(int frame, WAngle facing)
			{
				throw new NotSupportedException();
			}

			public Sprite GetShadow(int frame, WAngle facing) { throw new NotSupportedException(); }
			public float GetAlpha(int frame) { throw new NotSupportedException(); }
		}

		/// <summary>A sheet that is empty but for one pixel, which the engine's own writer puts into a channel.</summary>
		static Sheet SheetWithPixel(int x, int y, TextureChannel channel)
		{
			var sheet = new Sheet(SheetType.Indexed, new Size(8, 8));
			var pixel = new Sprite(sheet, new Rectangle(x, y, 1, 1), channel);
			Util.FastCopyIntoChannel(pixel, new byte[] { 7 }, SpriteFrameType.Indexed8);
			return sheet;
		}

		static Sprite SpriteWithPixel(int x, int y)
		{
			return new Sprite(SheetWithPixel(x, y, TextureChannel.Red), Corner, TextureChannel.Red);
		}

		[TestCase("tank:\n\tInherits: ^Vehicle", "truck:\n\tidle:", "idle,muzzle", TestName = "an image of the mod's own")]
		[TestCase("tank:\n\tmuzzle:", "tank:\n\tidle:", "muzzle", TestName = "an image that the mod adds to")]
		[TestCase("tank:\n\tDefaults:", "tank:\n\tidle:", "idle,muzzle", TestName = "an image that it gives defaults")]
		[TestCase("truck:\n\tidle:", "tank:\n\tidle:", "", TestName = "an image that it doesn't name")]
		public void TheModsOwnSequencesAre(string own, string others, string expected)
		{
			var sequences = ListBlankSequencesCommand.OwnSequences(
				"tank", new[] { "idle", "muzzle" }, MiniYaml.FromString(own, "own"), MiniYaml.FromString(others, "others"));

			Assert.That(string.Join(",", sequences), Is.EqualTo(expected));
		}

		[TestCase(TextureChannel.Red)]
		[TestCase(TextureChannel.Green)]
		[TestCase(TextureChannel.Blue)]
		[TestCase(TextureChannel.Alpha)]
		public void ASpriteWithAPixelInItsOwnChannelShowsSomething(TextureChannel channel)
		{
			var sheet = SheetWithPixel(4, 4, channel);
			Assert.That(ListBlankSequencesCommand.IsBlank(new Sprite(sheet, Corner, channel)), Is.False);
		}

		[TestCase(TextureChannel.Red, TextureChannel.Green)]
		[TestCase(TextureChannel.Blue, TextureChannel.Red)]
		[TestCase(TextureChannel.Alpha, TextureChannel.Blue)]
		public void ASpriteIsBlankWhateverTheOtherChannelsHold(TextureChannel filled, TextureChannel own)
		{
			var sheet = SheetWithPixel(4, 4, filled);
			Assert.That(ListBlankSequencesCommand.IsBlank(new Sprite(sheet, Corner, own)), Is.True);
		}

		[TestCase(2, 1)]
		[TestCase(4, 1)]
		[TestCase(2, 4)]
		[TestCase(4, 4)]
		public void APixelInACornerOfTheSpriteCounts(int x, int y)
		{
			Assert.That(ListBlankSequencesCommand.IsBlank(SpriteWithPixel(x, y)), Is.False);
		}

		[TestCase(1, 4)]
		[TestCase(5, 4)]
		[TestCase(4, 0)]
		[TestCase(4, 5)]
		public void ASpriteIsBlankWhateverLiesBesideIt(int x, int y)
		{
			Assert.That(ListBlankSequencesCommand.IsBlank(SpriteWithPixel(x, y)), Is.True);
		}

		[TestCase(2, 1, false)]
		[TestCase(4, 4, false)]
		[TestCase(5, 5, true)]
		public void ASpriteDrawnMirroredIsLookedAtAsWell(int x, int y, bool isBlank)
		{
			var mirrored = Rectangle.FromLTRB(Corner.Right, Corner.Bottom, Corner.Left, Corner.Top);
			var sprite = new Sprite(SheetWithPixel(x, y, TextureChannel.Red), mirrored, TextureChannel.Red);
			Assert.That(ListBlankSequencesCommand.IsBlank(sprite), Is.EqualTo(isBlank));
		}

		[TestCase(TextureChannel.Red, true)]
		[TestCase(TextureChannel.Alpha, false)]
		public void AFullColourSpriteIsBlankWhereItIsTransparent(TextureChannel filled, bool isBlank)
		{
			var sprite = new Sprite(SheetWithPixel(4, 4, filled), Corner, TextureChannel.RGBA);
			Assert.That(ListBlankSequencesCommand.IsBlank(sprite), Is.EqualTo(isBlank));
		}

		[Test]
		public void ASpriteWithoutPixelsIsBlank()
		{
			var sheet = SheetWithPixel(0, 0, TextureChannel.Red);
			Assert.That(ListBlankSequencesCommand.IsBlank(new Sprite(sheet, Rectangle.Empty, TextureChannel.Red)), Is.True);
		}

		[Test]
		public void ASequenceIsBlankWhenEachOfItsFramesIs()
		{
			var blank = SpriteWithPixel(0, 0);
			var sequence = new FakeSequence(new[] { blank, blank }, new[] { blank, blank });
			Assert.That(ListBlankSequencesCommand.IsBlank(sequence), Is.True);
		}

		[TestCase(0, 0)]
		[TestCase(1, 2)]
		[TestCase(3, 1)]
		public void ASequenceThatShowsSomethingInOneFrameOfOneFacingIsNotBlank(int facing, int frame)
		{
			var sprites = new Sprite[4][];
			for (var i = 0; i < sprites.Length; i++)
				sprites[i] = new[] { SpriteWithPixel(0, 0), SpriteWithPixel(0, 0), SpriteWithPixel(0, 0) };

			sprites[facing][frame] = SpriteWithPixel(3, 2);
			Assert.That(ListBlankSequencesCommand.IsBlank(new FakeSequence(sprites)), Is.False);
		}
	}
}
