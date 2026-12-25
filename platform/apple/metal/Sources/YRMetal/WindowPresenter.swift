import Metal
import QuartzCore

#if os(macOS)
import AppKit
#else
import UIKit
#endif

/// The game window's CAMetalLayer, which SDL made: drawables for the window pass, their
/// presentation, and pacing while nobody can see the window (docs/design/metal-renderer.md,
/// "Presentation and pacing"). The view belongs to SDL and is only used on the main thread,
/// which is the game's.
final class WindowPresenter: Presenter {
	#if os(macOS)
	private typealias View = NSView
	#else
	private typealias View = UIView
	#endif

	/// A layer handed out of a main-actor closure. Core Animation layers may be used from any
	/// thread; only the view that owns this one is the main actor's.
	private struct LayerBox: @unchecked Sendable {
		let layer: CAMetalLayer?
	}

	private weak var view: View?
	private let layer: CAMetalLayer
	private let device: any MTLDevice
	private var depth = WindowDepth()
	private var lastFrame = CACurrentMediaTime()
	#if os(iOS)
	private var pacing = Pacing()
	#endif

	/// Whether presenting waits for the display's refresh.
	var vsync = true {
		didSet {
			#if os(macOS)
			layer.displaySyncEnabled = vsync
			#endif
		}
	}

	init(view pointer: UnsafeMutableRawPointer, device: any MTLDevice) throws {
		let view = Unmanaged<View>.fromOpaque(pointer).takeUnretainedValue()
		let box = MainActor.assumeIsolated { LayerBox(layer: view.layer as? CAMetalLayer) }
		guard let layer = box.layer else {
			throw RendererError("the game window's view has no CAMetalLayer")
		}

		layer.device = device
		layer.pixelFormat = .bgra8Unorm
		layer.framebufferOnly = true
		#if os(iOS)
		MainActor.assumeIsolated {
			GameAreaElement.attach(to: view)
		}
		#endif
		self.view = view
		self.layer = layer
		self.device = device
	}

	/// The size of the drawables the layer hands out, in pixels.
	var drawableSize: (width: Int, height: Int) {
		(Int(layer.drawableSize.width), Int(layer.drawableSize.height))
	}

	/// Whether any of the window can be seen; when not, no frame needs a drawable.
	var isVisible: Bool {
		guard let view else {
			return false
		}

		return MainActor.assumeIsolated {
			#if os(macOS)
			view.window?.occlusionState.contains(.visible) ?? false
			#else
			view.window?.windowScene?.activationState == .foregroundActive
			#endif
		}
	}

	/// UIKit's safe area of the view's window, in points (`gameSafeAreaInsets`): what the Dynamic Island, the rounded
	/// corners and the home indicator cover; a Mac's window has none. The window is laid out first, as UIKit works
	/// the safe area out in a layout pass that may not have run yet: the engine asks as its window is made, before
	/// any of its UI is laid out, and then once a frame, as a foldable iPhone's screens have their own (D-286).
	var safeAreaInsets: SafeAreaInsets {
		#if os(macOS)
		return .zero
		#else
		guard let view else {
			return .zero
		}

		return MainActor.assumeIsolated {
			let root: UIView = view.window ?? view
			root.layoutIfNeeded()
			let insets = view.gameSafeAreaInsets
			return SafeAreaInsets(top: Float(insets.top), left: Float(insets.left), bottom: Float(insets.bottom),
				right: Float(insets.right))
		}
		#endif
	}

	#if os(macOS)
	var gestureWindow: NSWindow? {
		guard let view else {
			return nil
		}

		return MainActor.assumeIsolated { view.window }
	}
	#endif

	/// The next drawable, or nil when the layer has none to give within its timeout.
	func nextDrawable() -> (any CAMetalDrawable)? {
		layer.nextDrawable()
	}

	/// A depth texture as large as the window's drawables.
	func depthTexture(width: Int, height: Int) -> (any MTLTexture)? {
		depth.texture(device: device, width: width, height: height)
	}

	/// Ends a frame. While the window can't be seen and vsync is on, waits out the rest of one
	/// refresh, so a hidden game neither spins at full speed nor blocks on drawables that come
	/// late or never.
	func endFrame(visible: Bool) {
		if !visible, vsync {
			let wait = lastFrame + 1 / Double(refreshRate) - CACurrentMediaTime()
			if wait > 0 {
				usleep(useconds_t(wait * 1e6))
			}
		}

		lastFrame = CACurrentMediaTime()
	}

	#if os(iOS)
	/// On iOS, at most 60 frames a second, or 30 to save energy (docs/design/ios-port.md, "Frame pacing").
	/// Low Power Mode and the device's heat can change while the game runs, so they are read again once a
	/// second: often enough to follow them, and not for every frame.
	func minimumFrameDuration() -> CFTimeInterval? {
		let now = CACurrentMediaTime()
		if now - pacing.checkedAt >= 1 {
			let process = ProcessInfo.processInfo
			pacing = Pacing(
				duration: Self.minimumFrameDuration(lowPowerMode: process.isLowPowerModeEnabled, thermalState: process.thermalState),
				checkedAt: now)
		}

		return pacing.duration
	}
	#else
	/// A Mac shows each frame as its display can, as the engine's VSync setting asks.
	func minimumFrameDuration() -> CFTimeInterval? {
		nil
	}
	#endif

	/// The shortest time between two frames on iOS: a sixtieth of a second, or a thirtieth in Low Power Mode or
	/// while the device is so hot that iOS asks apps to do less. The simulation ticks 25 times a second at the
	/// default speed, so frames beyond 60 would only make scrolling smoother, at up to twice the energy.
	static func minimumFrameDuration(lowPowerMode: Bool, thermalState: ProcessInfo.ThermalState) -> CFTimeInterval {
		let savesEnergy = lowPowerMode || thermalState == .serious || thermalState == .critical
		return savesEnergy ? 1.0 / 30 : 1.0 / 60
	}

	private var refreshRate: Int {
		guard let view else {
			return Self.refreshRate(reported: nil)
		}

		let rate = MainActor.assumeIsolated {
			#if os(macOS)
			view.window?.screen?.maximumFramesPerSecond
			#else
			view.window?.screen.maximumFramesPerSecond
			#endif
		}

		return Self.refreshRate(reported: rate)
	}

	/// The rate to pace a hidden game by: the screen's, or 60 Hz when there is no screen or it reports none,
	/// since a rate of 0 would make each hidden frame wait a second or more.
	static func refreshRate(reported: Int?) -> Int {
		guard let reported, reported > 0 else {
			return 60
		}

		return reported
	}
}

#if os(iOS)
/// The frame duration last chosen, and when.
private struct Pacing {
	var duration: CFTimeInterval = 1.0 / 60
	var checkedAt: CFTimeInterval = -.infinity
}
#endif
