import Foundation
import Testing

/// Every C API function runs in an autorelease pool of its own: the engine's game thread has no run
/// loop to drain one, so a function outside a pool would leak what Metal autoreleases, every frame.
struct CAPIPoolTests {
	@Test func everyFunctionRunsInItsOwnAutoreleasePool() throws {
		let source = URL(fileURLWithPath: #filePath)
			.deletingLastPathComponent()
			.deletingLastPathComponent()
			.deletingLastPathComponent()
			.appendingPathComponent("Sources")
			.appendingPathComponent("YRMetal")
			.appendingPathComponent("CAPI.swift")
		let lines = try String(contentsOf: source, encoding: .utf8).split(separator: "\n", omittingEmptySubsequences: false)
		let declaration = "@c @implementation public func "

		var found = 0
		var undrained: [String] = []
		for (start, line) in lines.enumerated() where line.hasPrefix(declaration) {
			found += 1
			let name = String(line.dropFirst(declaration.count).prefix { $0 != "(" })
			let signatureEnd = try #require(lines[start...].firstIndex { $0.trimmingCharacters(in: .whitespaces).hasSuffix("{") })
			let firstLine = signatureEnd + 1 < lines.count ? String(lines[signatureEnd + 1]) : ""
			if firstLine != "\tdrained {" && firstLine != "\treturn drained {" {
				undrained.append(name)
			}
		}

		#expect(found >= 38)
		#expect(undrained.isEmpty, "these C API functions don't run in a pool of their own: \(undrained)")
	}
}
