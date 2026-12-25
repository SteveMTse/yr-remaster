import Metal
import QuartzCore
import Testing

#if os(macOS)
import AppKit
#endif

@testable import YRMetal

/// A window for the context's window passes: a layer in no window, always visible, whose last drawable can be read
/// back once presented. The game's presenter can't serve here, because no window of a test is ever visible.
final class OffscreenPresenter: Presenter {
	var vsync = true
	var isVisible = true
	/// What the tests have UIKit report as the safe area.
	var safeAreaInsets = SafeAreaInsets.zero
	#if os(macOS)
	/// A layer in no window has no trackpad gestures.
	let gestureWindow: NSWindow? = nil
	#endif

	/// How many drawables the context took, one per frame that drew or cleared the window.
	private(set) var drawablesTaken = 0

	/// Whether each frame the context ended presented a drawable, oldest first.
	private(set) var framesEnded: [Bool] = []

	private let layer = CAMetalLayer()
	private let device: any MTLDevice
	private let queue: any MTLCommandQueue
	private var lastDrawable: (any CAMetalDrawable)?
	private var depth = WindowDepth()

	init(device: any MTLDevice, width: Int, height: Int) throws {
		self.device = device
		queue = try #require(device.makeCommandQueue())
		layer.device = device
		layer.pixelFormat = .bgra8Unorm
		// Reading a drawable back takes a blit, which a framebuffer-only drawable refuses.
		layer.framebufferOnly = false
		layer.drawableSize = CGSize(width: width, height: height)
	}

	var drawableSize: (width: Int, height: Int) {
		(Int(layer.drawableSize.width), Int(layer.drawableSize.height))
	}

	func nextDrawable() -> (any CAMetalDrawable)? {
		lastDrawable = layer.nextDrawable()
		if lastDrawable != nil {
			drawablesTaken += 1
		}

		return lastDrawable
	}

	/// The game's own kind of depth, so that the window passes run under validation as they do in the game.
	func depthTexture(width: Int, height: Int) -> (any MTLTexture)? {
		depth.texture(device: device, width: width, height: height)
	}

	func endFrame(visible: Bool) {
		framesEnded.append(visible)
	}

	/// Each frame is presented at once, as on a Mac.
	func minimumFrameDuration() -> CFTimeInterval? {
		nil
	}

	/// The last drawable's pixels as rows of `[R, G, B, A]`, top row first as the window shows them. The context's
	/// work must have completed first: this reads on a queue of its own, which nothing orders after the context's.
	func lastDrawablePixels() throws -> [[[UInt8]]] {
		let texture = try #require(lastDrawable?.texture)
		let bytesPerRow = texture.width * 4
		let staging = try #require(device.makeBuffer(length: bytesPerRow * texture.height, options: .storageModeShared))
		let buffer = try #require(queue.makeCommandBuffer())
		let blit = try #require(buffer.makeBlitCommandEncoder())
		blit.copy(from: texture, sourceSlice: 0, sourceLevel: 0, sourceOrigin: MTLOrigin(x: 0, y: 0, z: 0),
			sourceSize: MTLSize(width: texture.width, height: texture.height, depth: 1), to: staging,
			destinationOffset: 0, destinationBytesPerRow: bytesPerRow, destinationBytesPerImage: staging.length)
		blit.endEncoding()
		buffer.commit()
		buffer.waitUntilCompleted()

		let bytes = UnsafeRawBufferPointer(start: staging.contents(), count: staging.length)
		return (0..<texture.height).map { row in
			(0..<texture.width).map { column in
				let pixel = row * bytesPerRow + column * 4
				return [bytes[pixel + 2], bytes[pixel + 1], bytes[pixel], bytes[pixel + 3]]
			}
		}
	}
}
