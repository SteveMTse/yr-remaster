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
using System.Reflection;
using System.Runtime.InteropServices;

namespace OpenRA.Ios
{
	// The engine's DllImports name its native libraries as the Mac knows them. On iOS each is a framework of that name in
	// the app's Frameworks folder (D-253). Any other name, such as those of the Windows and X11 functions that the engine
	// never calls here, is left to the runtime.
	static class NativeLibraries
	{
		static readonly string[] FrameworkNames = { "SDL2", "soft_oal", "freetype6", "lua51", "yrmetal", "yrservices" };

		// An assembly takes one resolver only; the engine's assemblies set none.
		public static void Install(IEnumerable<Assembly> assemblies)
		{
			foreach (var assembly in assemblies)
				NativeLibrary.SetDllImportResolver(assembly, Resolve);
		}

		static IntPtr Resolve(string libraryName, Assembly assembly, DllImportSearchPath? searchPath)
		{
			if (Array.IndexOf(FrameworkNames, libraryName) < 0)
				return IntPtr.Zero;

			// The app's own folder, where its assemblies are.
			return NativeLibrary.Load(Path.Combine(AppContext.BaseDirectory, "Frameworks", libraryName + ".framework", libraryName));
		}
	}
}
