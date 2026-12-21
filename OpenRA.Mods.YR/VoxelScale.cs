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

using OpenRA.Mods.Cnc.FileFormats;

namespace OpenRA.Mods.YR
{
	/// <summary>
	/// How large a voxel is drawn. In the original a section's bounds say how large it is, by a unit that is the same for
	/// every section, and its scale is only what the shifts of its animation are multiplied by. The engine draws each
	/// voxel as large as the scale says, so a section of any scale but the usual one comes out too large or too small
	/// (D-138).
	/// </summary>
	public static class VoxelScale
	{
		/// <summary>The scale at which the engine draws the voxels of a section as large as its bounds say.</summary>
		public const float Usual = 1f / 12;

		// Where a matrix of an animation holds its shift along each axis.
		const int FirstShift = 12;
		const int Axes = 3;
		const int MatrixSize = 16;

		/// <summary>
		/// Gives each of <paramref name="sections"/> the usual scale, and returns what the shifts of each one's animation
		/// have to be multiplied by to stay as long as its own scale made them.
		/// </summary>
		public static float[] MakeUsual(VxlLimb[] sections)
		{
			var factors = new float[sections.Length];
			for (var i = 0; i < sections.Length; i++)
			{
				factors[i] = sections[i].Scale / Usual;
				sections[i].Scale = Usual;
			}

			return factors;
		}

		/// <summary>
		/// Multiplies the shifts of each section in every frame of <paramref name="animation"/> by its one of
		/// <paramref name="factors"/>.
		/// </summary>
		public static void MultiplyShifts(HvaReader animation, float[] factors)
		{
			for (var i = 0; i < animation.Transforms.Length; i++)
				if (i % MatrixSize is >= FirstShift and < FirstShift + Axes)
					animation.Transforms[i] *= factors[i / MatrixSize % factors.Length];
		}
	}
}
