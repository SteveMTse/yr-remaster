import CYRMetal
import Testing

#if os(macOS)
import AppKit
import CoreGraphics
#endif

@testable import YRMetal

// A trackpad's gestures, from the events AppKit gives to the queue the engine takes them from
// (docs/design/trackpad.md).

/// A scroll gesture whose distance tells it apart from the others.
private func scroll(_ deltaY: Float) -> yrm_gesture {
	yrm_gesture(kind: Int32(YRM_GESTURE_SCROLL), phase: 0, momentum_phase: 0, delta_x: 0, delta_y: deltaY,
		magnification: 0)
}

/// Takes `capacity` gestures from `queue`, through a buffer whose unwritten entries are pinches.
private func take(_ capacity: Int, from queue: inout GestureQueue) -> (taken: Int, distances: [Float]) {
	var buffer = [yrm_gesture](repeating: yrm_gesture(kind: Int32(YRM_GESTURE_MAGNIFY), phase: 0,
		momentum_phase: 0, delta_x: 0, delta_y: 0, magnification: 0), count: max(capacity, 1))
	let taken = buffer.withUnsafeMutableBufferPointer { queue.take(into: $0.baseAddress!, capacity: capacity) }
	return (taken, buffer.prefix(taken).map(\.delta_y))
}

/// The engine takes a frame's gestures in the order they came, as many as its buffer holds, and the rest next time.
@Test func theQueueHandsOverTheOldestFirstAndKeepsTheRest() {
	var queue = GestureQueue()
	for distance: Float in [1, 2, 3] {
		queue.append(scroll(distance))
	}

	let first = take(2, from: &queue)
	#expect(first.taken == 2 && first.distances == [1, 2])
	let rest = take(5, from: &queue)
	#expect(rest.taken == 1 && rest.distances == [3])
	#expect(take(5, from: &queue).taken == 0)
}

/// A buffer of no room takes nothing and loses nothing.
@Test func aTakeWithoutRoomLeavesTheQueueAlone() {
	var queue = GestureQueue()
	queue.append(scroll(1))
	#expect(take(0, from: &queue).taken == 0)
	#expect(take(-1, from: &queue).taken == 0)
	#expect(queue.count == 1)
}

/// A game that takes none for long keeps the newest, so that the gestures it finds still end as the fingers did.
@Test func aFullQueueKeepsTheNewest() {
	var queue = GestureQueue()
	for distance in 0...GestureQueue.capacity {
		queue.append(scroll(Float(distance)))
	}

	#expect(queue.count == GestureQueue.capacity)
	let taken = take(GestureQueue.capacity, from: &queue)
	#expect(taken.distances.first == 1 && taken.distances.last == Float(GestureQueue.capacity))
}

#if os(macOS)
/// A scroll event as a trackpad's: `units` pixel gives a distance, line a mouse wheel's steps. The phases are Core
/// Graphics' values, which AppKit turns into its own. The first event made sets up HIToolbox's tables, which are not
/// safe to set up from two threads, so events are made on the main thread alone.
@MainActor
private func scrollEvent(_ units: CGScrollEventUnit, x: Int32, y: Int32, phase: Int64 = 0, momentum: Int64 = 0)
	throws -> NSEvent {
	let made = CGEvent(scrollWheelEvent2Source: nil, units: units, wheelCount: 2, wheel1: y, wheel2: x, wheel3: 0)
	let cgEvent = try #require(made)
	cgEvent.setIntegerValueField(.scrollWheelEventScrollPhase, value: phase)
	cgEvent.setIntegerValueField(.scrollWheelEventMomentumPhase, value: momentum)
	return try #require(NSEvent(cgEvent: cgEvent))
}

/// Takes the monitor's gestures, two at most, and returns their distances down the window.
private func distances(takenFrom monitor: PointerGestureMonitor) -> [Float] {
	var buffer = [scroll(0), scroll(0)]
	let taken = buffer.withUnsafeMutableBufferPointer { monitor.take(into: $0.baseAddress!, capacity: 2) }
	return buffer.prefix(taken).map(\.delta_y)
}

/// A window that is never shown, for the monitor to watch.
@MainActor
private func hiddenWindow() -> NSWindow {
	NSWindow(contentRect: NSRect(x: 0, y: 0, width: 64, height: 64), styleMask: .borderless, backing: .buffered,
		defer: true)
}

/// A trackpad's scroll is taken with its distance and its phase, which tell the engine where a gesture starts.
@Test @MainActor func aTrackpadScrollIsTakenWithItsDistanceAndPhase() throws {
	let event = try scrollEvent(.pixel, x: -3, y: 5, phase: 2)
	let gesture = try #require(yrm_gesture(event))
	#expect(gesture.kind == Int32(YRM_GESTURE_SCROLL))
	#expect(gesture.delta_x == -3 && gesture.delta_y == 5)
	#expect(gesture.phase == Int32(NSEvent.Phase.changed.rawValue))
	#expect(gesture.momentum_phase == 0)
}

/// The glide after the fingers leave has a momentum phase and no phase of its own.
@Test @MainActor func aGlideIsTakenWithItsMomentumPhase() throws {
	let event = try scrollEvent(.pixel, x: 0, y: 2, momentum: 2)
	let gesture = try #require(yrm_gesture(event))
	#expect(gesture.phase == 0)
	#expect(gesture.momentum_phase == Int32(NSEvent.Phase.changed.rawValue))
}

/// A trackpad's gesture in the game's window goes no further than the monitor, so that SDL can't zoom the view by it
/// while the engine moves the view by it; one in another window, and a mouse wheel's step, go on to SDL.
@Test @MainActor func aGestureInTheGameWindowGoesNoFurther() throws {
	let window = hiddenWindow()
	let other = hiddenWindow()
	var windowOfEvent = window
	let monitor = PointerGestureMonitor(window: window) { _ in windowOfEvent }
	let handle = PointerGestureMonitor.handler(of: monitor)
	let swipe = try scrollEvent(.pixel, x: 0, y: 6, phase: 2)
	let wheel = try scrollEvent(.line, x: 0, y: 1)
	let elsewhere = try scrollEvent(.pixel, x: 0, y: 9, phase: 2)
	#expect(handle(swipe) == nil)
	#expect(handle(wheel) === wheel)
	windowOfEvent = other
	#expect(handle(elsewhere) === elsewhere)
	#expect(distances(takenFrom: monitor) == [6])
}

/// AppKit hands the monitor each event that it sends on, as SDL's pump has it send every event.
@Test @MainActor func appKitHandsTheMonitorTheEventsItSends() throws {
	let window = hiddenWindow()
	let monitor = PointerGestureMonitor(window: window) { _ in window }
	let swipe = try scrollEvent(.pixel, x: 0, y: 4, phase: 2)
	NSApplication.shared.sendEvent(swipe)
	#expect(distances(takenFrom: monitor) == [4])
}

/// What a process of its own tells its test of a swipe's and its glide's scrolls (`glideOutcome()`).
private enum GlideOutcome {
	/// Every scroll of the swipe and of its glide reached the monitor.
	static let reached: CInt = 0
	/// The swipe's scrolls reached it, and none of the glide's.
	static let dropped: CInt = 3
	/// Anything else: the scrolls weren't posted or taken as the test means them to be.
	static let unexpected: CInt = 4
}

/// Posts a swipe and its glide, three scrolls each, into the app's queue, takes them out as SDL's pump does, for two
/// seconds at most, and says which reached a monitor of the game's window. AppKit reads the glide's default once in a
/// process, as the first scroll comes, so only a process of its own, an exit test's, can call this.
@MainActor
private func glideOutcome() -> CInt {
	let app = NSApplication.shared
	let window = hiddenWindow()
	let monitor = PointerGestureMonitor(window: window) { _ in window }
	let phases: [(scroll: Int64, momentum: Int64)] = [(1, 0), (2, 0), (4, 0), (0, 1), (0, 2), (0, 3)]
	for phase in phases {
		guard let event = try? scrollEvent(.pixel, x: 0, y: 4, phase: phase.scroll, momentum: phase.momentum) else {
			return GlideOutcome.unexpected
		}

		app.postEvent(event, atStart: false)
	}

	let deadline = Date(timeIntervalSinceNow: 2)
	while Date() < deadline,
		let event = app.nextEvent(matching: .any, until: Date(timeIntervalSinceNow: 0.2), inMode: .default,
			dequeue: true) {
		app.sendEvent(event)
	}

	var buffer = Array(repeating: scroll(0), count: phases.count + 1)
	let taken = buffer.withUnsafeMutableBufferPointer { monitor.take(into: $0.baseAddress!, capacity: $0.count) }
	let glides = buffer.prefix(taken).filter { $0.momentum_phase != 0 }.count
	switch (taken - glides, glides) {
	case (3, 3):
		return GlideOutcome.reached
	case (3, 0):
		return GlideOutcome.dropped
	default:
		return GlideOutcome.unexpected
	}
}

/// SDL 2 registers the glide's default off as it starts, and AppKit then drops a glide's scrolls before any monitor
/// sees them, so that the game's view stopped where the fingers left it.
@Test func aGlideIsDroppedOnceSDLTurnsItOff() async {
	await #expect(processExitsWith: .exitCode(GlideOutcome.dropped)) {
		exit(await MainActor.run {
			UserDefaults.standard.register(defaults: [TrackpadGlide.defaultName: false])
			// A default above the registration domain, such as a global one, would hide what SDL's does.
			guard !UserDefaults.standard.bool(forKey: TrackpadGlide.defaultName) else {
				return GlideOutcome.unexpected
			}

			return glideOutcome()
		})
	}
}

/// Turning the glide on brings its scrolls back to the monitor, whether SDL registers its default before or after.
@Test func turningTheGlideOnBringsItBackWhicheverComesFirst() async {
	await #expect(processExitsWith: .exitCode(GlideOutcome.reached)) {
		exit(await MainActor.run {
			UserDefaults.standard.register(defaults: [TrackpadGlide.defaultName: false])
			yrm_allow_trackpad_glides()
			return glideOutcome()
		})
	}
	await #expect(processExitsWith: .exitCode(GlideOutcome.reached)) {
		exit(await MainActor.run {
			yrm_allow_trackpad_glides()
			UserDefaults.standard.register(defaults: [TrackpadGlide.defaultName: false])
			return glideOutcome()
		})
	}
}

/// Turning the glide on keeps what the argument domain held, such as the process's launch arguments.
@Test func turningTheGlideOnKeepsTheArguments() async {
	await #expect(processExitsWith: .success) {
		let defaults = UserDefaults.standard
		var arguments = defaults.volatileDomain(forName: UserDefaults.argumentDomain)
		arguments["YRMetalTestsArgument"] = "kept"
		defaults.setVolatileDomain(arguments, forName: UserDefaults.argumentDomain)
		yrm_allow_trackpad_glides()
		exit(defaults.string(forKey: "YRMetalTestsArgument") == "kept" ? EXIT_SUCCESS : EXIT_FAILURE)
	}
}

/// A smooth-scrolling mouse wheel gives a distance without a phase, which no trackpad does; it goes on to SDL, which
/// gives the engine its steps, as any mouse wheel's.
@Test @MainActor func aSmoothMouseWheelGoesOnToSDL() throws {
	let smooth = try scrollEvent(.pixel, x: 0, y: 3)
	#expect(smooth.hasPreciseScrollingDeltas)
	#expect(yrm_gesture(smooth) == nil)
}

/// A mouse wheel's steps go on to SDL, which hands them to the engine as steps, as before.
@Test @MainActor func aMouseWheelStepGoesOnToSDL() throws {
	let wheel = try scrollEvent(.line, x: 0, y: 1)
	#expect(yrm_gesture(wheel) == nil)
	let key = try #require(NSEvent.keyEvent(with: .keyDown, location: .zero, modifierFlags: [], timestamp: 0,
		windowNumber: 0, context: nil, characters: "a", charactersIgnoringModifiers: "a", isARepeat: false,
		keyCode: 0))
	#expect(yrm_gesture(key) == nil)
}
#endif

/// A context without a window has no gestures to watch, and taking from it gives none and reports nothing.
@Test func aWindowlessContextWatchesNoGestures() throws {
	try withContext { context in
		var gesture = scroll(7)
		#expect(!yrm_window_watch_gestures(context))
		#expect(yrm_window_take_gestures(context, &gesture, 1) == 0)
		#expect(yrm_window_take_gestures(context, nil, 1) == 0)
		#expect(gesture.delta_y == 7)
		#expect(nextMessage(context) == nil)
	}
}
