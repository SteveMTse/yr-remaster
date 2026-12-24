import Metal

/// The engine's scissor rectangle, in the bound target's pixels as OpenGL counts them.
struct Scissor {
	let x: Int
	let y: Int
	let width: Int
	let height: Int
}

/// A target's size in pixels, and where the engine's scissor falls in its texture, in pixels from the texture's top
/// left corner as Metal counts them. A framebuffer is all of its texture, and so is the window, which is all of its
/// drawable: on iOS the game is drawn under the Dynamic Island, the rounded corners and the home indicator too, and
/// only its UI keeps clear of them (docs/design/adaptive-ui.md, "The safe area").
struct TargetArea: Equatable {
	let width: Int
	let height: Int
	/// Whether OpenGL counts the target's rows from its bottom, as it does the window's. A framebuffer's pass flips
	/// clip space instead, which stores its rows where OpenGL stores them.
	let rowsFromBottom: Bool

	/// All of a framebuffer's `width` × `height` texture.
	static func framebuffer(width: Int, height: Int) -> TargetArea {
		TargetArea(width: width, height: height, rowsFromBottom: false)
	}

	/// All of the window's `width` × `height` drawable.
	static func window(width: Int, height: Int) -> TargetArea {
		TargetArea(width: width, height: height, rowsFromBottom: true)
	}

	/// The engine's scissor as Metal takes it: the whole target without one, or one clamped to the target, as OpenGL
	/// clips it silently. Nil when no pixel is inside it.
	func scissorRect(_ scissor: Scissor?) -> MTLScissorRect? {
		guard let scissor else {
			return width > 0 && height > 0 ? MTLScissorRect(x: 0, y: 0, width: width, height: height) : nil
		}

		let left = min(max(scissor.x, 0), width)
		let right = min(max(scissor.x + scissor.width, 0), width)
		let firstRow = min(max(scissor.y, 0), height)
		let endRow = min(max(scissor.y + scissor.height, 0), height)
		guard left < right, firstRow < endRow else {
			return nil
		}

		let top = rowsFromBottom ? height - endRow : firstRow
		return MTLScissorRect(x: left, y: top, width: right - left, height: endRow - firstRow)
	}

	/// Whether `rect` is the whole target, which a clear before any draw leaves to the pass's load action.
	func isWhole(_ rect: MTLScissorRect) -> Bool {
		rect.x == 0 && rect.y == 0 && rect.width == width && rect.height == height
	}
}
