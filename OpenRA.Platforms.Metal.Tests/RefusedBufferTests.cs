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
using System.Runtime.CompilerServices;
using NUnit.Framework;
using OpenRA.Graphics;

namespace OpenRA.Platforms.Metal.Tests
{
	// The runtime finalizes a buffer whose constructor threw. A destroy queued from there would reach the native layer at the
	// next frame with the NULL handle of the buffer it never made, and be reported there as the engine's misuse.
	[TestFixture]
	public class RefusedBufferTests : MetalContextFixture
	{
		[Test]
		public void AVertexBufferOfANegativeSizeLeavesNothingToDestroy()
		{
			Assert.That(MakeVertexBufferOfANegativeSize, Throws.InvalidOperationException);
			FinalizeWhatIsUnreachable();

			Assert.That(context.QueuedReleases, Is.Zero);
		}

		[Test]
		public void AnIndexBufferOfNoIndicesLeavesNothingToDestroy()
		{
			Assert.That(MakeIndexBufferOfNoIndices, Throws.InvalidOperationException);
			FinalizeWhatIsUnreachable();

			Assert.That(context.QueuedReleases, Is.Zero);
		}

		static void FinalizeWhatIsUnreachable()
		{
			GC.Collect();
			GC.WaitForPendingFinalizers();
		}

		// Frames of their own, so that nothing on the test's stack keeps the half-made buffer reachable.
		[MethodImpl(MethodImplOptions.NoInlining)]
		void MakeVertexBufferOfANegativeSize() => _ = new MetalVertexBuffer<Vertex>(context, -1);

		[MethodImpl(MethodImplOptions.NoInlining)]
		void MakeIndexBufferOfNoIndices() => _ = new MetalIndexBuffer(context, Array.Empty<uint>());
	}
}
