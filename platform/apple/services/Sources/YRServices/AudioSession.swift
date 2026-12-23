#if os(iOS)
import AVFAudio
import CYRServices
import UIKit

/// The app's audio session: its category, and OpenAL's output across interruptions (yrservices.h).
@MainActor
final class AudioSession {
	static let shared = AudioSession()

	/// The state machine that keeps OpenAL's output going across interruptions.
	private let interruptions: AudioInterruptions

	/// The observers that start() installed, so that a second call installs none.
	private var observers: [any NSObjectProtocol] = []

	private init() {
		interruptions = AudioInterruptions(
			activateSession: { try AVAudioSession.sharedInstance().setActive(true) },
			pauseOutput: {
				if let device = Self.currentOpenALDevice() {
					alcDevicePauseSOFT(device)
				}
			},
			resumeOutput: {
				if let device = Self.currentOpenALDevice() {
					alcDeviceResumeSOFT(device)
				}
			}
		)
	}

	/// The device of OpenAL's current context, which the engine made, or nil before the engine has made one.
	/// OpenAL Soft pauses and resumes a device, not a context.
	private static func currentOpenALDevice() -> OpaquePointer? {
		guard let context = alcGetCurrentContext() else {
			return nil
		}

		return alcGetContextsDevice(context)
	}

	/// Sets the category, soloAmbient, and makes the session active. The observers come first, and only once, so
	/// that interruptions are handled even when the session refuses either.
	func start() throws {
		let session = AVAudioSession.sharedInstance()
		if observers.isEmpty {
			// With queue .main, the closures run on the main thread, the game's, which is what lets them assume the
			// main actor.
			let center = NotificationCenter.default
			observers.append(center.addObserver(forName: AVAudioSession.interruptionNotification, object: session, queue: .main) {
				[weak self] notification in
				guard let event = AudioSession.event(forInterruption: notification.userInfo) else {
					return
				}

				MainActor.assumeIsolated {
					self?.interruptions.handle(event)
				}
			})

			observers.append(center.addObserver(forName: UIApplication.willEnterForegroundNotification, object: nil, queue: .main) {
				[weak self] _ in
				MainActor.assumeIsolated {
					self?.interruptions.handle(.returnedFromBackground)
				}
			})

			observers.append(center.addObserver(forName: UIApplication.didBecomeActiveNotification, object: nil, queue: .main) {
				[weak self] _ in
				MainActor.assumeIsolated {
					self?.interruptions.handle(.appBecameActive)
				}
			})
		}

		try session.setCategory(.soloAmbient)
		try session.setActive(true)
	}

	/// What an interruption's notification means for OpenAL's output.
	nonisolated static func event(forInterruption userInfo: [AnyHashable: Any]?) -> AudioSessionEvent? {
		guard let typeValue = userInfo?[AVAudioSessionInterruptionTypeKey] as? UInt,
			let type = AVAudioSession.InterruptionType(rawValue: typeValue)
		else {
			return nil
		}

		switch type {
		case .began:
			return .interruptionBegan
		case .ended:
			return .interruptionEnded
		@unknown default:
			return nil
		}
	}
}
#endif
