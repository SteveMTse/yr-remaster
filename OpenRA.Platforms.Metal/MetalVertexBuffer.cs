#region Copyright & License Information
/*
 * Copyright (c) The OpenRA Developers and Contributors
 * This file is part of OpenRA, which is free software. It is made
 * available to you under the terms of the GNU General Public License
 * as published by the Free Software Foundation, either version 3 of the
 * License, or (at your option) any later version. For more
 * information, see COPYING.
 */
#endregion

using System;
using System.Runtime.InteropServices;

namespace OpenRA.Platforms.Metal
{
	// Vertices the engine writes each frame. The native buffer stores a write the GPU may still be reading separately, so SetData never waits.
	sealed class MetalVertexBuffer<T> : IVertexBuffer<T> where T : struct
	{
		static readonly int VertexSize = Marshal.SizeOf<T>();

		readonly MetalGraphicsContext context;
		readonly IntPtr handle;
		readonly int capacity;
		bool disposed;

		public MetalVertexBuffer(MetalGraphicsContext context, int size)
		{
			this.context = context;
			capacity = size;
			handle = NativeMethods.VertexBufferCreate(context.Handle, VertexSize, size);
			if (handle == IntPtr.Zero)
				throw context.Failure($"Metal could not create a vertex buffer of {size} vertices");
		}

		public void Bind()
		{
			context.VerifyThreadAffinity();
			if (disposed)
				throw new ObjectDisposedException(GetType().Name);

			context.BindVertices(handle);
		}

		public void SetData(T[] vertices, int length) => SetData(vertices, 0, 0, length);

		public void SetData(ref T[] vertices, int length) => SetData(vertices, 0, 0, length);

		public unsafe void SetData(T[] vertices, int offset, int start, int length)
		{
			context.VerifyThreadAffinity();
			if (disposed)
				throw new ObjectDisposedException(GetType().Name);

			// Compared as a length rather than an end, which could wrap past the largest int and pass.
			if (start < 0 || length < 0 || length > capacity - start)
				throw new ArgumentOutOfRangeException(nameof(start), $"{length} vertices from {start} don't fit a buffer of {capacity}.");

			if (length == 0)
				return;

			var bytes = MemoryMarshal.AsBytes(vertices.AsSpan(offset, length));
			fixed (byte* data = bytes)
				NativeMethods.VertexBufferWrite(context.Handle, handle, start, (IntPtr)data, length);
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

			// The finalizer also runs for a buffer whose constructor threw, when there is no native one to destroy.
			if (handle == IntPtr.Zero)
				return;

			context.Release(() =>
			{
				context.ForgetVertices(handle);
				NativeMethods.VertexBufferDestroy(context.Handle, handle);
			});
		}

		// One the engine never disposed is destroyed at the next frame: Release defers a call from the finalizer's thread.
		~MetalVertexBuffer()
		{
			Dispose(false);
		}
	}
}
