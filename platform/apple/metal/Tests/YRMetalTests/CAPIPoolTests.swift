import Foundation
import Testing

/// Every C API function runs in an autorelease pool of its own: nothing drains one around the engine's
/// calls, so a function outside a pool would leak what Metal autoreleases, every frame (D-030).
struct CAPIPoolTests {
	@Test func everyFunctionRunsInItsOwnAutoreleasePool() throws {
		let header = try source("Sources", "CYRMetal", "include", "yrmetal.h")
		let implementation = try source("Sources", "YRMetal", "CAPI.swift")

		// The engine calls what the header declares, so the names come from it, read as build.sh reads them: a
		// function CAPI.swift lacks or spells differently can't slip past.
		let names = Set(header.joined(separator: "\n").matches(of: /yrm_[a-z0-9_]*\(/).map { String($0.output.dropLast()) })

		var missing: [String] = []
		var undrained: [String] = []
		for name in names.sorted() {
			let declaration = "@c @implementation public func \(name)("
			guard let start = implementation.firstIndex(where: { $0.hasPrefix(declaration) }) else {
				missing.append(name)
				continue
			}

			if !runsInOnePool(implementation, from: start) {
				undrained.append(name)
			}
		}

		#expect(names.count >= 38)
		#expect(missing.isEmpty, "the header declares these, but CAPI.swift doesn't implement them: \(missing)")
		#expect(undrained.isEmpty, "these C API functions don't run all of their body in a pool: \(undrained)")
	}

	/// Whether the function declared at line `start` runs its whole body in one pool: the body opens the pool,
	/// every line up to the pool's closing one is inside it, and the function ends right after.
	private func runsInOnePool(_ lines: [Substring], from start: Int) -> Bool {
		guard let signatureEnd = lines[start...].firstIndex(where: { $0.hasSuffix("{") }),
			let end = lines[(signatureEnd + 1)...].firstIndex(of: "}") else {
			return false
		}

		let body = lines[(signatureEnd + 1)..<end]
		guard let opening = body.first, opening == "\tdrained {" || opening == "\treturn drained {",
			body.last == "\t}" else {
			return false
		}

		return body.dropFirst().dropLast().allSatisfy { $0.isEmpty || $0.hasPrefix("\t\t") }
	}

	/// A file of the package, as its lines, empty ones kept.
	private func source(_ components: String...) throws -> [Substring] {
		let package = URL(fileURLWithPath: #filePath)
			.deletingLastPathComponent()
			.deletingLastPathComponent()
			.deletingLastPathComponent()
		let file = components.reduce(package) { $0.appendingPathComponent($1) }
		return try String(contentsOf: file, encoding: .utf8).split(separator: "\n", omittingEmptySubsequences: false)
	}
}
