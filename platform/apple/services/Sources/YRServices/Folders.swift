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
	/// provider, such as iCloud Drive, download them first where they are only in its cloud. Throws the
	/// provider's error when it can't, or Foundation's when no file is at `path`.
	static func download(_ path: String) throws {
		var coordination: NSError?
		var reading: (any Error)?
		let file = URL(fileURLWithPath: path)
		NSFileCoordinator().coordinate(readingItemAt: file, options: [], error: &coordination) { file in
			do {
				_ = try file.checkResourceIsReachable()
			} catch {
				reading = error
			}
		}

		if let error = coordination ?? reading {
			throw error
		}
	}
}
