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
using NUnit.Framework;
using OpenRA.Graphics;
using OpenRA.Primitives;

namespace OpenRA.Platforms.Metal.Tests
{
	// A disposed texture's or frame buffer's native object is freed at the next frame, so every call that would hand its
	// handle to native code must throw instead, and a shader must drop a disposed texture from its slots. The context has
	// no window: the native layer renders offscreen then, and Dispose destroys no view.
	[TestFixture]
	public class DisposedHandleTests
	{
		static readonly Size TextureSize = new(2, 2);
		static readonly byte[] Pixels = new byte[4 * TextureSize.Width * TextureSize.Height];

		MetalGraphicsContext context;

		[SetUp]
		public void SetUp()
		{
			var directory = TestContext.CurrentContext.TestDirectory;

			// Without the library every test would fail in ContextCreate rather than on a disposed handle.
			if (!File.Exists(Path.Combine(directory, "libyrmetal.dylib")))
				Assert.Ignore("libyrmetal.dylib is not next to the tests: make builds it on macOS.");

			context = new MetalGraphicsContext(null, IntPtr.Zero, Path.Combine(directory, "fixtures", "shaders"));
		}

		[TearDown]
		public void TearDown() => context?.Dispose();

		[Test]
		public void EveryCallOfADisposedTextureThrows()
		{
			var texture = TextureWithPixels();
			texture.Dispose();

			// The filter's getter only reads the field it keeps, so it is the one member left out.
			Assert.Throws<ObjectDisposedException>(() => _ = texture.Size);
			Assert.Throws<ObjectDisposedException>(() => texture.ScaleFilter = TextureScaleFilter.Linear);
			Assert.Throws<ObjectDisposedException>(() => texture.SetData(Pixels, TextureSize.Width, TextureSize.Height));
			Assert.Throws<ObjectDisposedException>(() => texture.SetFloatData(new float[Pixels.Length], TextureSize.Width,
				TextureSize.Height));
			Assert.Throws<ObjectDisposedException>(() => texture.SetDataFromReadBuffer(
				new Rectangle(0, 0, TextureSize.Width, TextureSize.Height)));
			Assert.Throws<ObjectDisposedException>(() => texture.GetData());
		}

		[Test]
		public void ADisposedFrameBufferRefusesToBind()
		{
			var framebuffer = context.CreateFrameBuffer(new Size(16, 16));
			framebuffer.Dispose();

			Assert.Throws<ObjectDisposedException>(framebuffer.Bind);
		}

		[Test]
		public void ADisposedTextureLeavesItsSlotEmpty()
		{
			var shader = (MetalShader)context.CreateShader(new CombinedShaderBindings());
			var texture = TextureWithPixels();
			shader.SetTexture("Texture0", texture);

			var slot = shader.Program.TextureSlot("Texture0");
			Assert.That(slot, Is.Not.EqualTo(-1));

			// PrepareTextures is the last thing before a draw fills TextureHandles, so it has to evict the slot itself.
			shader.PrepareTextures();
			Assert.That(shader.TextureHandles[slot], Is.EqualTo(texture.Handle));

			texture.Dispose();
			shader.PrepareTextures();
			Assert.That(shader.TextureHandles[slot], Is.EqualTo(IntPtr.Zero));
		}

		// A buffer the engine disposed is freed at the next frame, so binding or filling it must fail here, not in Metal.
		[Test]
		public void ADisposedVertexBufferRefusesToBindOrWrite()
		{
			var buffer = context.CreateVertexBuffer<Vertex>(4);
			buffer.Dispose();

			Assert.Throws<ObjectDisposedException>(buffer.Bind);
			Assert.Throws<ObjectDisposedException>(() => buffer.SetData(new Vertex[4], 4));
		}

		// The native buffer holds exactly its vertices, so a write past either end would corrupt the memory beside it.
		[Test]
		public void AWritePastTheVertexBufferIsRefused()
		{
			var buffer = context.CreateVertexBuffer<Vertex>(4);

			Assert.Throws<ArgumentOutOfRangeException>(() => buffer.SetData(new Vertex[5], 0, 0, 5));
			Assert.Throws<ArgumentOutOfRangeException>(() => buffer.SetData(new Vertex[2], 0, 3, 2));
			Assert.Throws<ArgumentOutOfRangeException>(() => buffer.SetData(new Vertex[1], 0, -1, 1));
		}

		// The engine flushes empty batches, which must cost nothing rather than throw.
		[Test]
		public void AnEmptyWriteIsAccepted()
		{
			var buffer = context.CreateVertexBuffer<Vertex>(4);

			Assert.DoesNotThrow(() => buffer.SetData(Array.Empty<Vertex>(), 0, 0, 0));
		}

		// An index buffer the engine disposed is freed at the next frame, so binding it must fail here, not in Metal.
		[Test]
		public void ADisposedIndexBufferRefusesToBind()
		{
			var buffer = context.CreateIndexBuffer(new uint[] { 0, 1, 2 });
			buffer.Dispose();

			Assert.Throws<ObjectDisposedException>(buffer.Bind);
		}

		// Disposal can come from both the owner and teardown, and the native buffer must be freed only once.
		[Test]
		public void DisposingABufferTwiceIsHarmless()
		{
			var vertices = context.CreateVertexBuffer<Vertex>(4);
			var indices = context.CreateIndexBuffer(new uint[] { 0, 1, 2 });
			vertices.Dispose();
			indices.Dispose();

			Assert.DoesNotThrow(vertices.Dispose);
			Assert.DoesNotThrow(indices.Dispose);
		}

		// Written to, so that it is a real native texture: a call with its handle after disposal would reach freed memory.
		MetalTexture TextureWithPixels()
		{
			var texture = (MetalTexture)context.CreateTexture();
			texture.SetData(Pixels, TextureSize.Width, TextureSize.Height);
			return texture;
		}
	}
}
