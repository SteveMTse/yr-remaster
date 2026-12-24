import CYRServices
import Foundation
import Testing
@testable import YRServices

/// The folders that the player gives the game, through the C API that the host calls.
struct FoldersTests {
	@Test
	func downloadsAFileThatIsOnTheDevice() throws {
		let file = FileManager.default.temporaryDirectory.appendingPathComponent(UUID().uuidString)
		try Data("the game".utf8).write(to: file)
		defer { try? FileManager.default.removeItem(at: file) }

		#expect(yrs_download(file.path) == 0)
	}

	@Test
	func leavesAPathWithNoFileToTheCaller() {
		let missing = FileManager.default.temporaryDirectory.appendingPathComponent(UUID().uuidString).path
		#expect(yrs_download(missing) == 0)
		#expect(!FileManager.default.fileExists(atPath: missing))
	}

	@Test
	func refusesToDownloadNoPath() {
		#expect(yrs_download(nil) == -1)
	}

	@Test @MainActor
	func refusesToDownloadOnTheMainThreadThatItWouldHoldUp() {
		#expect(yrs_download(FileManager.default.temporaryDirectory.path) == -2)
	}

	@Test(arguments: [0, 1])
	func writesAPathThatFits(spare: Int) {
		let path = "/Spiele/Größe/RA2"
		var buffer = [CChar](repeating: 1, count: path.utf8CString.count + spare)
		let code = buffer.withUnsafeMutableBufferPointer { buffer in
			Folders.write(path, to: buffer.baseAddress!, capacity: Int32(buffer.count))
		}

		#expect(code == .picked)
		#expect(buffer.withUnsafeBufferPointer { String(cString: $0.baseAddress!) } == path)
	}

	@Test
	func leavesTheBufferAloneForAPathThatDoesNotFit() {
		let path = "/Games/RA2"
		var buffer = [CChar](repeating: 1, count: path.utf8.count)
		let code = buffer.withUnsafeMutableBufferPointer { buffer in
			Folders.write(path, to: buffer.baseAddress!, capacity: Int32(buffer.count))
		}

		#expect(code == .tooLong)
		#expect(buffer.allSatisfy { $0 == 1 })
	}

	@Test
	func refusesNoBuffer() {
		var buffer = [CChar](repeating: 0, count: 16)
		#expect(yrs_pick_folder(nil, 16) == -1)
		#expect(yrs_pick_folder(&buffer, 0) == -1)
	}

	@Test @MainActor
	func refusesTheMainThreadThatThePickerShowsOn() {
		var buffer = [CChar](repeating: 0, count: 16)
		#expect(yrs_pick_folder(&buffer, 16) == -2)
	}

	#if os(macOS)
	@Test
	func reportsACancelOnTheMac() {
		var buffer = [CChar](repeating: 0, count: 16)
		#expect(yrs_pick_folder(&buffer, 16) == 1)
	}
	#endif
}
