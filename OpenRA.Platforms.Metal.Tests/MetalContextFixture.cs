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
using System.Threading.Tasks;
using NUnit.Framework;

namespace OpenRA.Platforms.Metal.Tests
{
	// The fixtures here work on a context over the test shaders, made before each test and disposed after it. It has no
	// window: the native layer renders offscreen then, and disposing the context destroys no view.
	public abstract class MetalContextFixture
	{
		private protected MetalGraphicsContext context;

		[SetUp]
		public void CreateContext()
		{
			var directory = TestContext.CurrentContext.TestDirectory;

			// Without the library every test would fail making the context rather than on the behaviour it is about.
			if (!File.Exists(Path.Combine(directory, "libyrmetal.dylib")))
			{
				// make builds it on macOS, where a missing library is a broken build, not tests to skip.
				const string Reason = "libyrmetal.dylib is not next to the tests: make builds it on macOS.";
				if (OperatingSystem.IsMacOS())
					Assert.Fail(Reason);

				Assert.Ignore(Reason);
			}

			context = new MetalGraphicsContext(null, IntPtr.Zero, Path.Combine(directory, "fixtures", "shaders"));
		}

		[TearDown]
		public void DisposeContext() => context?.Dispose();

		// The renderer belongs to the thread that made the context, so a thread check needs a call from another one.
		protected static void OffThread(Action action) => Task.Run(action).GetAwaiter().GetResult();

		// Other refusals throw the same type, so only the message shows that the thread check refused the call.
		protected static void AssertRefusedOffThread(Action action)
		{
			var e = Assert.Throws<InvalidOperationException>(() => OffThread(action));
			Assert.That(e.Message, Does.StartWith("Cross-thread operation not valid"));
		}
	}
}
