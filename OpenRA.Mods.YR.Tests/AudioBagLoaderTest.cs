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
using System.Text;
using NUnit.Framework;
using OpenRA.FileSystem;
using OpenRA.Mods.Cnc.FileSystem;
using OpenRA.Mods.Common.FileFormats;

namespace OpenRA.Mods.YR.Tests
{
	[TestFixture]
	public class AudioBagLoaderTest
	{
		sealed class IndexPackage : IReadOnlyPackage
		{
			readonly byte[] index;

			public IndexPackage(byte[] index)
			{
				this.index = index;
			}

			public string Name => "test";
			public IEnumerable<string> Contents => new[] { "test.idx" };
			public Stream GetStream(string filename) { return new MemoryStream(index); }
			public bool Contains(string filename) { return filename == "test.idx"; }
			public IReadOnlyPackage OpenPackage(string filename, OpenRA.FileSystem.FileSystem context) { return null; }
			public void Dispose() { }
		}

		const uint Stereo = 1;
		const uint Pcm = 2;

		/// <summary>The one sound of a bag that holds these bytes, read as the engine reads it.</summary>
		static byte[] Played(byte[] data, uint flags, out short channels, out int sampleRate)
		{
			using var index = new MemoryStream();
			index.Write(Encoding.ASCII.GetBytes("GABA"));
			index.Write(BitConverter.GetBytes(2));
			index.Write(BitConverter.GetBytes(1));
			index.Write(Encoding.ASCII.GetBytes("shot".PadRight(16, '\0')));
			foreach (var field in new uint[] { 0, (uint)data.Length, 22050, flags, 0 })
				index.Write(BitConverter.GetBytes(field));

			var loader = new AudioBagLoader();
			var files = new OpenRA.FileSystem.FileSystem("test", new Dictionary<string, Manifest>(), new IPackageLoader[] { loader });
			files.Mount(new IndexPackage(index.ToArray()));
			Assert.That(files.TryParsePackage(new MemoryStream(data), "test.bag", out var bag), Is.True);

			using var sound = bag.GetStream("shot.wav");
			Assert.That(WavReader.LoadSound(sound, out var open, out channels, out _, out sampleRate, out _), Is.True);
			using var played = open();
			return played.ReadAllBytes();
		}

		[TestCase(Pcm, 1)]
		[TestCase(Pcm | Stereo, 2)]
		public void AnUncompressedSoundIsPlayedAsItIsStored(uint flags, int expectedChannels)
		{
			var data = new byte[] { 1, 2, 3, 4, 5, 6, 7, 8 };
			Assert.That(Played(data, flags, out var channels, out var sampleRate), Is.EqualTo(data));
			Assert.That((channels, sampleRate), Is.EqualTo(((short)expectedChannels, 22050)));
		}
	}
}
