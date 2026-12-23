import CYRServices
import Foundation
import Testing
@testable import YRServices

/// The mark that keeps the game's files out of backups, through the C API that the host calls.
struct BackupsTests {
	@Test
	func marksAFolder() throws {
		let folder = FileManager.default.temporaryDirectory.appendingPathComponent(UUID().uuidString, isDirectory: true)
		try FileManager.default.createDirectory(at: folder, withIntermediateDirectories: false)
		defer { try? FileManager.default.removeItem(at: folder) }

		#expect(yrs_exclude_from_backup(folder.path) == 0)
		let values = try folder.resourceValues(forKeys: [.isExcludedFromBackupKey])
		#expect(values.isExcludedFromBackup == true)
	}

	@Test
	func refusesAPathWhereNothingIs() {
		let missing = FileManager.default.temporaryDirectory.appendingPathComponent(UUID().uuidString).path
		#expect(yrs_exclude_from_backup(missing) != 0)
	}

	@Test
	func refusesNoPath() {
		#expect(yrs_exclude_from_backup(nil) == -1)
	}
}
