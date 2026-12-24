import Metal
import Testing

@testable import YRMetal

/// The window target inside the drawable's insets, drawn into an offscreen window's 8 × 6 drawables and read back
/// after they were presented. The insets of left 1, top 2, right 3 and bottom 0 leave a window of 4 × 4 at (1, 2).
struct WindowInsetsGPUTests {
	private static let blackPixel: [UInt8] = [0, 0, 0, 255]
	private static let bluePixel: [UInt8] = [0, 0, 255, 255]
	private static let redPixel: [UInt8] = [255, 0, 0, 255]

	private static let insets = WindowInsets(left: 1, top: 2, right: 3, bottom: 0)
	/// The window those insets leave: x, y, width and height in the drawable, rows from its top.
	private static let window = (x: 1, y: 2, width: 4, height: 4)

	/// A rig whose offscreen window has the tests' 8 × 6 drawables.
	private static func rig() throws -> (rig: GPURig, window: OffscreenPresenter) {
		let rig = try GPURig(window: (width: 8, height: 6))
		return (rig, try #require(rig.window))
	}

	/// A quad over all of clip space, in `color`.
	private static func wholeQuad(_ color: SIMD4<Float>) -> [Float] {
		GPURig.quad(left: -1, bottom: -1, right: 1, top: 1, color: color)
	}

	/// The tests' drawable with `pixel` in the rectangle at (`x`, `y`) of `width` × `height`, rows from the top, and
	/// black around it.
	private static func drawable(_ pixel: [UInt8], x: Int, y: Int, width: Int, height: Int) -> [[[UInt8]]] {
		(0..<6).map { row in
			(0..<8).map { column in
				(x..<x + width).contains(column) && (y..<y + height).contains(row) ? pixel : blackPixel
			}
		}
	}

	/// The tests' drawable with `pixel` in the window and black bands around it.
	private static func windowFilled(with pixel: [UInt8]) -> [[[UInt8]]] {
		drawable(pixel, x: window.x, y: window.y, width: window.width, height: window.height)
	}

	/// Presents the frame and reads back the drawable it showed.
	private static func present(_ rig: GPURig, _ window: OffscreenPresenter) throws -> [[[UInt8]]] {
		rig.context.present()
		try rig.waitForGPU()
		return try window.lastDrawablePixels()
	}

	/// The engine's frame comes to the window as one quad over clip space, which must fill the window inside the
	/// insets and leave the bands black: nothing may be drawn under the island or the home indicator.
	@Test func aQuadOverClipSpaceFillsTheWindowAndLeavesTheBandsBlack() throws {
		let (rig, window) = try Self.rig()
		rig.context.setWindowInsets(Self.insets)
		try rig.fill(Self.wholeQuad(SIMD4(0, 0, 1, 1)))

		#expect(try Self.present(rig, window) == Self.windowFilled(with: Self.bluePixel))
		#expect(rig.context.nextMessage() == nil)
	}

	/// Clip space is the window's, so a quad over its top left quarter lands in the window's top left corner, the right
	/// way up.
	@Test func clipSpaceSpansTheWindowTheRightWayUp() throws {
		let (rig, window) = try Self.rig()
		rig.context.setWindowInsets(Self.insets)
		try rig.fill(GPURig.quad(left: -1, bottom: 0, right: 0, top: 1, color: SIMD4(1, 0, 0, 1)))

		#expect(try Self.present(rig, window) == Self.drawable(Self.redPixel, x: 1, y: 2, width: 2, height: 2))
		#expect(rig.context.nextMessage() == nil)
	}

	/// A clear of the whole window target in an open pass is a quad in the scissor, which must cover all of the
	/// window, where it lies in the drawable.
	@Test func aClearOfTheWholeWindowInAnOpenPassClearsAllOfIt() throws {
		let (rig, window) = try Self.rig()
		rig.context.setWindowInsets(Self.insets)
		try rig.fill(Self.wholeQuad(SIMD4(0, 0, 1, 1)))
		rig.context.clear(color: true, depth: true)

		#expect(try Self.present(rig, window) == Self.windowFilled(with: Self.blackPixel))
		#expect(rig.context.nextMessage() == nil)
	}

	/// The engine clears the whole window at the start of each frame, which must stay the pass's load action, with no
	/// quad drawn for it: that load action also keeps the bands black.
	@Test func aClearOfTheWholeWindowBeforeAnyDrawIsTheLoadAction() throws {
		let (rig, window) = try Self.rig()
		rig.context.setWindowInsets(Self.insets)
		rig.context.clear(color: true, depth: true)

		#expect(try Self.present(rig, window) == Self.windowFilled(with: Self.blackPixel))
		let statistics = rig.context.statistics()
		#expect(statistics.render_passes == 1)
		#expect(statistics.draws == 0)
		#expect(rig.context.nextMessage() == nil)
	}

	/// The engine's scissor is in the window's pixels from its bottom left corner, so it must be moved into the
	/// drawable and cut at the window's edges: columns 2 and 3 of the window, and its bottom row.
	@Test func aScissorIsMovedInsideTheInsetsAndCutAtTheWindow() throws {
		let (rig, window) = try Self.rig()
		rig.context.setWindowInsets(Self.insets)
		rig.context.setScissor(x: 2, y: -1, width: 10, height: 2)
		try rig.fill(Self.wholeQuad(SIMD4(0, 0, 1, 1)))

		#expect(try Self.present(rig, window) == Self.drawable(Self.bluePixel, x: 3, y: 5, width: 2, height: 1))
		#expect(rig.context.nextMessage() == nil)
	}

	/// The layer hands its drawables out in turn, so the bands of one that a frame without insets filled must be black
	/// again once the insets keep the frame out of them.
	@Test func theBandsOfAReusedDrawableAreBlack() throws {
		let (rig, window) = try Self.rig()
		for _ in 0..<3 {
			try rig.fill(Self.wholeQuad(SIMD4(0, 0, 1, 1)))
			rig.context.present()
		}

		rig.context.setWindowInsets(Self.insets)
		for _ in 0..<4 {
			try rig.fill(Self.wholeQuad(SIMD4(1, 0, 0, 1)))
			#expect(try Self.present(rig, window) == Self.windowFilled(with: Self.redPixel))
		}

		#expect(rig.context.nextMessage() == nil)
	}

	/// On a Mac the insets are zero, which must draw as before there were insets: the frame's quad over all of the
	/// drawable, in one pass.
	@Test func zeroInsetsDrawOverTheWholeDrawable() throws {
		let (rig, window) = try Self.rig()
		rig.context.setWindowInsets(.zero)
		try rig.fill(Self.wholeQuad(SIMD4(0, 0, 1, 1)))
		rig.context.setScissor(x: 0, y: 0, width: 8, height: 2)
		rig.context.clear(color: true, depth: true)

		#expect(try Self.present(rig, window) == Self.drawable(Self.bluePixel, x: 0, y: 0, width: 8, height: 4))
		#expect(rig.context.statistics().render_passes == 1)
		#expect(rig.context.nextMessage() == nil)
	}

	/// The insets change with the device's orientation, and zero insets must give the frame all of the drawable back.
	@Test func insetsSetAndResetGiveTheWholeDrawableBack() throws {
		let (rig, window) = try Self.rig()
		rig.context.setWindowInsets(Self.insets)
		try rig.fill(Self.wholeQuad(SIMD4(0, 0, 1, 1)))
		#expect(try Self.present(rig, window) == Self.windowFilled(with: Self.bluePixel))

		rig.context.setWindowInsets(.zero)
		try rig.fill(Self.wholeQuad(SIMD4(1, 0, 0, 1)))
		#expect(try Self.present(rig, window) == Self.drawable(Self.redPixel, x: 0, y: 0, width: 8, height: 6))
		#expect(rig.context.nextMessage() == nil)
	}

	/// Insets the engine got wrong must neither crash nor put the window outside its drawable: they are cut to fit, and
	/// the engine is told once, however many frames are drawn with them.
	@Test(arguments: [
		(WindowInsets(left: -2, top: 0, right: 0, bottom: 0), [0, 0, 8, 6],
			"the window's insets (left -2, top 0, right 0, bottom 0) don't fit its 8×6 drawable; "
				+ "it was drawn inside (left 0, top 0, right 0, bottom 0)"),
		(WindowInsets(left: 6, top: 0, right: 6, bottom: 0), [6, 0, 1, 6],
			"the window's insets (left 6, top 0, right 6, bottom 0) don't fit its 8×6 drawable; "
				+ "it was drawn inside (left 6, top 0, right 1, bottom 0)")
	])
	func insetsThatDontFitAreCutToFitAndReportedOnce(insets: WindowInsets, area: [Int], report: String) throws {
		let (rig, window) = try Self.rig()
		rig.context.setWindowInsets(insets)
		let expected = Self.drawable(Self.bluePixel, x: area[0], y: area[1], width: area[2], height: area[3])

		try rig.fill(Self.wholeQuad(SIMD4(0, 0, 1, 1)))
		#expect(try Self.present(rig, window) == expected)
		#expect(rig.context.nextMessage() == report)

		try rig.fill(Self.wholeQuad(SIMD4(0, 0, 1, 1)))
		#expect(try Self.present(rig, window) == expected)
		#expect(rig.context.nextMessage() == nil)
	}

	/// The engine may take new insets while the window's pass is open, as it handles the window's events between its
	/// last draw and presenting: draws after them must land in the new window, and those before stay where they were.
	@Test func insetsSetInAnOpenWindowPassMoveTheDrawsAfterThem() throws {
		let (rig, window) = try Self.rig()
		rig.context.setWindowInsets(Self.insets)
		try rig.fill(Self.wholeQuad(SIMD4(1, 0, 0, 1)))
		rig.context.setWindowInsets(WindowInsets(left: 3, top: 0, right: 1, bottom: 2))
		try rig.fill(Self.wholeQuad(SIMD4(0, 0, 1, 1)))

		// The second window is 4 × 4 at (3, 0). The first one's red shows left of it, in columns 1 and 2 of rows 2 to
		// 5, and below it, in columns 3 and 4 of rows 4 and 5.
		let earlier = Self.windowFilled(with: Self.redPixel)
		let expected = (0..<6).map { row in
			(0..<8).map { column in
				(3..<7).contains(column) && (0..<4).contains(row) ? Self.bluePixel : earlier[row][column]
			}
		}
		#expect(try Self.present(rig, window) == expected)
		#expect(rig.context.statistics().render_passes == 1)
		#expect(rig.context.nextMessage() == nil)
	}

	/// The insets belong to the window: the engine's framebuffers, its whole frame among them, keep all of their
	/// texture and their scissor where OpenGL puts it.
	@Test func framebuffersKeepAllOfTheirTexture() throws {
		let (rig, _) = try Self.rig()
		rig.context.setWindowInsets(Self.insets)
		let framebuffer = try rig.framebuffer(width: 4, height: 4)
		try rig.fill(Self.wholeQuad(SIMD4(1, 0, 0, 1)))
		rig.context.setScissor(x: 0, y: 0, width: 2, height: 4)
		try rig.fill(Self.wholeQuad(SIMD4(0, 0, 1, 1)))

		let row = [Self.bluePixel, Self.bluePixel, Self.redPixel, Self.redPixel]
		#expect(try rig.pixels(of: framebuffer, width: 4, height: 4) == Array(repeating: row, count: 4))
		#expect(rig.context.nextMessage() == nil)
	}
}
