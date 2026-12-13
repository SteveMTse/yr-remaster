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

using NUnit.Framework;

namespace OpenRA.Platforms.Metal.Tests
{
	// The context logs the native layer's reports to the "graphics" channel, which the game opens at startup. The log is
	// written on a thread of its own that ends the process on a channel nobody opened, so the tests open it, to nowhere.
	[SetUpFixture]
	public class GraphicsLogChannel
	{
		[OneTimeSetUp]
		public void Open() => Log.AddChannel("graphics", null);
	}
}
