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
using System.IO;
using System.Runtime.InteropServices;
using System.Threading.Tasks;
using NUnit.Framework;
using OpenRA.Graphics;
using OpenRA.Primitives;

namespace OpenRA.Platforms.Metal.Tests
{
	// A shader keeps its uniforms in the byte blocks that go with each draw, and its textures in slots. Both must take
	// what the engine sets as OpenGL's shader does, and refuse what OpenGL's refuses.
	[TestFixture]
	public class MetalShaderTests
	{
		static readonly Size TextureSize = new(2, 2);
		static readonly byte[] Pixels = new byte[4 * TextureSize.Width * TextureSize.Height];

		MetalGraphicsContext context;
		MetalShader shader;

		[SetUp]
		public void SetUp()
		{
			var directory = TestContext.CurrentContext.TestDirectory;

			// Without the library every test would fail making the context rather than on what the shader does.
			if (!File.Exists(Path.Combine(directory, "libyrmetal.dylib")))
				Assert.Ignore("libyrmetal.dylib is not next to the tests: make builds it on macOS.");

			context = new MetalGraphicsContext(null, IntPtr.Zero, Path.Combine(directory, "fixtures", "shaders"));
			shader = (MetalShader)context.CreateShader(new CombinedShaderBindings());
		}

		[TearDown]
		public void TearDown() => context?.Dispose();

		MetalTexture TextureWithPixels()
		{
			var texture = (MetalTexture)context.CreateTexture();
			texture.SetData(Pixels, TextureSize.Width, TextureSize.Height);
			return texture;
		}

		static float[] FloatsAt(byte[] block, int offset, int count)
		{
			return MemoryMarshal.Cast<byte, float>(block.AsSpan(offset, count * sizeof(float))).ToArray();
		}

		static void OffThread(Action action) => Task.Run(action).GetAwaiter().GetResult();

		// OpenGL's shader takes one to four floats from an array, and its length check keeps a bad length from reading
		// past the array's end.
		[TestCase(0)]
		[TestCase(5)]
		public void SetVecOfALengthOtherThanOneToFourThrows(int length)
		{
			Assert.Throws<InvalidDataException>(() => shader.SetVec("Scroll", new float[5], length));
		}

		// A matrix is sixteen floats in OpenGL too; the count is checked before the name, as OpenGL's shader does.
		[TestCase(15)]
		[TestCase(17)]
		public void SetMatrixOfOtherThanSixteenFloatsThrows(int count)
		{
			Assert.Throws<InvalidDataException>(() => shader.SetMatrix("Scroll", new float[count]));
		}

		// The world's scroll goes to the vertex function with every draw, so its floats must land where that reads them.
		[Test]
		public void SetVecStoresItsFloatsAtTheUniformsVertexOffset()
		{
			shader.SetVec("Scroll", 1, 2, 3);

			Assert.That(shader.Program.Layout.TryGetSlot("Scroll", out var slot), Is.True);
			Assert.That(FloatsAt(shader.Uniforms.Vertex, slot.VertexOffset, 3), Is.EqualTo(new[] { 1f, 2f, 3f }));
			Assert.That(slot.FragmentOffset, Is.EqualTo(-1));
		}

		// The engine may pass a longer array than the uniform holds; the floats past `length` belong to the next uniform.
		[Test]
		public void SetVecOfAnArrayStoresOnlyLengthFloats()
		{
			shader.SetVec("DepthPreviewParams", new[] { 4f, 5f, 6f }, 2);

			Assert.That(shader.Program.Layout.TryGetSlot("DepthPreviewParams", out var slot), Is.True);
			Assert.That(FloatsAt(shader.Uniforms.Fragment, slot.FragmentOffset, 2), Is.EqualTo(new[] { 4f, 5f }));
			Assert.That(shader.Uniforms.Fragment.AsSpan(slot.FragmentOffset + 2 * sizeof(float), 4).ToArray(),
				Is.EqualTo(new byte[4]));
		}

		// Metal's bool is one byte, so a flag the engine turns off again must clear that byte.
		[Test]
		public void SetBoolStoresAOneByteFlag()
		{
			shader.SetBool("EnablePixelArtScaling", true);

			Assert.That(shader.Program.Layout.TryGetSlot("EnablePixelArtScaling", out var slot), Is.True);
			Assert.That(shader.Uniforms.Fragment[slot.FragmentOffset], Is.EqualTo((byte)1));

			shader.SetBool("EnablePixelArtScaling", false);
			Assert.That(shader.Uniforms.Fragment[slot.FragmentOffset], Is.EqualTo((byte)0));
		}

		// OpenGL's shader looks a name up in its uniform cache, which throws for one its program lacks.
		[Test]
		public void SettingAUniformThatIsNotInTheProgramThrows()
		{
			Assert.Throws<KeyNotFoundException>(() => shader.SetVec("NoSuchUniform", 1));
		}

		// A value of another size than the uniform would spill into its neighbour or leave part of it stale.
		[Test]
		public void SettingAUniformOfAnotherTypeThrows()
		{
			Assert.Throws<InvalidOperationException>(() => shader.SetVec("Scroll", 1, 2));
		}

		// OpenGL's shader ignores a null texture and keeps the one it had, and the engine's renderers rely on it.
		[Test]
		public void ANullTextureLeavesTheSlotAsItWas()
		{
			var texture = TextureWithPixels();
			shader.SetTexture("Texture0", texture);
			shader.SetTexture("Texture0", null);
			shader.PrepareTextures();

			Assert.That(shader.TextureHandles[shader.Program.TextureSlot("Texture0")], Is.EqualTo(texture.Handle));
		}

		// OpenGL's shader ignores a texture for a name its program doesn't sample.
		[Test]
		public void ATextureForANameThatIsNoSamplerIsIgnored()
		{
			shader.SetTexture("NoSuchSampler", TextureWithPixels());
			shader.PrepareTextures();

			foreach (var handle in shader.TextureHandles)
				Assert.That(handle, Is.EqualTo(IntPtr.Zero));
		}

		// Metal is driven from the thread that made the context, as OpenGL is, so any other thread must be refused
		// before it touches a block a draw may be reading.
		[Test]
		public void EveryCallFromAnotherThreadThrows()
		{
			var texture = TextureWithPixels();

			Assert.Throws<InvalidOperationException>(() => OffThread(() => shader.SetBool("EnablePixelArtScaling", true)));
			Assert.Throws<InvalidOperationException>(() => OffThread(() => shader.SetVec("PaletteRows", 1)));
			Assert.Throws<InvalidOperationException>(() => OffThread(() => shader.SetVec("DepthPreviewParams", 1, 2)));
			Assert.Throws<InvalidOperationException>(() => OffThread(() => shader.SetVec("Scroll", 1, 2, 3)));
			Assert.Throws<InvalidOperationException>(() => OffThread(() => shader.SetVec("DepthPreviewParams", new[] { 1f, 2f }, 2)));
			Assert.Throws<InvalidOperationException>(() => OffThread(() => shader.SetTexture("Palette", texture)));
			Assert.Throws<InvalidOperationException>(() => OffThread(() => shader.SetMatrix("Scroll", new float[16])));
			Assert.Throws<InvalidOperationException>(() => OffThread(shader.PrepareRender));
			Assert.Throws<InvalidOperationException>(() => OffThread(shader.Bind));
		}
	}
}
