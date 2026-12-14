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
using NUnit.Framework;
using OpenRA.FileSystem;
using OpenRA.Mods.YR.UtilityCommands;

namespace OpenRA.Mods.YR.Tests
{
	[TestFixture]
	public class ListPackageCommandTest
	{
		sealed class FakePackage : IReadOnlyPackage
		{
			readonly string[] names;

			public FakePackage(params string[] names)
			{
				this.names = names;
			}

			public int Enumerations { get; private set; }

			public string Name => "fake.mix";

			public IEnumerable<string> Contents
			{
				get
				{
					Enumerations++;
					foreach (var name in names)
						yield return name;
				}
			}

			public Stream GetStream(string filename) { throw new NotSupportedException(); }
			public bool Contains(string filename) { throw new NotSupportedException(); }
			public IReadOnlyPackage OpenPackage(string filename, OpenRA.FileSystem.FileSystem context) { throw new NotSupportedException(); }
			public void Dispose() { }
		}

		static string[] Listed(IReadOnlyPackage package)
		{
			using var output = new StringWriter { NewLine = "\n" };
			ListPackageCommand.WriteContents(package, output);
			return output.ToString().Split('\n');
		}

		[TestCase]
		public void NamesAreSortedOrdinallyOnePerLine()
		{
			// Ordinal: upper case before lower case, and no culture rules.
			var listed = Listed(new FakePackage("rules.ini", "Art.ini", "art.ini", "ai.ini"));
			Assert.That(listed, Is.EqualTo(new[] { "Art.ini", "ai.ini", "art.ini", "rules.ini", "" }));
		}

		[TestCase]
		public void EmptyPackageWritesNothing()
		{
			Assert.That(Listed(new FakePackage()), Is.EqualTo(new[] { "" }));
		}

		[TestCase]
		public void ContentsAreEnumeratedOnce()
		{
			var package = new FakePackage("b", "a");
			Listed(package);
			Assert.That(package.Enumerations, Is.EqualTo(1));
		}
	}
}
