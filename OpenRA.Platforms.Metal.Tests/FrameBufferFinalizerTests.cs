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
using System.Runtime.CompilerServices;
using NUnit.Framework;
using OpenRA.Primitives;

namespace OpenRA.Platforms.Metal.Tests
{
	// The runtime finalizes a frame buffer whose constructor threw, so the finalizer has to cope with what the
	// constructor never made. An exception on the finalizer's thread ends the process, and so this test run.
	[TestFixture]
	public class FrameBufferFinalizerTests
	{
		[Test]
		public void AFrameBufferOfARefusedSizeIsFinalizedQuietly()
		{
			Assert.That(MakeFrameBufferOfARefusedSize, Throws.TypeOf<InvalidDataException>());

			GC.Collect();
			GC.WaitForPendingFinalizers();
		}

		// A frame of its own, so that nothing on the test's stack keeps the half-made frame buffer reachable.
		[MethodImpl(MethodImplOptions.NoInlining)]
		static void MakeFrameBufferOfARefusedSize() => _ = new MetalFrameBuffer(null, new Size(3, 3), Color.Black);
	}
}
