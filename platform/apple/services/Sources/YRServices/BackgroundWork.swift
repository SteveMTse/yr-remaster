#if os(iOS)
import UIKit

/// Time to finish work after the app leaves the screen (yrservices.h). iOS suspends an app soon after it goes
/// to the background, and asking for time lets the game write its save first. When the time runs out, iOS
/// calls the expiration handler, which must give it back, or iOS ends the app.
@MainActor
enum BackgroundWork {
	private static var task = UIBackgroundTaskIdentifier.invalid

	static func begin() {
		guard task == .invalid else {
			return
		}

		task = UIApplication.shared.beginBackgroundTask(withName: "Saving the game") {
			end()
		}
	}

	static func end() {
		guard task != .invalid else {
			return
		}

		UIApplication.shared.endBackgroundTask(task)
		task = .invalid
	}
}
#endif
