import CYRServices
import Foundation

// The C API, declared and documented in yrservices.h. `@c @implementation` makes the compiler check each
// function's signature against its declaration there. The host calls them on the app's main thread, the
// game's, which is what lets them assume they run on the main actor: all but yrs_pick_folder and
// yrs_download, which wait, and which the content installer calls on a thread of its own, and
// yrs_read_device_load, which the performance log calls on its own.

@c @implementation public func yrs_exclude_from_backup(_ path: UnsafePointer<CChar>?) -> Int32 {
	guard let path else {
		return -1
	}

	do {
		try Backups.exclude(String(cString: path))
		return 0
	} catch {
		return code(of: error)
	}
}

@c @implementation public func yrs_begin_background_work() {
	#if os(iOS)
	MainActor.assumeIsolated {
		BackgroundWork.begin()
	}
	#endif
}

@c @implementation public func yrs_end_background_work() {
	#if os(iOS)
	MainActor.assumeIsolated {
		BackgroundWork.end()
	}
	#endif
}

@c @implementation public func yrs_start_audio_session() -> Int32 {
	#if os(iOS)
	do {
		try MainActor.assumeIsolated {
			try AudioSession.shared.start()
		}

		return 0
	} catch {
		return code(of: error)
	}
	#else
	return 0
	#endif
}

@c @implementation public func yrs_pick_folder(_ path: UnsafeMutablePointer<CChar>?, _ capacity: Int32) -> Int32 {
	guard let path, capacity > 0 else {
		return PickCode.noBuffer.rawValue
	}

	guard !Thread.isMainThread else {
		return PickCode.mainThread.rawValue
	}

	#if os(iOS)
	switch FolderPicker.waitForChoice() {
	case .folder(let folder):
		return Folders.write(folder, to: path, capacity: capacity).rawValue
	case .none(let code):
		return code.rawValue
	}
	#else
	return PickCode.cancelled.rawValue
	#endif
}

@c @implementation public func yrs_download(_ path: UnsafePointer<CChar>?) -> Int32 {
	guard let path else {
		return -1
	}

	guard !Thread.isMainThread else {
		return -2
	}

	do {
		try Folders.download(String(cString: path))
		return 0
	} catch {
		return code(of: error)
	}
}

@c @implementation public func yrs_read_device_load(_ load: UnsafeMutablePointer<yrs_device_load>?) -> Int32 {
	guard let load else {
		return -1
	}

	let (now, result) = DeviceLoad.now()
	load.pointee = yrs_device_load(
		footprint: now.footprint, available: now.available, thermal_state: now.thermalState,
		low_power: now.lowPower ? 1 : 0)
	return result
}

/// An error's code for C, never the 0 that means success: the host only logs it, with the call that failed.
private func code(of error: any Error) -> Int32 {
	let code = Int32(truncatingIfNeeded: (error as NSError).code)
	return code == 0 ? 1 : code
}
