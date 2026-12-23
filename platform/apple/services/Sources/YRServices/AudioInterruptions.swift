/// What happened to the app's audio session, as far as OpenAL's output is concerned.
enum AudioSessionEvent: Equatable, Sendable {
	/// Another app's audio took the session over: a call, an alarm, Siri.
	case interruptionBegan
	/// That interruption is over.
	case interruptionEnded
	/// The app comes back from the background. Its output may have stopped while iOS had it suspended, and
	/// iOS no longer says so (the interruption reason `appWasSuspended` is gone since iOS 16), so the output
	/// starts again, though no interruption is going on.
	case returnedFromBackground
	/// The app is active again: in front, with nothing over it.
	case appBecameActive
}

/// Keeps OpenAL's output going across interruptions of the audio session (docs/design/ios-port.md). OpenAL
/// Soft's output stops with an interruption and doesn't start again by itself. So this pauses it as one
/// begins and resumes it, after making the session active again, as soon as it can: when the interruption
/// ends, or when the app becomes active again, since iOS doesn't promise to report every end. The calls it
/// makes are given to it, so that the same logic runs in tests on the Mac.
@MainActor
final class AudioInterruptions {
	private let activateSession: () throws -> Void
	private let pauseOutput: () -> Void
	private let resumeOutput: () -> Void

	/// Whether this has paused the output and not resumed it yet.
	private(set) var isOutputPaused = false

	init(activateSession: @escaping () throws -> Void, pauseOutput: @escaping () -> Void, resumeOutput: @escaping () -> Void) {
		self.activateSession = activateSession
		self.pauseOutput = pauseOutput
		self.resumeOutput = resumeOutput
	}

	func handle(_ event: AudioSessionEvent) {
		switch event {
		case .interruptionBegan:
			pause()
		case .returnedFromBackground:
			// OpenAL resumes only a device that it paused, so a stopped one is paused first.
			pause()
			resume()
		case .interruptionEnded, .appBecameActive:
			resume()
		}
	}

	private func pause() {
		guard !isOutputPaused else {
			return
		}

		pauseOutput()
		isOutputPaused = true
	}

	/// While another app's audio still holds the session, iOS refuses to make it active: the output then
	/// stays paused, and the next chance tries again.
	private func resume() {
		guard isOutputPaused else {
			return
		}

		do {
			try activateSession()
		} catch {
			return
		}

		resumeOutput()
		isOutputPaused = false
	}
}
