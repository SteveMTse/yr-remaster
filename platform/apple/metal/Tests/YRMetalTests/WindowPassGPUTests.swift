import Metal
import Testing

@testable import YRMetal

/// The window's passes, drawn into an offscreen window's drawables and read back after they were presented.
struct WindowPassGPUTests {
	private static let blackPixel: [UInt8] = [0, 0, 0, 255]
	private static let bluePixel: [UInt8] = [0, 0, 255, 255]
	private static let redPixel: [UInt8] = [255, 0, 0, 255]

	/// `count` rows of the tests' 4×4 window, all `pixel`.
	private static func rows(_ pixel: [UInt8], count: Int) -> [[[UInt8]]] {
		Array(repeating: Array(repeating: pixel, count: 4), count: count)
	}

	/// A 4×4 window split into a top half and a bottom half of two colours, as `lastDrawablePixels()` returns them.
	private static func topAndBottomHalves(top: [UInt8], bottom: [UInt8]) -> [[[UInt8]]] {
		Self.rows(top, count: 2) + Self.rows(bottom, count: 2)
	}

	/// A 4×4 window split into a left half and a right half of two colours.
	private static func leftAndRightHalves(left: [UInt8], right: [UInt8]) -> [[[UInt8]]] {
		(0..<4).map { _ in [left, left, right, right] }
	}

	/// OpenGL clears the window when asked, whatever is bound when the frame is presented, so a window clear still
	/// pending when a framebuffer was bound must be presented all the same.
	@Test func aWindowClearPendingWhenAFramebufferIsBoundIsPresented() throws {
		let rig = try GPURig(window: (width: 4, height: 4))
		let window = try #require(rig.window)
		rig.context.clear(color: true, depth: true)
		_ = try rig.framebuffer(width: 2, height: 2)
		try rig.fill(GPURig.quad(left: -1, bottom: -1, right: 1, top: 1, color: SIMD4(0, 0, 1, 1)))

		rig.context.present()
		try rig.waitForGPU()

		#expect(window.drawablesTaken == 1)
		#expect(window.framesEnded == [true])
		#expect(try window.lastDrawablePixels() == Self.rows(Self.blackPixel, count: 4))
		#expect(rig.context.nextMessage() == nil)
	}

	/// The engine ends every frame with its UI drawn into the window, so a quad's clip space y must reach the top of
	/// the window rather than being flipped on the way out.
	@Test func aQuadAtTheTopOfClipSpaceLandsAtTheTopOfTheWindow() throws {
		let rig = try GPURig(window: (width: 4, height: 4))
		let window = try #require(rig.window)
		try rig.fill(GPURig.quad(left: -1, bottom: 0, right: 1, top: 1, color: SIMD4(0, 0, 1, 1)))

		rig.context.present()
		try rig.waitForGPU()

		let expected = Self.topAndBottomHalves(top: Self.bluePixel, bottom: Self.blackPixel)
		#expect(try window.lastDrawablePixels() == expected)
		#expect(rig.context.nextMessage() == nil)
	}

	/// The scissor clips the game's UI and its cursor to a rectangle taken in OpenGL's window coordinates, whose rows
	/// count from the bottom of the window.
	@Test func aScissorCountsTheWindowsRowsFromTheBottom() throws {
		let rig = try GPURig(window: (width: 4, height: 4))
		let window = try #require(rig.window)
		try rig.fill(GPURig.quad(left: -1, bottom: -1, right: 1, top: 1, color: SIMD4(0, 0, 1, 1)))
		rig.context.setScissor(x: 0, y: 0, width: 4, height: 2)
		rig.context.clear(color: true, depth: true)

		rig.context.present()
		try rig.waitForGPU()

		let expected = Self.topAndBottomHalves(top: Self.bluePixel, bottom: Self.blackPixel)
		#expect(try window.lastDrawablePixels() == expected)
		#expect(rig.context.nextMessage() == nil)
	}

	/// A drawable's old texels are undefined in OpenGL terms and the layer hands out its three drawables in turn, so
	/// every frame's first window pass must start from opaque black instead of what was drawn three frames earlier.
	@Test func eachFramesFirstWindowPassStartsFromBlack() throws {
		let rig = try GPURig(window: (width: 4, height: 4))
		let window = try #require(rig.window)

		// Frame 1 fills the window blue, so a reused drawable would show blue on the right if the pass loaded it.
		try rig.fill(GPURig.quad(left: -1, bottom: -1, right: 1, top: 1, color: SIMD4(0, 0, 1, 1)))
		rig.context.present()
		try rig.waitForGPU()

		let expected = Self.leftAndRightHalves(left: Self.redPixel, right: Self.blackPixel)
		for _ in 0..<5 {
			try rig.fill(GPURig.quad(left: -1, bottom: -1, right: 0, top: 1, color: SIMD4(1, 0, 0, 1)))
			rig.context.present()
			try rig.waitForGPU()

			#expect(try window.lastDrawablePixels() == expected)
		}

		#expect(rig.context.nextMessage() == nil)
	}

	/// The drawable is taken only for a pass on the window, so a frame that draws only into framebuffers neither waits
	/// for one nor presents one.
	@Test func aFrameThatLeavesTheWindowAlonePresentsNothing() throws {
		let rig = try GPURig(window: (width: 2, height: 2))
		let window = try #require(rig.window)
		_ = try rig.framebuffer(width: 2, height: 2)
		try rig.fill(GPURig.quad(left: -1, bottom: -1, right: 1, top: 1, color: SIMD4(0, 0, 1, 1)))

		rig.context.present()
		try rig.waitForGPU()

		#expect(window.drawablesTaken == 0)
		#expect(window.framesEnded == [false])
		#expect(rig.context.nextMessage() == nil)
	}

	/// A hidden game must neither block on drawables nor present them.
	@Test func aHiddenWindowTakesNoDrawable() throws {
		let rig = try GPURig(window: (width: 4, height: 4))
		let window = try #require(rig.window)
		window.isVisible = false
		try rig.fill(GPURig.quad(left: -1, bottom: -1, right: 1, top: 1, color: SIMD4(0, 0, 0, 1)))
		rig.context.present()
		try rig.waitForGPU()

		#expect(window.drawablesTaken == 0)
		#expect(window.framesEnded == [false])
		#expect(rig.context.nextMessage() == nil)
	}

	/// The engine turns VSync on and off through the context, and only the window's layer can wait for the display.
	@Test func vsyncSetOnTheContextReachesTheWindow() throws {
		let rig = try GPURig(window: (width: 2, height: 2))
		let window = try #require(rig.window)

		rig.context.setVSync(false)

		#expect(window.vsync == false)
	}

	/// The game's graphics log and the validation tool count shown frames, to tell a run that drew to the screen from
	/// one whose window nobody saw.
	@Test func onlyFramesThatReachTheWindowCountAsShown() throws {
		let rig = try GPURig(window: (width: 2, height: 2))
		let window = try #require(rig.window)
		let blue = GPURig.quad(left: -1, bottom: -1, right: 1, top: 1, color: SIMD4(0, 0, 1, 1))

		try rig.fill(blue)
		rig.context.present()

		_ = try rig.framebuffer(width: 2, height: 2)
		try rig.fill(blue)
		rig.context.present()

		rig.context.bindWindow()
		window.isVisible = false
		try rig.fill(blue)
		rig.context.present()
		try rig.waitForGPU()

		let statistics = rig.context.statistics()
		#expect(statistics.frames == 3)
		#expect(statistics.shown_frames == 1)
		#expect(statistics.peak_allocated_bytes > 0)
		#expect(rig.context.nextMessage() == nil)
	}

	/// The log tells how much memory a game needed, so what it gave back before it ended counts too.
	@Test func thePeakOfTheMemoryOutlastsWhatItWasNeededFor() throws {
		let rig = try GPURig(window: (width: 2, height: 2))
		let size = 1 << 28

		var before: UInt64 = 0
		try autoreleasepool {
			let device = try #require(MTLCreateSystemDefaultDevice())
			let buffer = try #require(device.makeBuffer(length: size, options: .storageModeShared))
			rig.context.present()
			before = UInt64(device.currentAllocatedSize)
			#expect(buffer.length == size)
		}

		rig.context.present()

		#expect(before >= UInt64(size))
		#expect(rig.context.statistics().peak_allocated_bytes >= UInt64(size))
	}

	/// Draws into the window, then into a framebuffer, then into the window again, clearing the window's depth before
	/// that second pass when asked to; returns the first report.
	private static func firstReportOfASplitWindowPass(clearingDepth: Bool) throws -> String? {
		let rig = try GPURig(window: (width: 4, height: 4))
		let quad = GPURig.quad(left: -1, bottom: -1, right: 1, top: 1, color: SIMD4(0, 0, 1, 1))
		try rig.fill(quad)
		_ = try rig.framebuffer(width: 2, height: 2)
		try rig.fill(quad)
		rig.context.bindWindow()
		if clearingDepth {
			rig.context.clear(color: false, depth: true)
		}

		try rig.fill(quad)
		let report = rig.context.nextMessage()
		rig.context.present()
		try rig.waitForGPU()
		return report
	}

	/// A window pass split by a framebuffer pass can't keep the window's depth, so the engine is told it was lost.
	@Test func aWindowPassAfterAFramebufferPassReportsTheDepthItLost() throws {
		let report = try Self.firstReportOfASplitWindowPass(clearingDepth: false)
		#expect(report == "the window's depth can't outlive a split pass; it was cleared")
	}

	/// A depth clear before the window's second pass asks for the depth Metal gives it, so nothing is lost.
	@Test func aDepthClearBeforeTheWindowsSecondPassReportsNothing() throws {
		#expect(try Self.firstReportOfASplitWindowPass(clearingDepth: true) == nil)
	}
}
