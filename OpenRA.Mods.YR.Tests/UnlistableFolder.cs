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
using System.Diagnostics;
using System.IO;
using NUnit.Framework;

namespace OpenRA.Mods.YR.Tests
{
	/// <summary>
	/// A folder whose contents can't be listed while this lives, though what is in it can still be reached by its path: as
	/// an iOS app finds the folders above one that the player gave it in the Files app.
	/// </summary>
	sealed class UnlistableFolder : IDisposable
	{
		readonly string path;

		public UnlistableFolder(string path)
		{
			this.path = path;
			ChangeMode("111");
			try
			{
				// A process that the mode doesn't bind, such as one of root's, can't stand in for the sandbox.
				Assume.That(() => Directory.GetFileSystemEntries(path), Throws.InstanceOf<UnauthorizedAccessException>());
			}
			catch
			{
				ChangeMode("755");
				throw;
			}
		}

		public void Dispose()
		{
			ChangeMode("755");
		}

		void ChangeMode(string mode)
		{
			using (var chmod = Process.Start("chmod", new[] { mode, path }))
			{
				chmod.WaitForExit();
				Assert.That(chmod.ExitCode, Is.Zero, $"chmod {mode} {path}");
			}
		}
	}
}
