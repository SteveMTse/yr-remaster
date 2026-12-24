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

using System.Runtime.InteropServices;

namespace OpenRA.Ios
{
	// What the app needs of iOS, from its own Swift layer
	// (platform/apple/services/Sources/CYRServices/include/yrservices.h), since the host calls no Apple API itself
	// (D-257). Each function runs on the main thread, the game's, but three: the two that wait, PickFolder and Download,
	// which the content installer calls on a thread of its own, and ReadDeviceLoad, which the performance log calls on
	// its own.
	static class Services
	{
		// What the app weighs on the device (yrs_device_load).
		[StructLayout(LayoutKind.Sequential)]
		public struct DeviceLoad
		{
			// Bytes: the app's footprint, which iOS holds against its limit, and what is left to it before iOS ends it.
			public ulong Footprint;
			public ulong Available;

			// 0 nominal, 1 fair, 2 serious, 3 critical; -1 for a state that the services don't know.
			public int ThermalState;

			// 1 while Low Power Mode is on, else 0.
			public int LowPower;
		}

		// 0 on success; else a code that is only logged.
		[DllImport("yrservices", EntryPoint = "yrs_exclude_from_backup")]
		public static extern int ExcludeFromBackup([MarshalAs(UnmanagedType.LPUTF8Str)] string path);

		[DllImport("yrservices", EntryPoint = "yrs_begin_background_work")]
		public static extern void BeginBackgroundWork();

		[DllImport("yrservices", EntryPoint = "yrs_end_background_work")]
		public static extern void EndBackgroundWork();

		// 0 on success; else a code that is only logged.
		[DllImport("yrservices", EntryPoint = "yrs_start_audio_session")]
		public static extern int StartAudioSession();

		// 0 with the folder's path, NUL-ended, in path; 1 when the player cancels; else a code that is only logged.
		[DllImport("yrservices", EntryPoint = "yrs_pick_folder")]
		public static extern int PickFolder([Out] byte[] path, int capacity);

		// 0 once the file's contents are on the device; else a code that is only logged.
		[DllImport("yrservices", EntryPoint = "yrs_download")]
		public static extern int Download([MarshalAs(UnmanagedType.LPUTF8Str)] string path);

		// 0 with load filled; else a code that is only logged, with the footprint 0 and the rest filled.
		[DllImport("yrservices", EntryPoint = "yrs_read_device_load")]
		public static extern int ReadDeviceLoad(out DeviceLoad load);
	}
}
