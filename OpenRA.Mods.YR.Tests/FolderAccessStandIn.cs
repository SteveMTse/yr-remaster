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
using System.Collections.Generic;
using NUnit.Framework;
using OpenRA.Mods.YR.Installer;

namespace OpenRA.Mods.YR.Tests
{
	/// <summary>
	/// The host's way to the player's folders, as the Files app gives it: the player's answers in turn, and the files that
	/// it downloads. A test that runs out of answers fails, even where the code under test catches what it throws.
	/// </summary>
	sealed class FolderAccessStandIn : IFolderAccess
	{
		readonly Queue<string> answers;

		public FolderAccessStandIn(params string[] answers)
		{
			this.answers = new Queue<string>(answers);
		}

		/// <summary>What a download does to a path, as a file that is only in the cloud gets its contents.</summary>
		public Action<string> Downloading { get; init; } = _ => { };

		public int Asked { get; private set; }
		public List<string> Downloaded { get; } = new List<string>();

		public string AskForFolder()
		{
			Asked++;
			if (answers.Count == 0)
				Assert.Fail("Asked the player for a folder once more than the test expects.");

			return answers.Dequeue();
		}

		public void Download(string path)
		{
			Downloaded.Add(path);
			Downloading(path);
		}
	}
}
