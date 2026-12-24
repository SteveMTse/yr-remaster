/// The insets of the window's drawable that the engine's window keeps out of, in pixels, as yrm_set_window_insets sets
/// them: on iOS, UIKit's safe area, so that nothing is drawn under the Dynamic Island, the rounded corners or the home
/// indicator, and the bands they leave stay black (docs/design/adaptive-ui.md, "The safe area").
struct WindowInsets: Equatable, CustomStringConvertible {
	static let zero = WindowInsets(left: 0, top: 0, right: 0, bottom: 0)

	let left: Int
	let top: Int
	let right: Int
	let bottom: Int

	var description: String {
		"left \(left), top \(top), right \(right), bottom \(bottom)"
	}

	/// The insets as a drawable of `width` × `height` pixels takes them: none below zero, and at least one pixel left
	/// between them on an axis that has any, as the C# side, which sizes the engine's window by them, never makes it
	/// smaller. The right and bottom insets give way before the left and top ones.
	func fitted(width: Int, height: Int) -> WindowInsets {
		let left = Self.inset(self.left, upTo: width - 1)
		let top = Self.inset(self.top, upTo: height - 1)
		return WindowInsets(left: left, top: top, right: Self.inset(right, upTo: width - 1 - left),
			bottom: Self.inset(bottom, upTo: height - 1 - top))
	}

	/// `inset` kept between zero and `limit`; zero when the limit is below zero, as on an axis with no pixel.
	private static func inset(_ inset: Int, upTo limit: Int) -> Int {
		max(min(inset, limit), 0)
	}
}

/// The edges of the window's view that the system covers, in points, as UIKit's safe area gives them: on an iPhone, the
/// Dynamic Island, the rounded corners and the home indicator.
struct SafeAreaInsets: Equatable {
	static let zero = SafeAreaInsets(top: 0, left: 0, bottom: 0, right: 0)

	let top: Float
	let left: Float
	let bottom: Float
	let right: Float
}
