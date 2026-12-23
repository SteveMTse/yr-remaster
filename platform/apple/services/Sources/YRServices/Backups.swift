import Foundation

/// Keeps files out of iCloud's and the Mac's backups of the app (yrservices.h). The game's archives are the
/// player's own copy, installed from their game: a backup would only copy them again.
enum Backups {
	/// Marks the file or folder at `path`, and so everything a folder holds, as kept out of backups. Throws
	/// Foundation's error when the file system refuses, as for a path where nothing is.
	static func exclude(_ path: String) throws {
		var url = URL(fileURLWithPath: path)
		var values = URLResourceValues()
		values.isExcludedFromBackup = true
		try url.setResourceValues(values)
	}
}
