import Metal

/// The engine's scissor rectangle, in the bound target's pixels as OpenGL counts them.
struct Scissor {
	let x: Int
	let y: Int
	let width: Int
	let height: Int
}

/// Where a target lies in the texture that its passes draw into, in pixels from the texture's top left corner as Metal
/// counts them, and where the engine's scissor falls there. A framebuffer is all of its texture. The window is its
/// drawable without the insets that yrm_set_window_insets sets: on iOS, UIKit's safe area, which keeps the game from
/// under the Dynamic Island, the rounded corners and the home indicator (docs/design/adaptive-ui.md, "The safe area").
struct TargetArea: Equatable {
	let x: Int
	let y: Int
	let width: Int
	let height: Int
	/// Whether OpenGL counts the target's rows from its bottom, as it does the window's. A framebuffer's pass flips
	/// clip space instead, which stores its rows where OpenGL stores them.
	let rowsFromBottom: Bool
	/// Whether the target is all of its texture, which a pass's own viewport already covers.
	let coversTexture: Bool

	/// All of a framebuffer's `width` × `height` texture.
	static func framebuffer(width: Int, height: Int) -> TargetArea {
		TargetArea(x: 0, y: 0, width: width, height: height, rowsFromBottom: false, coversTexture: true)
	}

	/// The window in a drawable of `width` × `height` pixels: the drawable inside `insets`, cut to fit it.
	static func window(drawableWidth width: Int, height: Int, insets: WindowInsets) -> TargetArea {
		let fitted = insets.fitted(width: width, height: height)
		return TargetArea(x: fitted.left, y: fitted.top, width: width - fitted.left - fitted.right,
			height: height - fitted.top - fitted.bottom, rowsFromBottom: true, coversTexture: fitted == .zero)
	}

	/// The viewport that spreads clip space over the target alone, where a pass spreads it over all of the texture.
	var viewport: MTLViewport {
		MTLViewport(originX: Double(x), originY: Double(y), width: Double(width), height: Double(height), znear: 0,
			zfar: 1)
	}

	/// The engine's scissor as Metal takes it: the whole target without one, or one clamped to the target, as OpenGL
	/// clips it silently, and placed in the texture. Nil when no pixel is inside it.
	func scissorRect(_ scissor: Scissor?) -> MTLScissorRect? {
		guard let scissor else {
			return width > 0 && height > 0 ? MTLScissorRect(x: x, y: y, width: width, height: height) : nil
		}

		let left = min(max(scissor.x, 0), width)
		let right = min(max(scissor.x + scissor.width, 0), width)
		let firstRow = min(max(scissor.y, 0), height)
		let endRow = min(max(scissor.y + scissor.height, 0), height)
		guard left < right, firstRow < endRow else {
			return nil
		}

		let top = rowsFromBottom ? height - endRow : firstRow
		return MTLScissorRect(x: x + left, y: y + top, width: right - left, height: endRow - firstRow)
	}

	/// Whether `rect` is the whole target, which a clear before any draw leaves to the pass's load action.
	func isWhole(_ rect: MTLScissorRect) -> Bool {
		rect.x == x && rect.y == y && rect.width == width && rect.height == height
	}
}
