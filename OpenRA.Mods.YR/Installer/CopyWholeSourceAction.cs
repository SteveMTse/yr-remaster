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

namespace OpenRA.Mods.YR.Installer
{
	/// <summary>
	/// Copies files as <c>Copy</c> does, but gives each its name only once it is whole. The game takes a file that is there
	/// for installed, so one that a power cut left half-written would never be copied again.
	/// </summary>
	public class CopyWholeSourceAction : ISourceAction
	{
		readonly CopySourceAction copy = new();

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
	}
}
