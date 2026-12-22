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

using System.Collections.Generic;
using System.IO;
using OpenRA.FileSystem;

namespace OpenRA.Mods.YR.Tests
{
	/// <summary>Files that a test makes up, as a file system and as a package.</summary>
	sealed class InMemoryFiles : IReadOnlyFileSystem, IReadOnlyPackage
	{
		readonly Dictionary<string, byte[]> files = new();

		public byte[] this[string filename] { set => files[filename] = value; }

		public string Name => "in memory";
		public IEnumerable<string> Contents => files.Keys;
		public bool Contains(string filename) { return files.ContainsKey(filename); }
		public bool Exists(string filename) { return Contains(filename); }
		public bool IsExternalFile(string filename) { return false; }
		public Stream Open(string filename) { return new MemoryStream(files[filename]); }
		public Stream GetStream(string filename) { return TryOpen(filename, out var s) ? s : null; }
		public IReadOnlyPackage OpenPackage(string filename, FileSystem.FileSystem context) { return null; }

		public bool TryOpen(string filename, out Stream s)
		{
			s = Contains(filename) ? Open(filename) : null;
			return s != null;
		}

		public bool TryGetPackageContaining(string path, out IReadOnlyPackage package, out string filename)
		{
			package = this;
			filename = path;
			return Contains(path);
		}

		public void Dispose() { }
	}
}
