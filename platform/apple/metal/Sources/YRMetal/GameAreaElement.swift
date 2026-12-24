#if os(iOS)
import UIKit

/// The game view's one accessibility element, which covers where the game lays its UI out: the view inside its
/// window's safe area, rounded in to whole points as the C# side's SafeAreaInsets rounds it
/// (docs/design/adaptive-ui.md, "The safe area"). The game draws under the rest of the view too, but an element over
/// all of the view would cover this one's centre, where XCUITest makes its gestures.
/// VoiceOver passes a finger on it straight to the game, and UI tests read from it where the game's UI is.
final class GameAreaElement: UIAccessibilityElement {
	/// The identifier by which platform/ios/DeviceTests.swift finds the game.
	static let identifier = "game"

	/// Makes the element the view's only one.
	static func attach(to view: UIView) {
		let element = GameAreaElement(accessibilityContainer: view)
		element.accessibilityIdentifier = identifier
		element.accessibilityLabel = Bundle.main.object(forInfoDictionaryKey: "CFBundleName") as? String
		element.accessibilityTraits = .allowsDirectInteraction
		view.accessibilityElements = [element]
	}

	/// Worked out as it is read, so that it follows the view wherever SDL or UIKit moves it, inside the window's safe
	/// area; a frame set from outside has nothing to change.
	override var accessibilityFrame: CGRect {
		get {
			guard let view = accessibilityContainer as? UIView else {
				return .zero
			}

			let insets = view.gameSafeAreaInsets
			let whole = UIEdgeInsets(top: insets.top.rounded(.up), left: insets.left.rounded(.up),
				bottom: insets.bottom.rounded(.up), right: insets.right.rounded(.up))
			return UIAccessibility.convertToScreenCoordinates(view.bounds.inset(by: whole), in: view)
		}
		set {}
	}
}

extension UIView {
	/// The safe area that the game lays its UI out inside: its window's. SDL moves its view up while the on-screen
	/// keyboard would cover the text field being typed in (SDL_uikitviewcontroller.m, updateKeyboard), and UIKit works
	/// a view's own safe area out from where it stands, which would push the game's UI back down under the keyboard by
	/// as much. The view's own until it is in a window.
	var gameSafeAreaInsets: UIEdgeInsets {
		window?.safeAreaInsets ?? safeAreaInsets
	}
}
#endif
