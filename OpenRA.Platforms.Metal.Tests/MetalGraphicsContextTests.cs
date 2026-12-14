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
	// The context and its frame buffers check every call before it reaches the native layer, as OpenGL's do: what a
	// draw needs bound, frame buffer sizes, the scissor when unbinding, and the thread.
	[TestFixture]
	public class MetalGraphicsContextTests : MetalContextFixture
	{
		// Without an index buffer native code would read its indices out of memory that was never bound.
		[Test]
		public void DrawElementsWithoutAnIndexBufferThrows()
		{
			var shader = context.CreateShader(new CombinedShaderBindings());
			shader.Bind();
			context.CreateVertexBuffer<Vertex>(4).Bind();

			Assert.Throws<InvalidOperationException>(() => context.DrawElements(3, 0));
		}

		// An offset in bytes must land on an index boundary or native code reads a partial index as the first one.
		[Test]
		public void DrawElementsAtAnOffsetBetweenIndicesThrows()
		{
			var shader = context.CreateShader(new CombinedShaderBindings());
			shader.Bind();
			context.CreateVertexBuffer<Vertex>(4).Bind();
			context.CreateIndexBuffer(new uint[] { 0, 1, 2 }).Bind();

			var e = Assert.Throws<ArgumentException>(() => context.DrawElements(3, 2));
			Assert.That(e.ParamName, Is.EqualTo("offset"));
		}

		// Without a program bound native code would have no shader to run the vertices through.
		[Test]
		public void ADrawWithoutAShaderThrows()
		{
			context.CreateVertexBuffer<Vertex>(4).Bind();

			var e = Assert.Throws<InvalidOperationException>(
				() => context.DrawPrimitives(PrimitiveType.TriangleList, 0, 3));
			Assert.That(e.Message, Is.EqualTo("Draw call without a bound shader."));
		}

		// The vertices come from the bound buffer, so with none bound native code would have nothing to read.
		[Test]
		public void ADrawWithoutAVertexBufferThrows()
		{
			var shader = context.CreateShader(new CombinedShaderBindings());
			shader.Bind();

			var e = Assert.Throws<InvalidOperationException>(
				() => context.DrawPrimitives(PrimitiveType.TriangleList, 0, 3));
			Assert.That(e.Message, Is.EqualTo("Draw call without a bound vertex buffer."));
		}

		// The checks above must not refuse a draw that has a program, vertices and a target.
		[Test]
		public void ADrawWithEverythingBoundIsAccepted()
		{
			var shader = context.CreateShader(new CombinedShaderBindings());
			shader.Bind();
			context.CreateVertexBuffer<Vertex>(4).Bind();
			context.CreateFrameBuffer(new Size(4, 4)).Bind();

			Assert.DoesNotThrow(() => context.DrawPrimitives(PrimitiveType.TriangleList, 0, 3));
		}

		// OpenGL's frame buffer refuses a size that isn't a power of two, so the engine never asks Metal for one.
		[Test]
		public void AFrameBufferOfANonPowerOfTwoSizeThrows() =>
			Assert.Throws<InvalidDataException>(() => context.CreateFrameBuffer(new Size(3, 4)));

		// A scissor left on by a frame buffer that is no longer bound would clip whatever the engine draws next, so
		// OpenGL's frame buffer refuses to unbind then too.
		[Test]
		public void UnbindingAFrameBufferWithItsScissorOnThrows()
		{
			var frameBuffer = context.CreateFrameBuffer(new Size(4, 4));
			frameBuffer.Bind();
			frameBuffer.EnableScissor(new Rectangle(0, 0, 2, 2));

			Assert.Throws<InvalidOperationException>(frameBuffer.Unbind);
			frameBuffer.DisableScissor();
			Assert.DoesNotThrow(frameBuffer.Unbind);
		}

		// The context belongs to the thread that made it, as OpenGL's does: the native layer isn't thread-safe.
		[Test]
		public void EveryContextCallFromAnotherThreadThrows()
		{
			context.CreateShader(new CombinedShaderBindings()).Bind();
			context.CreateVertexBuffer<Vertex>(4).Bind();
			context.CreateIndexBuffer(new uint[] { 0, 1, 2 }).Bind();

			AssertRefusedOffThread(() => context.CreateVertexBuffer<Vertex>(4));
			AssertRefusedOffThread(() => context.CreateVertices<Vertex>(4));
			AssertRefusedOffThread(() => context.CreateIndexBuffer(new uint[] { 0, 1, 2 }));
			AssertRefusedOffThread(() => context.CreateTexture());
			AssertRefusedOffThread(() => context.CreateFrameBuffer(new Size(4, 4)));
			AssertRefusedOffThread(() => context.CreateFrameBuffer(new Size(4, 4), Color.Black));
			AssertRefusedOffThread(() => context.CreateShader(new CombinedShaderBindings()));
			AssertRefusedOffThread(() => context.EnableScissor(0, 0, 2, 2));
			AssertRefusedOffThread(context.DisableScissor);
			AssertRefusedOffThread(context.Clear);
			AssertRefusedOffThread(context.EnableDepthBuffer);
			AssertRefusedOffThread(context.DisableDepthBuffer);
			AssertRefusedOffThread(context.ClearDepthBuffer);
			AssertRefusedOffThread(() => context.SetBlendMode(BlendMode.Alpha));
			AssertRefusedOffThread(() => context.SetVSyncEnabled(true));
			AssertRefusedOffThread(() => context.DrawPrimitives(PrimitiveType.TriangleList, 0, 3));
			AssertRefusedOffThread(() => context.DrawElements(3, 0));
			AssertRefusedOffThread(context.Present);
			AssertRefusedOffThread(context.Dispose);
		}

		[Test]
		public void EveryFrameBufferCallFromAnotherThreadThrows()
		{
			var frameBuffer = context.CreateFrameBuffer(new Size(4, 4));

			AssertRefusedOffThread(frameBuffer.Bind);
			AssertRefusedOffThread(frameBuffer.Unbind);
			AssertRefusedOffThread(() => frameBuffer.EnableScissor(new Rectangle(0, 0, 2, 2)));
			AssertRefusedOffThread(frameBuffer.DisableScissor);
			AssertRefusedOffThread(() => _ = frameBuffer.Texture);
		}
	}
}
