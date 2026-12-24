import Foundation

/// yrs_pick_folder's results (yrservices.h).
enum PickCode: Int32, Sendable {
	case picked = 0
	case cancelled = 1
	case noBuffer = -1
	case mainThread = -2
	case noWindow = -3
	case tooLong = -4
	case busy = -5
}

/// What the player gave the folder picker: a folder's path, or the code that says why there is none.
enum FolderChoice: Sendable {
	case folder(String)
	case none(PickCode)
}

/// The folders that the player gives the game, for the content installer (yrservices.h, D-289).
enum Folders {
	/// Writes `path`, NUL-ended, into the `capacity` bytes at `buffer`: `.picked`, or `.tooLong`, with the
	/// buffer untouched, when it doesn't fit.
	static func write(_ path: String, to buffer: UnsafeMutablePointer<CChar>, capacity: Int32) -> PickCode {
		let bytes = Array(path.utf8CString)
		guard bytes.count <= Int(capacity) else {
			return .tooLong
		}

		buffer.update(from: bytes, count: bytes.count)
		return .picked
	}

	/// Waits until the contents of the file at `path` are on the device. A coordinated read has the file's
	/// provider, such as iCloud Drive, download them first where they are only in its cloud, also for a file
	/// that the folder shows under another name until then. A path with no file is no error where the file
	/// system alone answers for it, though a provider may answer with an error of its own; the caller finds
	/// the file missing. Throws the provider's error when it can't download the file.
	static func download(_ path: String) throws {
		let file = URL(fileURLWithPath: path)
		var coordination: NSError?
		NSFileCoordinator().coordinate(readingItemAt: file, options: [], error: &coordination) { _ in }
		if let coordination {
			throw coordination
		}
	}
}
