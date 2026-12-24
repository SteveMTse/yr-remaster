/// The edges of the window's view that the system covers, in points, as UIKit's safe area gives them: on an iPhone, the
/// Dynamic Island, the rounded corners and the home indicator. The game is drawn under them, and its UI is laid out
/// inside them (docs/design/adaptive-ui.md, "The safe area").
struct SafeAreaInsets: Equatable {
	static let zero = SafeAreaInsets(top: 0, left: 0, bottom: 0, right: 0)

	let top: Float
	let left: Float
	let bottom: Float
	let right: Float
}
