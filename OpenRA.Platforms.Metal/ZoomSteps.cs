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

namespace OpenRA.Platforms.Metal
{
	/// <summary>
	/// The mouse-wheel steps in a zoom by a scale, which is how a touch screen's pinch and a trackpad's zoom the game's
	/// view: the engine's view zooms by a step at a time.
	/// </summary>
	static class ZoomSteps
	{
		/// <summary>
		/// The whole steps, rounded toward none, in a zoom by <paramref name="scale"/>, where a step's zoom is e to the
		/// <paramref name="zoomStep"/>: up for a scale above 1, down for one below it.
		/// </summary>
		public static int Of(double scale, float zoomStep) => (int)(Math.Log(scale) / zoomStep);
	}
}
