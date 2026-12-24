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
	// What the app needs of iOS, from its own Swift layer (platform/apple/services/Sources/CYRServices/include/yrservices.h),
	// since the host calls no Apple API itself (D-257). Each function runs on the main thread, the game's, but for the two
	// that wait, PickFolder and Download, which the content installer calls on a thread of its own.
	static class Services
	{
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
	}
}
