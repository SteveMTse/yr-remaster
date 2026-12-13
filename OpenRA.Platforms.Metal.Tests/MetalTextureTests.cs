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
using System.IO;
using System.Threading.Tasks;
using NUnit.Framework;
using OpenRA.Primitives;

namespace OpenRA.Platforms.Metal.Tests
{
	// A texture checks every call before it reaches the native layer, as OpenGL's does: sizes, texel counts and the
	// thread. Its texels must come back as they were written.
	[TestFixture]
	public class MetalTextureTests
	{
		MetalGraphicsContext context;

		[SetUp]
		public void SetUp()
		{
			var directory = TestContext.CurrentContext.TestDirectory;

			// Without the library every test would fail making the context rather than on the check it is about.
			if (!File.Exists(Path.Combine(directory, "libyrmetal.dylib")))
				Assert.Ignore("libyrmetal.dylib is not next to the tests: make builds it on macOS.");

			context = new MetalGraphicsContext(null, IntPtr.Zero, Path.Combine(directory, "fixtures", "shaders"));
		}

		[TearDown]
		public void TearDown() => context?.Dispose();

		static void OffThread(Action action) => Task.Run(action).GetAwaiter().GetResult();

		// OpenGL's texture refuses a size that isn't a power of two, and the engine's sheets are built to fit that.
		[TestCase(3, 2)]
		[TestCase(2, 3)]
		public void SetDataOfANonPowerOfTwoSizeThrows(int width, int height)
		{
			var texture = context.CreateTexture();
			var colors = new byte[4 * width * height];

			Assert.Throws<InvalidDataException>(() => texture.SetData(colors, width, height));
		}

		// The native upload reads width * height texels out of the byte array, so a short one overruns it.
		[Test]
		public void SetDataWithTooFewTexelsThrows()
		{
			var texture = context.CreateTexture();
			var colors = new byte[15];

			var e = Assert.Throws<ArgumentException>(() => texture.SetData(colors, 2, 2));
			Assert.That(e.ParamName, Is.EqualTo("colors"));
		}

		// OpenGL's float upload refuses such a size as its byte upload does.
		[Test]
		public void SetFloatDataOfANonPowerOfTwoSizeThrows()
		{
			var texture = context.CreateTexture();
			var data = new float[4 * 3 * 2];

			Assert.Throws<InvalidDataException>(() => texture.SetFloatData(data, 3, 2));
		}

		// The float upload reads every texel out of the array, so one that is too short overruns it.
		[Test]
		public void SetFloatDataWithTooFewTexelsThrows()
		{
			var texture = context.CreateTexture();
			var data = new float[15];

			var e = Assert.Throws<ArgumentException>(() => texture.SetFloatData(data, 2, 2));
			Assert.That(e.ParamName, Is.EqualTo("data"));
		}

		// A copy makes the texture the rectangle's size, which OpenGL's texture refuses unless it is a power of two.
		[Test]
		public void CopyingANonPowerOfTwoRectangleThrows()
		{
			context.CreateFrameBuffer(new Size(4, 4)).Bind();
			var texture = context.CreateTexture();

			Assert.Throws<InvalidDataException>(() => texture.SetDataFromReadBuffer(new Rectangle(0, 0, 3, 4)));
		}

		// The engine reads textures back to save them, so what SetData wrote must come back byte for byte.
		[Test]
		public void GetDataGivesBackTheTexelsSetData()
		{
			var texture = context.CreateTexture();
			var colors = new byte[16];
			for (var i = 0; i < colors.Length; i++)
				colors[i] = (byte)i;

			texture.SetData(colors, 2, 2);
			var readBack = texture.GetData();

			Assert.That(readBack, Is.EqualTo(colors));
			Assert.That(texture.Size, Is.EqualTo(new Size(2, 2)));
		}

		// Only a BGRA texture's texels are bytes, so a float texture read as bytes would hand the engine garbage.
		[Test]
		public void GetDataOfAFloatTextureThrows()
		{
			var texture = context.CreateTexture();
			texture.SetFloatData(new float[16], 2, 2);

			Assert.Throws<InvalidOperationException>(() => texture.GetData());
		}

		// The filter is a property of ITexture, which the engine reads back as well as sets.
		[Test]
		public void ScaleFilterGivesBackTheFilterSet()
		{
			var texture = context.CreateTexture();
			texture.SetData(new byte[16], 2, 2);
			texture.ScaleFilter = TextureScaleFilter.Linear;

			Assert.That(texture.ScaleFilter, Is.EqualTo(TextureScaleFilter.Linear));
		}

		// Like OpenGL's, the texture belongs to the thread that made the context: the native layer isn't thread-safe.
		[Test]
		public void EveryTextureCallFromAnotherThreadThrows()
		{
			var texture = context.CreateTexture();

			Assert.Throws<InvalidOperationException>(() => OffThread(() => _ = texture.Size));
			Assert.Throws<InvalidOperationException>(
				() => OffThread(() => texture.ScaleFilter = TextureScaleFilter.Linear));
			Assert.Throws<InvalidOperationException>(() => OffThread(() => texture.SetData(new byte[16], 2, 2)));
			Assert.Throws<InvalidOperationException>(() => OffThread(() => texture.SetFloatData(new float[16], 2, 2)));
			Assert.Throws<InvalidOperationException>(
				() => OffThread(() => texture.SetDataFromReadBuffer(new Rectangle(0, 0, 4, 4))));
			Assert.Throws<InvalidOperationException>(() => OffThread(() => texture.GetData()));
		}
	}
}
