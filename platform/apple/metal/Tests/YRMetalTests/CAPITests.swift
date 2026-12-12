import CYRMetal
import Foundation
import Testing
@testable import YRMetal

// The engine reaches the renderer only through these C functions, so these tests call them as the
// engine does: with handles, and reading the context's reports as text.

/// Runs `body` with a context made through the C API, and destroys the context after.
private func withContext(_ body: (OpaquePointer) throws -> Void) throws {
	let shaders = URL(fileURLWithPath: #filePath)
		.deletingLastPathComponent()
		.deletingLastPathComponent()
		.deletingLastPathComponent()
		.appendingPathComponent("Shaders")
		.path
	var error = [CChar](repeating: 0, count: 512)
	let made = error.withUnsafeMutableBufferPointer { yrm_context_create(nil, shaders, $0.baseAddress, Int32($0.count)) }
	let context = try #require(made, "no context: \(String(decoding: error.prefix { $0 != 0 }.map { UInt8(bitPattern: $0) }, as: UTF8.self))")
	defer { yrm_context_destroy(context) }

	try body(context)
}

/// The oldest report the engine hasn't read yet, read as the engine reads it; nil when there is none.
private func nextMessage(_ context: OpaquePointer) -> String? {
	var buffer = [CChar](repeating: 0, count: 512)
	let length = buffer.withUnsafeMutableBufferPointer { yrm_context_next_message(context, $0.baseAddress, Int32($0.count)) }
	return length == 0 ? nil : String(decoding: buffer.prefix(Int(length)).map { UInt8(bitPattern: $0) }, as: UTF8.self)
}

/// The refusals below must come from bad requests only: a good one is made and leaves no report.
@Test func aVertexBufferOfSomeVerticesIsMadeWithoutAReport() throws {
	try withContext { context in
		let buffer = try #require(yrm_vertex_buffer_create(context, 16, 4))
		yrm_vertex_buffer_destroy(context, buffer)
		#expect(nextMessage(context) == nil)
	}
}

/// A buffer with no room for vertices would be a handle the engine cannot use, so the request is refused.
@Test func aVertexBufferOfNoVerticesIsRefused() throws {
	try withContext { context in
		#expect(yrm_vertex_buffer_create(context, 0, 10) == nil)
		#expect(nextMessage(context) == "a vertex buffer of 0 \u{D7} 10 vertices was asked for; none was made")
	}
}

/// An index buffer with no indices would leave the engine drawing nothing, so the request is refused.
@Test func anIndexBufferOfNoIndicesIsRefused() throws {
	try withContext { context in
		#expect(yrm_index_buffer_create(context, nil, 0) == nil)
		#expect(nextMessage(context) == "an index buffer of 0 indices was asked for; none was made")
	}
}

/// A NULL handle passed every frame must not flood the log: the first is reported by name, the rest not.
@Test func aNullHandleIsSkippedAndReportedOnce() throws {
	try withContext { context in
		yrm_vertex_buffer_write(context, nil, 0, nil, 0)
		yrm_texture_destroy(context, nil)
		#expect(nextMessage(context) == "yrm_vertex_buffer_write got a NULL handle; the call was skipped")
		#expect(nextMessage(context) == nil)
	}
}

/// Without a context there is nothing to report to, so every call has to be ignored quietly.
@Test func aNullContextIsIgnored() {
	#expect(yrm_texture_create(nil) == nil)
	#expect(yrm_vertex_buffer_create(nil, 16, 4) == nil)
	#expect(yrm_context_next_message(nil, nil, 0) == 0)
}
