#if os(iOS)
import os
import UIKit
import UniformTypeIdentifiers

/// The Files app's folder picker, in which the player gives the game the folder of their copy (yrservices.h,
/// D-289). It opens the folder in place, as only the files that the installer copies are read.
@MainActor
final class FolderPicker: NSObject, UIDocumentPickerDelegate {
	/// The picker on the screen. UIKit holds a picker's delegate weakly, so this keeps it until the player
	/// answers.
	private static var shown: FolderPicker?

	/// The folder of the last choice, whose access lasts until the next choice or the app's end.
	private static var opened: URL?

	private let answer: (FolderChoice) -> Void

	/// The picker's sheet, while UIKit keeps it.
	private weak var sheet: UIDocumentPickerViewController?

	private init(answer: @escaping (FolderChoice) -> Void) {
		self.answer = answer
	}

	/// Shows the picker and waits for the player's choice, on a thread other than the main one, where the
	/// picker shows. The game's loop runs the main queue there as it handles SDL's events.
	nonisolated static func waitForChoice() -> FolderChoice {
		let chosen = DispatchSemaphore(value: 0)
		let choice = OSAllocatedUnfairLock(initialState: FolderChoice.none(.cancelled))
		Task { @MainActor in
			show { answer in
				choice.withLock { $0 = answer }
				chosen.signal()
			}
		}

		chosen.wait()
		return choice.withLock { $0 }
	}

	/// Shows the picker over the app's window, and calls `answer` once the player has chosen.
	private static func show(answer: @escaping (FolderChoice) -> Void) {
		// A sheet that UIKit closed, or never showed, without a word to its delegate would stand in the way of
		// every later one, and keep its caller waiting for good.
		if let earlier = shown, earlier.sheet?.presentingViewController == nil {
			earlier.finish(.none(.cancelled))
		}

		guard shown == nil else {
			answer(.none(.busy))
			return
		}

		let scenes = UIApplication.shared.connectedScenes.compactMap { $0 as? UIWindowScene }
		guard var presenter = scenes.compactMap(\.keyWindow).first?.rootViewController else {
			answer(.none(.noWindow))
			return
		}

		while let presented = presenter.presentedViewController {
			presenter = presented
		}

		let picker = UIDocumentPickerViewController(forOpeningContentTypes: [.folder])
		let delegate = FolderPicker(answer: answer)
		delegate.sheet = picker
		picker.delegate = delegate

		// Only Cancel closes the picker without a choice: the delegate might not hear of a sheet that a swipe
		// closed.
		picker.isModalInPresentation = true
		shown = delegate
		presenter.present(picker, animated: true)
	}

	func documentPicker(_ controller: UIDocumentPickerViewController, didPickDocumentsAt urls: [URL]) {
		guard let folder = urls.first else {
			finish(.none(.cancelled))
			return
		}

		Self.opened?.stopAccessingSecurityScopedResource()
		Self.opened = folder.startAccessingSecurityScopedResource() ? folder : nil
		finish(.folder(folder.path(percentEncoded: false)))
	}

	func documentPickerWasCancelled(_ controller: UIDocumentPickerViewController) {
		finish(.none(.cancelled))
	}

	private func finish(_ choice: FolderChoice) {
		if Self.shown === self {
			Self.shown = nil
		}

		answer(choice)
	}
}
#endif
