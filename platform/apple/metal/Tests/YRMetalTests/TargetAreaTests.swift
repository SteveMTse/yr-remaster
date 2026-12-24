import Metal
import Testing

@testable import YRMetal

/// Where the window and the framebuffers lie in the textures their passes draw into, and where the engine's scissor
/// falls there: arithmetic alone, without the GPU.
struct TargetAreaTests {
	/// A 20 × 10 drawable inside insets of left 2, top 1, right 3 and bottom 4: a window of 15 × 5 at (2, 1).
	private static let insetWindow = TargetArea.window(drawableWidth: 20, height: 10,
		insets: WindowInsets(left: 2, top: 1, right: 3, bottom: 4))

	/// A rectangle's x, y, width and height, as Metal's rectangles aren't Equatable.
	private static func parts(_ rect: MTLScissorRect?) -> [Int]? {
		rect.map { [$0.x, $0.y, $0.width, $0.height] }
	}

	private static func parts(_ area: TargetArea) -> [Int] {
		[area.x, area.y, area.width, area.height]
	}

	/// The engine's scissor from its x, y, width and height.
	private static func scissor(_ parts: [Int]) -> Scissor {
		Scissor(x: parts[0], y: parts[1], width: parts[2], height: parts[3])
	}

	/// The engine's frame must stay out of what covers the screen, so the window is the drawable without its insets.
	@Test func theWindowIsTheDrawableWithoutItsInsets() {
		#expect(Self.parts(Self.insetWindow) == [2, 1, 15, 5])
		#expect(!Self.insetWindow.coversTexture)
	}

	/// Without insets the window is the whole drawable, as before there were any, and its pass needs no viewport.
	@Test func withoutInsetsTheWindowIsTheWholeDrawable() {
		let area = TargetArea.window(drawableWidth: 20, height: 10, insets: .zero)
		#expect(Self.parts(area) == [0, 0, 20, 10])
		#expect(area.coversTexture)
		#expect(Self.parts(area.scissorRect(Self.scissor([0, 0, 20, 4]))) == [0, 6, 20, 4])
	}

	/// The engine's clip space must reach the window's edges and no further, at the depths OpenGL's does.
	@Test func theViewportIsTheWindow() {
		let viewport = Self.insetWindow.viewport
		#expect([viewport.originX, viewport.originY, viewport.width, viewport.height] == [2, 1, 15, 5])
		#expect([viewport.znear, viewport.zfar] == [0, 1])
	}

	/// Without a scissor the engine draws all of the window, and nothing of the bands around it.
	@Test func withoutAScissorTheWholeWindowIsDrawn() {
		#expect(Self.parts(Self.insetWindow.scissorRect(nil)) == [2, 1, 15, 5])
	}

	/// The engine's scissor counts from the window's bottom left corner, as OpenGL does, so it must be flipped and
	/// moved into the drawable: rows 1 and 2 from the bottom of the window's 5 are rows 2 and 3 from its top.
	@Test func aWindowScissorIsFlippedAndMovedInsideTheInsets() {
		#expect(Self.parts(Self.insetWindow.scissorRect(Self.scissor([1, 1, 2, 2]))) == [3, 3, 2, 2])
	}

	/// A scissor over the window's edges is cut at them, as OpenGL clips one silently, so that nothing reaches a band.
	@Test(arguments: [
		([-5, -5, 100, 100], [2, 1, 15, 5]),
		([10, 0, 10, 2], [12, 4, 5, 2]),
		([0, 4, 3, 9], [2, 1, 3, 1])
	])
	func aWindowScissorIsCutAtTheWindowsEdges(scissor: [Int], expected: [Int]) {
		#expect(Self.parts(Self.insetWindow.scissorRect(Self.scissor(scissor))) == expected)
	}

	/// A scissor that leaves no pixel of the window must drop what it clips, even where it covers a band.
	@Test(arguments: [[15, 0, 4, 4], [0, 5, 4, 4], [-6, 0, 6, 5], [1, 1, 0, 2]])
	func aScissorWithNoPixelOfTheWindowIsNone(scissor: [Int]) {
		#expect(Self.insetWindow.scissorRect(Self.scissor(scissor)) == nil)
	}

	/// A clear of the whole window before any draw is left to the pass's load action, so the check must be made where
	/// the window lies, not at the drawable's corner.
	@Test func onlyTheWindowsOwnRectangleIsTheWholeWindow() {
		#expect(Self.insetWindow.isWhole(MTLScissorRect(x: 2, y: 1, width: 15, height: 5)))
		#expect(!Self.insetWindow.isWhole(MTLScissorRect(x: 0, y: 0, width: 15, height: 5)))
		#expect(!Self.insetWindow.isWhole(MTLScissorRect(x: 2, y: 1, width: 14, height: 5)))
	}

	/// A framebuffer is all of its texture, and its pass stores rows where OpenGL does, so its scissor isn't flipped.
	@Test func aFramebufferIsAllOfItsTextureWithOpenGLsRows() {
		let area = TargetArea.framebuffer(width: 4, height: 3)
		#expect(Self.parts(area) == [0, 0, 4, 3])
		#expect(area.coversTexture)
		#expect(Self.parts(area.scissorRect(Self.scissor([1, 0, 2, 1]))) == [1, 0, 2, 1])
		#expect(Self.parts(area.scissorRect(Self.scissor([-5, -5, 100, 100]))) == [0, 0, 4, 3])
		#expect(Self.parts(area.scissorRect(nil)) == [0, 0, 4, 3])
	}

	/// A drawable of no pixels takes no insets and gives nothing to draw into, so nothing is drawn or cleared there.
	@Test func aDrawableOfNoPixelsHasNoWindow() {
		let insets = WindowInsets(left: 1, top: 1, right: 1, bottom: 1)
		let area = TargetArea.window(drawableWidth: 0, height: 0, insets: insets)
		#expect(Self.parts(area) == [0, 0, 0, 0])
		#expect(area.scissorRect(nil) == nil)
	}
}

/// How the engine's insets are fitted to a drawable before the window is placed in it.
struct WindowInsetsTests {
	/// Insets that leave some of the drawable are taken as they are.
	@Test func insetsThatFitAreKept() {
		let insets = WindowInsets(left: 1, top: 2, right: 3, bottom: 4)
		#expect(insets.fitted(width: 10, height: 10) == insets)
	}

	/// An inset below zero would place the window outside its drawable, so it counts as none.
	@Test func insetsBelowZeroCountAsNone() {
		let fitted = WindowInsets(left: -1, top: -2, right: 3, bottom: -4).fitted(width: 10, height: 10)
		#expect(fitted == WindowInsets(left: 0, top: 0, right: 3, bottom: 0))
	}

	/// Insets that leave no pixel are cut to leave one, the smallest window the C# side reports; the right and bottom
	/// ones give way first.
	@Test(arguments: [
		(WindowInsets(left: 5, top: 0, right: 5, bottom: 0), WindowInsets(left: 5, top: 0, right: 4, bottom: 0)),
		(WindowInsets(left: 6, top: 0, right: 6, bottom: 0), WindowInsets(left: 6, top: 0, right: 3, bottom: 0)),
		(WindowInsets(left: 12, top: 0, right: 0, bottom: 0), WindowInsets(left: 9, top: 0, right: 0, bottom: 0)),
		(WindowInsets(left: 0, top: 7, right: 0, bottom: 7), WindowInsets(left: 0, top: 7, right: 0, bottom: 2)),
		(WindowInsets(left: 0, top: 0, right: 5, bottom: 20), WindowInsets(left: 0, top: 0, right: 5, bottom: 9))
	])
	func insetsThatLeaveNoPixelAreCutToLeaveOne(insets: WindowInsets, fitted: WindowInsets) {
		#expect(insets.fitted(width: 10, height: 10) == fitted)
	}

	/// A drawable of no pixels has no room for insets, whatever they are.
	@Test func aDrawableOfNoPixelsTakesNoInsets() {
		#expect(WindowInsets(left: 1, top: 1, right: 1, bottom: 1).fitted(width: 0, height: 0) == WindowInsets.zero)
	}

	/// The engine reads its reports in its log, so insets are written out by name.
	@Test func insetsReadOutByName() {
		#expect("\(WindowInsets(left: 1, top: -2, right: 3, bottom: 4))" == "left 1, top -2, right 3, bottom 4")
	}
}
