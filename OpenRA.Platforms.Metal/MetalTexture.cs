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
	// An engine texture in Metal. A framebuffer's colour attachment is borrowed: its framebuffer destroys it.
	sealed class MetalTexture : ITexture
	{
		readonly MetalGraphicsContext context;
		readonly bool owned;
		TextureScaleFilter scaleFilter;

		// Like every wrapper, made only through the context's Create methods, which check the thread first.
		public MetalTexture(MetalGraphicsContext context)
		{
			this.context = context;
			Handle = NativeMethods.TextureCreate(context.Handle);
			if (Handle == IntPtr.Zero)
				throw context.Failure("Metal could not create a texture");
			owned = true;
		}

		// A framebuffer's colour attachment.
		public MetalTexture(MetalGraphicsContext context, IntPtr attachment)
		{
			this.context = context;
			Handle = attachment;
		}

		public IntPtr Handle { get; }

		public bool IsDisposed { get; private set; }

		public Size Size
		{
			get
			{
				context.VerifyThreadAffinity();
				ThrowIfDisposed();
				return NativeSize();
			}
		}

		public TextureScaleFilter ScaleFilter
		{
			get => scaleFilter;
			set
			{
				context.VerifyThreadAffinity();
				ThrowIfDisposed();
				scaleFilter = value;
				NativeMethods.TextureSetFilter(context.Handle, Handle, (int)value);
			}
		}

		public void SetData(byte[] colors, int width, int height)
		{
			context.VerifyThreadAffinity();
			ThrowIfDisposed();
			if (!Exts.IsPowerOf2(width) || !Exts.IsPowerOf2(height))
				throw new InvalidDataException($"Non-power-of-two array {width}x{height}");

			if (colors.Length < 4 * width * height)
				throw new ArgumentException("Too few texels for the texture size.", nameof(colors));

			NativeMethods.TextureSetData(context.Handle, Handle, colors, width, height);
		}

		public void SetFloatData(float[] data, int width, int height)
		{
			context.VerifyThreadAffinity();
			ThrowIfDisposed();
			if (!Exts.IsPowerOf2(width) || !Exts.IsPowerOf2(height))
				throw new InvalidDataException($"Non-power-of-two array {width}x{height}");

			if (data.Length < 4 * width * height)
				throw new ArgumentException("Too few texels for the texture size.", nameof(data));

			NativeMethods.TextureSetFloatData(context.Handle, Handle, data, width, height);
		}

		public void SetDataFromReadBuffer(Rectangle rect)
		{
			context.VerifyThreadAffinity();
			ThrowIfDisposed();
			if (!Exts.IsPowerOf2(rect.Width) || !Exts.IsPowerOf2(rect.Height))
				throw new InvalidDataException($"Non-power-of-two rectangle {rect.Width}x{rect.Height}");

			NativeMethods.TextureCopyFromTarget(context.Handle, Handle, rect.X, rect.Y, rect.Width, rect.Height);
		}

		public byte[] GetData()
		{
			context.VerifyThreadAffinity();
			ThrowIfDisposed();
			var size = NativeSize();
			var data = new byte[4 * size.Width * size.Height];
			var error = new byte[256];

			if (!NativeMethods.TextureGetData(context.Handle, Handle, data, data.Length, error, error.Length))
				throw new InvalidOperationException($"Metal could not read a texture back: {NativeMethods.Text(error)}");

			return data;
		}

		Size NativeSize()
		{
			NativeMethods.TextureSize(context.Handle, Handle, out var width, out var height);
			return new Size(width, height);
		}

		// Once disposed, the native texture is gone, so a call with its handle would read freed memory.
		void ThrowIfDisposed()
		{
			if (IsDisposed)
				throw new ObjectDisposedException(nameof(MetalTexture));
		}

		public void Dispose()
		{
			Dispose(true);
			GC.SuppressFinalize(this);
		}

		void Dispose(bool _)
		{
			if (IsDisposed)
				return;

			IsDisposed = true;
			if (owned)
				context.Release(() => NativeMethods.TextureDestroy(context.Handle, Handle));
		}

		// One the engine never disposed is destroyed at the next frame: Release defers a call from the finalizer's thread.
		~MetalTexture()
		{
			Dispose(false);
		}
	}
}
