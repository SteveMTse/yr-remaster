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
	// The vertex and index buffers check every call before native code sees it, as OpenGL's would raise a GL error:
	// ranges, what stays bound after a disposal, and the thread.
	[TestFixture]
	public class MetalBufferTests : MetalContextFixture
	{
		// The native buffer holds exactly its vertices, so a write past either end would corrupt the memory beside it.
		[Test]
		public void AWritePastTheVertexBufferIsRefused()
		{
			var buffer = context.CreateVertexBuffer<Vertex>(4);

			Assert.Throws<ArgumentOutOfRangeException>(() => buffer.SetData(new Vertex[5], 0, 0, 5));
			Assert.Throws<ArgumentOutOfRangeException>(() => buffer.SetData(new Vertex[2], 0, 3, 2));
			Assert.Throws<ArgumentOutOfRangeException>(() => buffer.SetData(new Vertex[1], 0, -1, 1));
		}

		// OpenGL makes a buffer of no vertices, and the engine's voxel loader asks for one when no model loaded, writes
		// its none into it and binds it.
		[Test]
		public void AVertexBufferOfNoVerticesIsMadeAsOpenGLMakesOne()
		{
			var buffer = context.CreateVertexBuffer<Vertex>(0);

			Assert.DoesNotThrow(() =>
			{
				buffer.SetData(Array.Empty<Vertex>(), 0);
				buffer.Bind();
			});
			Assert.Throws<ArgumentOutOfRangeException>(() => buffer.SetData(new Vertex[1], 1));
		}

		// The engine flushes empty batches, which must cost nothing rather than throw.
		[Test]
		public void AnEmptyWriteIsAccepted()
		{
			var buffer = context.CreateVertexBuffer<Vertex>(4);

			Assert.DoesNotThrow(() => buffer.SetData(Array.Empty<Vertex>(), 0, 0, 0));
		}

		// The native buffer holds exactly its vertices, so a range whose end wraps past the largest int must not slip
		// under the size check and have native code write outside it.
		[Test]
		public void AWriteWhoseEndOverflowsIsRefused()
		{
			var vertexBuffer = context.CreateVertexBuffer<Vertex>(4);

			Assert.Throws<ArgumentOutOfRangeException>(() => vertexBuffer.SetData(new Vertex[1], 0, int.MaxValue, 1));
		}

		// A negative length can only come from a miscounted batch, and must not reach native code as a vertex count.
		[Test]
		public void ANegativeLengthIsRefused()
		{
			var vertexBuffer = context.CreateVertexBuffer<Vertex>(4);

			Assert.Throws<ArgumentOutOfRangeException>(() => vertexBuffer.SetData(new Vertex[1], 0, 0, -1));
		}

		// SetData takes a range of the engine's array as well as one of the buffer; a range reaching past the end of
		// that array must be refused before native code reads it.
		[Test]
		public void AWriteReadingPastTheEnginesArrayIsRefused()
		{
			var vertexBuffer = context.CreateVertexBuffer<Vertex>(4);

			Assert.Throws<ArgumentOutOfRangeException>(() => vertexBuffer.SetData(new Vertex[2], 1, 0, 2));
		}

		// A disposed buffer's native memory is freed at the next frame, so the next draw must not find it still bound.
		[Test]
		public void DisposingTheBoundVertexBufferUnbindsIt()
		{
			context.CreateShader(new CombinedShaderBindings()).Bind();
			var vertexBuffer = context.CreateVertexBuffer<Vertex>(4);
			vertexBuffer.Bind();
			context.CreateFrameBuffer(new Size(4, 4)).Bind();

			vertexBuffer.Dispose();

			var e = Assert.Throws<InvalidOperationException>(
				() => context.DrawPrimitives(PrimitiveType.TriangleList, 0, 3));
			Assert.That(e.Message, Is.EqualTo("Draw call without a bound vertex buffer."));
		}

		// Many buffers are alive at once, so disposing one that isn't bound must leave the bound one in place.
		[Test]
		public void DisposingAnotherVertexBufferKeepsTheBoundOne()
		{
			context.CreateShader(new CombinedShaderBindings()).Bind();
			var vertexBuffer = context.CreateVertexBuffer<Vertex>(4);
			vertexBuffer.Bind();
			context.CreateFrameBuffer(new Size(4, 4)).Bind();

			var otherVertexBuffer = context.CreateVertexBuffer<Vertex>(4);
			otherVertexBuffer.Dispose();

			Assert.DoesNotThrow(() => context.DrawPrimitives(PrimitiveType.TriangleList, 0, 3));
		}

		// A disposed index buffer's native memory is freed at the next frame, so DrawElements must not find it still
		// bound.
		[Test]
		public void DisposingTheBoundIndexBufferUnbindsIt()
		{
			var indexBuffer = context.CreateIndexBuffer(new uint[] { 0, 1, 2 });
			indexBuffer.Bind();

			indexBuffer.Dispose();

			var e = Assert.Throws<InvalidOperationException>(() => context.DrawElements(3, 0));
			Assert.That(e.Message, Is.EqualTo("DrawElements needs a bound index buffer."));
		}

		// Metal can't make an empty buffer, so the exception carries the native layer's reason into the engine's log.
		[Test]
		public void AnEmptyIndexBufferIsRefusedWithTheNativeReason()
		{
			var e = Assert.Throws<InvalidOperationException>(() => context.CreateIndexBuffer(Array.Empty<uint>()));

			Assert.That(e.Message, Does.Contain("an index buffer of 0 indices was asked for; none was made"));
		}

		// Like OpenGL's, a buffer belongs to the thread that made the context: the native layer isn't thread-safe.
		[Test]
		public void EveryBufferCallFromAnotherThreadThrows()
		{
			var vertices = new Vertex[4];
			var vertexBuffer = context.CreateVertexBuffer<Vertex>(4);
			var indexBuffer = context.CreateIndexBuffer(new uint[] { 0, 1, 2 });

			AssertRefusedOffThread(vertexBuffer.Bind);
			AssertRefusedOffThread(() => vertexBuffer.SetData(vertices, 1));
			AssertRefusedOffThread(() => vertexBuffer.SetData(vertices, 0, 0, 1));
			AssertRefusedOffThread(indexBuffer.Bind);
		}

		// OpenGL's threaded context takes a Dispose from any thread, so the Metal one must too, and the buffer must be
		// unusable from then on even though its native memory is freed only at the next frame.
		[Test]
		public void ADisposeFromAnotherThreadIsAcceptedAndTakesEffect()
		{
			var vertexBuffer = context.CreateVertexBuffer<Vertex>(4);
			var indexBuffer = context.CreateIndexBuffer(new uint[] { 0, 1, 2 });

			Assert.DoesNotThrow(() => OffThread(vertexBuffer.Dispose));
			Assert.DoesNotThrow(() => OffThread(indexBuffer.Dispose));

			Assert.Throws<ObjectDisposedException>(vertexBuffer.Bind);
			Assert.Throws<ObjectDisposedException>(indexBuffer.Bind);
		}
	}
}
