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
using OpenRA.Primitives;

namespace OpenRA.Platforms.Metal.Tests
{
	// A disposed context's native object is freed at once, and a texture's, frame buffer's or buffer's at the next frame,
	// so every call that would hand its handle to native code must throw instead, and a shader must drop a disposed
	// texture from its slots.
	[TestFixture]
	public class DisposedHandleTests : MetalContextFixture
	{
		static readonly Size TextureSize = new(2, 2);
		static readonly byte[] Pixels = new byte[4 * TextureSize.Width * TextureSize.Height];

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

		// The native context goes with the context, and every wrapper reaches it through the context's handle.
		[Test]
		public void EveryCallThroughADisposedContextThrows()
		{
			var texture = context.CreateTexture();
			context.Dispose();

			Assert.Throws<ObjectDisposedException>(context.Present);
			Assert.Throws<ObjectDisposedException>(context.Clear);
			Assert.Throws<ObjectDisposedException>(() => context.CreateTexture());
			Assert.Throws<ObjectDisposedException>(() => texture.SetData(Pixels, TextureSize.Width, TextureSize.Height));
		}

		// A texture's finalizer can run after the context is gone, and its Dispose must not reach the freed context.
		[Test]
		public void DisposingATextureAfterItsContextIsHarmless()
		{
			var texture = context.CreateTexture();
			context.Dispose();

			Assert.DoesNotThrow(texture.Dispose);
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
