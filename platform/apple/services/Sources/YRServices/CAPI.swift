import CYRServices
import Foundation

// The C API, declared and documented in yrservices.h. `@c @implementation` makes the compiler check each
// function's signature against its declaration there. The host calls them on the app's main thread, the
// game's, which is what lets them assume they run on the main actor.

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

/// An error's code for C, never the 0 that means success: the host only logs it, with the call that failed.
private func code(of error: any Error) -> Int32 {
	let code = Int32(truncatingIfNeeded: (error as NSError).code)
	return code == 0 ? 1 : code
}
