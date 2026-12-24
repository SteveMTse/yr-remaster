import Metal
import Testing

@testable import YRMetal

/// Where the engine's scissor falls in the textures that the window's and the framebuffers' passes draw into:
/// arithmetic alone, without the GPU.
struct TargetAreaTests {
	/// A 20 × 10 drawable, all of which is the window.
	private static let window = TargetArea.window(width: 20, height: 10)

	/// A rectangle's x, y, width and height, as Metal's rectangles aren't Equatable.
	private static func parts(_ rect: MTLScissorRect?) -> [Int]? {
		rect.map { [$0.x, $0.y, $0.width, $0.height] }
	}

	/// The engine's scissor from its x, y, width and height.
	private static func scissor(_ parts: [Int]) -> Scissor {
		Scissor(x: parts[0], y: parts[1], width: parts[2], height: parts[3])
	}

	/// Without a scissor the engine draws all of the window.
	@Test func withoutAScissorTheWholeWindowIsDrawn() {
		#expect(Self.parts(Self.window.scissorRect(nil)) == [0, 0, 20, 10])
	}

	/// The engine's scissor counts from the window's bottom left corner, as OpenGL does, so it must be flipped: rows
	/// 1 and 2 from the bottom of the window's 10 are rows 7 and 8 from its top.
	@Test func aWindowScissorIsFlipped() {
		#expect(Self.parts(Self.window.scissorRect(Self.scissor([1, 1, 2, 2]))) == [1, 7, 2, 2])
		#expect(Self.parts(Self.window.scissorRect(Self.scissor([0, 0, 20, 4]))) == [0, 6, 20, 4])
	}

	/// A scissor over the window's edges is cut at them, as OpenGL clips one silently.
	@Test(arguments: [
		([-5, -5, 100, 100], [0, 0, 20, 10]),
		([15, 0, 10, 2], [15, 8, 5, 2]),
		([0, 8, 3, 9], [0, 0, 3, 2])
	])
	func aWindowScissorIsCutAtTheWindowsEdges(scissor: [Int], expected: [Int]) {
		#expect(Self.parts(Self.window.scissorRect(Self.scissor(scissor))) == expected)
	}

	/// A scissor that leaves no pixel of the window must drop what it clips.
	@Test(arguments: [[20, 0, 4, 4], [0, 10, 4, 4], [-6, 0, 6, 5], [1, 1, 0, 2]])
	func aScissorWithNoPixelOfTheWindowIsNone(scissor: [Int]) {
		#expect(Self.window.scissorRect(Self.scissor(scissor)) == nil)
	}

	/// A clear of the whole window before any draw is left to the pass's load action, and only such a clear.
	@Test func onlyTheWholeRectangleIsTheWholeWindow() {
		#expect(Self.window.isWhole(MTLScissorRect(x: 0, y: 0, width: 20, height: 10)))
		#expect(!Self.window.isWhole(MTLScissorRect(x: 1, y: 0, width: 19, height: 10)))
		#expect(!Self.window.isWhole(MTLScissorRect(x: 0, y: 0, width: 20, height: 9)))
	}

	/// A framebuffer is all of its texture, and its pass stores rows where OpenGL does, so its scissor isn't flipped.
	@Test func aFramebufferIsAllOfItsTextureWithOpenGLsRows() {
		let area = TargetArea.framebuffer(width: 4, height: 3)
		#expect(Self.parts(area.scissorRect(Self.scissor([1, 0, 2, 1]))) == [1, 0, 2, 1])
		#expect(Self.parts(area.scissorRect(Self.scissor([-5, -5, 100, 100]))) == [0, 0, 4, 3])
		#expect(Self.parts(area.scissorRect(nil)) == [0, 0, 4, 3])
	}

	/// A drawable of no pixels gives nothing to draw into, so nothing is drawn or cleared there.
	@Test func aDrawableOfNoPixelsHasNoWindow() {
		let area = TargetArea.window(width: 0, height: 0)
		#expect(area.scissorRect(nil) == nil)
		#expect(area.scissorRect(Self.scissor([0, 0, 1, 1])) == nil)
	}
}
