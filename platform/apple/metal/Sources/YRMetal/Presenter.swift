import Metal
import QuartzCore

#if os(macOS)
import AppKit
#endif

/// What the context needs from the window it presents to (docs/design/metal-renderer.md,
/// "Presentation and pacing"). The game's is `WindowPresenter`; the tests present to a layer
/// in no window, which no presenter of the game's could make visible.
protocol Presenter: AnyObject {
	/// Whether presenting waits for the display's refresh.
	var vsync: Bool { get set }

	/// The size of the drawables the window hands out, in pixels.
	var drawableSize: (width: Int, height: Int) { get }

	/// Whether any of the window can be seen; when not, no frame needs a drawable.
	var isVisible: Bool { get }

	/// The edges of the window's view that the system covers, in points.
	var safeAreaInsets: SafeAreaInsets { get }

	#if os(macOS)
	/// The window whose trackpad gestures the game takes; none while the view is in no window.
	var gestureWindow: NSWindow? { get }
	#endif

	/// The next drawable, or nil when none comes within the layer's timeout.
	func nextDrawable() -> (any CAMetalDrawable)?

	/// A depth texture as large as the window's drawables.
	func depthTexture(width: Int, height: Int) -> (any MTLTexture)?

	/// Ends a frame, which presented a drawable if `visible`.
	func endFrame(visible: Bool)

	/// The shortest time the frame being presented stays on the screen before the next one is shown, or
	/// nil to show each frame as soon as the display can.
	func minimumFrameDuration() -> CFTimeInterval?
}

/// The window pass's depth, as large as the window's drawables and made again when they change
/// size. It lives in tile memory only where the GPU allows it: nothing reads it after the pass.
struct WindowDepth {
	private var texture: (any MTLTexture)?

	mutating func texture(device: any MTLDevice, width: Int, height: Int) -> (any MTLTexture)? {
		if let texture, texture.width == width, texture.height == height {
			return texture
		}

		let descriptor = MTLTextureDescriptor.texture2DDescriptor(
			pixelFormat: .depth32Float, width: width, height: height, mipmapped: false)
		descriptor.usage = .renderTarget
		descriptor.storageMode = device.supportsFamily(.apple7) ? .memoryless : .private
		texture = device.makeTexture(descriptor: descriptor)
		return texture
	}
}
