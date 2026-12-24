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
using System.IO;
using OpenRA.Mods.Common.Installer;
using OpenRA.Mods.Common.Widgets.Logic;

namespace OpenRA.Mods.YR.Installer
{
	/// <summary>
	/// Copies files as <c>Copy</c> does, but gives each its name only once it is whole and the same as the game's file. The
	/// game takes a file that is there for installed, so one that a power cut left half-written, or a bad read made
	/// another, would never be copied again. Where the host has a way to the player's folders, each file is downloaded
	/// before it is copied, as it may be only in the cloud (D-289).
	/// </summary>
	public class CopyWholeSourceAction : ISourceAction
	{
		readonly CopySourceAction copy = new();
		readonly IFolderAccess folderAccess;

		public CopyWholeSourceAction()
			: this(FolderAccess.Current) { }

		/// <summary>An action that downloads each file through <paramref name="folderAccess"/>, unless null.</summary>
		public CopyWholeSourceAction(IFolderAccess folderAccess)
		{
			this.folderAccess = folderAccess;
		}

		public void RunActionOnSource(MiniYaml actionYaml, string path, ModData modData, List<string> extracted, Action<string> updateMessage)
		{
			foreach (var node in actionYaml.Nodes)
			{
				var target = Platform.ResolvePath(node.Key);
				if (File.Exists(target))
				{
					Log.Write("install", "Ignoring installed file " + target);
					continue;
				}

				// A file that is only in the cloud may take long to arrive, while the last file's message would look stuck.
				if (folderAccess != null)
				{
					updateMessage(FluentProvider.GetMessage(
						InstallFromSourceLogic.CopyingFilename, "filename", Path.GetFileName(target)));
				}

				// The engine's copy would fail at a missing file with no word of which it is. The host and the log get the path
				// without the definition's "." and ".." in it.
				var written = Path.GetFullPath(Path.Combine(path, actionYaml.Value, node.Value.Value));
				var source = FolderAccess.Fetch(folderAccess, written)
					?? throw new FileNotFoundException($"The game's folder has no {node.Value.Value}.", written);

				// A folder of its own lets the file keep its name, which the installer shows while it copies.
				var folder = target + ".partial";
				var partial = Path.Combine(folder, Path.GetFileName(target));

				// What a cut-off attempt left may be longer than the file, and would keep its end.
				if (Directory.Exists(folder))
					Directory.Delete(folder, recursive: true);

				Directory.CreateDirectory(folder);
				try
				{
					// The installer deletes what its list names when a later file fails. This folder is none of its business.
					var single = new MiniYaml(actionYaml.Value, new[] { new MiniYamlNode(partial, node.Value) });
					copy.RunActionOnSource(single, path, modData, new List<string>(), updateMessage);

					// As install_content.py compares its copies. Only the two files' equality counts, so the engine's hash serves.
					if (Hash(partial) != Hash(source))
						throw new InvalidDataException($"The copy of {node.Value.Value} differs from the game's file.");

					// A power cut must not find the name on the disk before the contents.
					using (var file = File.OpenWrite(partial))
						file.Flush(flushToDisk: true);

					File.Move(partial, target);
					extracted.Add(target);
				}
				finally
				{
					Directory.Delete(folder, recursive: true);
				}
			}
		}

		static string Hash(string path)
		{
			using (var file = File.OpenRead(path))
				return CryptoUtil.SHA1Hash(file);
		}
	}
}
