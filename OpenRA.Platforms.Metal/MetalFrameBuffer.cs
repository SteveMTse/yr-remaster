#region Copyright & License Information
/*
 * Copyright (c) The OpenRA Developers and Contributors
 * This file is part of OpenRA, which is free software. It is made
 * available to you under the terms of the GNU General Public License
 * as published by the Free Software Foundation, either version 3 of
 * the License, or (at your option) any later version. For more information, see COPYING.
 */
#endregion

using System;
using System.IO;
using OpenRA.Primitives;

namespace OpenRA.Platforms.Metal
{
	// An offscreen target. Binding it clears it to its colour and depth, as OpenGL's frame buffer does.
	sealed class MetalFrameBuffer : IFrameBuffer
	{
		readonly MetalGraphicsContext context;
		readonly IntPtr handle;
		readonly MetalTexture texture;
		bool scissored;
		bool disposed;

		public MetalFrameBuffer(MetalGraphicsContext context, Size size, Color clearColor)
		{
			this.context = context;
			if (!Exts.IsPowerOf2(size.Width) || !Exts.IsPowerOf2(size.Height))
				throw new InvalidDataException($"Frame buffer size ({size.Width}x{size.Height}) must be a power of two");

			handle = NativeMethods.FramebufferCreate(context.Handle, size.Width, size.Height,
				clearColor.R / 255f, clearColor.G / 255f, clearColor.B / 255f, clearColor.A / 255f);
			if (handle == IntPtr.Zero)
				throw context.Failure($"Metal could not create a {size.Width}x{size.Height} frame buffer");

			texture = new MetalTexture(context, NativeMethods.FramebufferTexture(context.Handle, handle));
		}

		public void Bind()
		{
			context.VerifyThreadAffinity();

			// Once disposed, the native frame buffer is gone; unbinding and the scissor only touch the context.
			if (disposed)
				throw new ObjectDisposedException(nameof(MetalFrameBuffer));

			NativeMethods.BindFramebuffer(context.Handle, handle);
		}

		public void Unbind()
		{
			if (scissored)
				throw new InvalidOperationException("Attempting to unbind FrameBuffer with an active scissor region.");

			context.VerifyThreadAffinity();
			NativeMethods.BindWindow(context.Handle);
		}

		public void EnableScissor(Rectangle rect)
		{
			context.VerifyThreadAffinity();
			NativeMethods.SetScissor(context.Handle, rect.X, rect.Y, Math.Max(rect.Width, 0), Math.Max(rect.Height, 0));
			scissored = true;
		}

		public void DisableScissor()
		{
			context.VerifyThreadAffinity();
			NativeMethods.DisableScissor(context.Handle);
			scissored = false;
		}

		public ITexture Texture
		{
			get
			{
				context.VerifyThreadAffinity();
				return texture;
			}
		}

		public void Dispose()
		{
			Dispose(true);
			GC.SuppressFinalize(this);
		}

		void Dispose(bool _)
		{
			if (disposed)
				return;

			disposed = true;

			// The finalizer also runs for a frame buffer whose constructor threw, before or after making the native one.
			texture?.Dispose();
			if (handle != IntPtr.Zero)
				context.Release(() => NativeMethods.FramebufferDestroy(context.Handle, handle));
		}

		// One the engine never disposed is destroyed at the next frame: Release defers a call from the finalizer's thread.
		~MetalFrameBuffer()
		{
			Dispose(false);
		}
	}
}
