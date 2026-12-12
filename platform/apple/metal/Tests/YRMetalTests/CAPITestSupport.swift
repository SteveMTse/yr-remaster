import CYRMetal
import Foundation
import Testing

// The engine reaches the renderer only through the C functions, so the C API tests call them as the engine does: with
// handles, and reading the context's reports as text.

/// The engine's shaders, in the repository beside the sources that use them.
let repositoryShaders = URL(fileURLWithPath: #filePath)
	.deletingLastPathComponent()
	.deletingLastPathComponent()
	.deletingLastPathComponent()
	.appendingPathComponent("Shaders")
	.path

/// Runs `body` with a context made through the C API on the shaders in `shaderDirectory`, and destroys the context
/// after.
func withContext(shaderDirectory: String = repositoryShaders, _ body: (OpaquePointer) throws -> Void) throws {
	var error = [CChar](repeating: 0, count: 512)
	let made = error.withUnsafeMutableBufferPointer {
		yrm_context_create(nil, shaderDirectory, $0.baseAddress, Int32($0.count))
	}
	let context = try #require(made, "no context: \(text(of: error))")
	defer { yrm_context_destroy(context) }

	try body(context)
}

/// The oldest report the engine hasn't read yet, read as the engine reads it; nil when there is none.
func nextMessage(_ context: OpaquePointer) -> String? {
	var buffer = [CChar](repeating: 0, count: 512)
	let length = buffer.withUnsafeMutableBufferPointer {
		yrm_context_next_message(context, $0.baseAddress, Int32($0.count))
	}
	return length == 0 ? nil : text(of: buffer)
}

/// The C text in `buffer`, up to its first NUL.
func text(of buffer: [CChar]) -> String {
	String(decoding: buffer.prefix { $0 != 0 }.map { UInt8(bitPattern: $0) }, as: UTF8.self)
}
