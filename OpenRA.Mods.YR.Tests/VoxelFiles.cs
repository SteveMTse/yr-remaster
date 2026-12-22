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
using System.Linq;
using OpenRA.Mods.Cnc.FileFormats;

namespace OpenRA.Mods.YR.Tests
{
	/// <summary>Made-up voxels and animations, which the engine's readers only make out of files.</summary>
	static class VoxelFiles
	{
		/// <summary>A voxel of <paramref name="sections"/>.</summary>
		public static VxlReader Voxel(params VxlLimb[] sections)
		{
			// A file without a section, of which the reader asks for nothing but its head.
			var stream = new MemoryStream();
			var writer = new BinaryWriter(stream);
			writer.Write("Voxel Animation\0".Select(c => (byte)c).ToArray());
			writer.Write(new byte[802 - 16]);

			stream.Position = 0;
			return new VxlReader(stream) { Limbs = sections };
		}

		/// <summary>
		/// A section with one voxel of colour 7 in each of its columns, whose normals are <paramref name="normals"/>.
		/// </summary>
		public static VxlLimb Section(NormalType kind, float scale, params byte[] normals)
		{
			var map = new Dictionary<byte, VxlElement>[normals.Length, 1];
			for (var x = 0; x < normals.Length; x++)
				map[x, 0] = new Dictionary<byte, VxlElement> { [0] = new VxlElement(7, normals[x]) };

			return new VxlLimb { Type = kind, Scale = scale, VoxelMap = map };
		}

		/// <summary>An animation whose every section doubles its size and is shifted by 10, 20 and 30.</summary>
		public static HvaReader Animation(int frames, int sections)
		{
			var stream = new MemoryStream();
			var writer = new BinaryWriter(stream);
			writer.Write(new byte[16]);
			writer.Write(frames);
			writer.Write(sections);
			writer.Write(new byte[16 * sections]);
			for (var i = 0; i < frames * sections; i++)
				foreach (var number in new[] { 2f, 0, 0, 10, 0, 2, 0, 20, 0, 0, 2, 30 })
					writer.Write(number);

			stream.Position = 0;
			return new HvaReader(stream, "test.hva");
		}

		/// <summary>
		/// The matrix of a section in a frame of <paramref name="animation"/>. The engine keeps it column by column, so the
		/// shift is its last four numbers, the fourth always 1.
		/// </summary>
		public static float[] Matrix(HvaReader animation, int frame, int section)
		{
			return animation.Transforms.Skip(16 * ((int)animation.LimbCount * frame + section)).Take(16).ToArray();
		}
	}
}
