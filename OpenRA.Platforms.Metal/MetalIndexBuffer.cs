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

namespace OpenRA.Platforms.Metal
{
	// Indices the engine writes once, when it makes the buffer.
	sealed class MetalIndexBuffer : IIndexBuffer
	{
		readonly MetalGraphicsContext context;
		readonly IntPtr handle;
		bool disposed;

		public MetalIndexBuffer(MetalGraphicsContext context, uint[] indices)
		{
			this.context = context;
			handle = NativeMethods.IndexBufferCreate(context.Handle, indices, indices.Length);
			if (handle == IntPtr.Zero)
				throw context.Failure($"Metal could not create an index buffer of {indices.Length} indices");
		}

		public void Bind()
		{
			context.VerifyThreadAffinity();
			if (disposed)
				throw new ObjectDisposedException(GetType().Name);

			context.BindIndices(handle);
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
				context.ForgetIndices(handle);
				NativeMethods.IndexBufferDestroy(context.Handle, handle);
			});
		}

		// One the engine never disposed is destroyed at the next frame: Release defers a call from the finalizer's thread.
		~MetalIndexBuffer()
		{
			Dispose(false);
		}
	}
}
