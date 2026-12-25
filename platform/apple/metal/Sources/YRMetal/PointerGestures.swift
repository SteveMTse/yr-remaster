import CYRMetal

#if os(macOS)
import AppKit
#endif

/// The trackpad's gestures that wait for the engine to take them, oldest first (docs/design/trackpad.md). A game
/// that takes none for a while, as while it loads a map, keeps the newest `capacity`: it then misses how a gesture
/// started, not how it ends.
struct GestureQueue {
	static let capacity = 1024

	private var gestures: [yrm_gesture] = []

	var count: Int { gestures.count }

	mutating func append(_ gesture: yrm_gesture) {
		if gestures.count == Self.capacity {
			gestures.removeFirst()
		}

		gestures.append(gesture)
	}

	/// Copies the oldest gestures, `capacity` at most, into `buffer`, forgets them, and returns how many it copied.
	mutating func take(into buffer: UnsafeMutablePointer<yrm_gesture>, capacity: Int) -> Int {
		let taken = min(max(capacity, 0), gestures.count)
		for index in 0..<taken {
			buffer[index] = gestures[index]
		}

		gestures.removeFirst(taken)
		return taken
	}
}

#if os(macOS)
extension yrm_gesture {
	/// The gesture that `event` makes, or nil for an event that goes on to SDL: a mouse wheel's step, which AppKit
	/// gives as lines, not as a distance, and a smooth-scrolling wheel's distance, which comes without the phases
	/// that a trackpad's or a Magic Mouse's scroll has, so that every mouse wheel still zooms.
	init?(_ event: NSEvent) {
		switch event.type {
		case .scrollWheel where event.hasPreciseScrollingDeltas && (event.phase != [] || event.momentumPhase != []):
			self.init(
				kind: Int32(YRM_GESTURE_SCROLL), phase: Int32(event.phase.rawValue),
				momentum_phase: Int32(event.momentumPhase.rawValue), delta_x: Float(event.scrollingDeltaX),
				delta_y: Float(event.scrollingDeltaY), magnification: 0)
		case .magnify:
			self.init(
				kind: Int32(YRM_GESTURE_MAGNIFY), phase: Int32(event.phase.rawValue), momentum_phase: 0, delta_x: 0,
				delta_y: 0, magnification: Float(event.magnification))
		default:
			return nil
		}
	}
}

/// Stops a trackpad's scrolls and pinches in the game's window as AppKit dispatches them, before SDL sees them, and
/// keeps them for the engine. SDL 2 hands a trackpad's scroll on as mouse-wheel steps, which the game's view zooms by
/// instead of moving, and drops a pinch. Used on the main thread only, the game's, where AppKit calls the monitor as
/// SDL takes the window's events.
final class PointerGestureMonitor {
	private weak var window: NSWindow?
	private let windowOf: (NSEvent) -> NSWindow?
	private var monitor: Any?
	private var queue = GestureQueue()

	/// `windowOf` says which window an event is in: AppKit's answer, but in tests, as AppKit makes no scroll event in
	/// a window but the window server's.
	init(window: NSWindow, windowOf: @escaping (NSEvent) -> NSWindow? = { $0.window }) {
		self.window = window
		self.windowOf = windowOf
		monitor = NSEvent.addLocalMonitorForEvents(matching: [.scrollWheel, .magnify], handler: Self.handler(of: self))
	}

	/// What AppKit calls with each scroll and pinch as it sends them on (`NSApplication.sendEvent`, which SDL's pump
	/// calls): nil for a gesture that `monitor` keeps, so that nothing else sees it, else the event.
	static func handler(of monitor: PointerGestureMonitor) -> (NSEvent) -> NSEvent? {
		// Not `monitor?.keep(event) ?? event`: optional chaining flattens the nil of a kept gesture into the event.
		return { [weak monitor] event in
			guard let monitor else {
				return event
			}

			return monitor.keep(event)
		}
	}

	deinit {
		if let monitor {
			NSEvent.removeMonitor(monitor)
		}
	}

	/// Copies the oldest gestures, `capacity` at most, into `buffer`, forgets them, and returns how many it copied.
	func take(into buffer: UnsafeMutablePointer<yrm_gesture>, capacity: Int) -> Int {
		queue.take(into: buffer, capacity: capacity)
	}

	/// Keeps the gesture that `event` makes in the game's window and returns nil, so that SDL never sees it; returns
	/// any other event, which goes on.
	private func keep(_ event: NSEvent) -> NSEvent? {
		guard let window, windowOf(event) === window, let gesture = yrm_gesture(event) else {
			return event
		}

		queue.append(gesture)
		return nil
	}
}

/// A trackpad's glide: the scrolls that go on after the fingers leave it.
enum TrackpadGlide {
	/// The user default by which an app tells AppKit that it takes a glide's scrolls.
	static let defaultName = "AppleMomentumScrollSupported"

	/// Lets a glide's scrolls reach the app. SDL 2 registers `defaultName` off as it starts, and AppKit then drops a
	/// glide's scrolls as the app takes them from its queue, before any monitor sees them. AppKit reads the default
	/// once, as the app's first scroll comes, which may be while SDL makes the window, before there is a monitor. Set
	/// in the argument domain, which comes before the registration domain and is never written to disk, the default
	/// holds whether SDL registers its own before or after.
	static func allow() {
		var arguments = UserDefaults.standard.volatileDomain(forName: UserDefaults.argumentDomain)
		arguments[defaultName] = true
		UserDefaults.standard.setVolatileDomain(arguments, forName: UserDefaults.argumentDomain)
	}
}
#endif
