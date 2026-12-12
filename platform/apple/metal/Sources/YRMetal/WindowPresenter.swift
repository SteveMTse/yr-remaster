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
final class WindowPresenter {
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
	/// The window pass's depth, in tile memory only where the GPU allows it: nothing reads it
	/// after the pass.
	private var depth: (any MTLTexture)?
	private var lastFrame = CACurrentMediaTime()

	/// The shortest time between two presented frames; 0 for none.
	var frameInterval = 0.0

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

	/// The next drawable, or nil when the layer has none to give within its timeout.
	func nextDrawable() -> (any CAMetalDrawable)? {
		layer.nextDrawable()
	}

	/// A depth texture as large as the window's drawables.
	func depthTexture(width: Int, height: Int) -> (any MTLTexture)? {
		if let depth, depth.width == width, depth.height == height {
			return depth
		}

		let descriptor = MTLTextureDescriptor.texture2DDescriptor(
			pixelFormat: .depth32Float, width: width, height: height, mipmapped: false)
		descriptor.usage = .renderTarget
		descriptor.storageMode = device.supportsFamily(.apple7) ? .memoryless : .private
		depth = device.makeTexture(descriptor: descriptor)
		return depth
	}

	/// Presents `drawable` once `buffer` is done with it, no sooner than `frameInterval`
	/// after the previous frame, so a capped frame rate shows evenly on any refresh rate.
	func present(_ drawable: any CAMetalDrawable, with buffer: any MTLCommandBuffer) {
		if frameInterval > 0 {
			buffer.present(drawable, afterMinimumDuration: frameInterval)
		} else {
			buffer.present(drawable)
		}
	}

	/// Ends a frame. While the window can't be seen and frames are paced, waits out the rest
	/// of one refresh (or of `frameInterval`), so a hidden game neither spins at full speed nor
	/// blocks on drawables that come late or never.
	func endFrame(visible: Bool) {
		if !visible, vsync || frameInterval > 0 {
			let interval = max(frameInterval, 1 / Double(refreshRate))
			let wait = lastFrame + interval - CACurrentMediaTime()
			if wait > 0 {
				usleep(useconds_t(wait * 1e6))
			}
		}

		lastFrame = CACurrentMediaTime()
	}

	private var refreshRate: Int {
		guard let view else {
			return 60
		}

		let rate = MainActor.assumeIsolated {
			#if os(macOS)
			view.window?.screen?.maximumFramesPerSecond
			#else
			view.window?.screen.maximumFramesPerSecond
			#endif
		}

		return max(rate ?? 60, 1)
	}
}
