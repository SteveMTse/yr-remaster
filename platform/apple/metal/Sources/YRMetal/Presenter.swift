import Metal
import QuartzCore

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

	/// The next drawable, or nil when none comes within the layer's timeout.
	func nextDrawable() -> (any CAMetalDrawable)?

	/// A depth texture as large as the window's drawables.
	func depthTexture(width: Int, height: Int) -> (any MTLTexture)?

	/// Ends a frame, which presented a drawable if `visible`.
	func endFrame(visible: Bool)
}
