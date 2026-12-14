import CYRMetal
import Foundation
import Testing

// The engine reaches the renderer only through the C functions, so the C API tests call them as the engine does: with
// handles, and reading the context's reports as text.

/// The Swift package's folder, which holds its sources, its tests and the engine's shaders.
let packageRoot = URL(fileURLWithPath: #filePath)
	.deletingLastPathComponent()
	.deletingLastPathComponent()
	.deletingLastPathComponent()

/// The engine's shaders, in the repository beside the sources that use them.
let repositoryShaders = packageRoot.appendingPathComponent("Shaders").path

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

/// Runs `body` with a texture made through the C API, and destroys the texture after.
func withTexture(_ context: OpaquePointer, _ body: (OpaquePointer) throws -> Void) throws {
	let texture = try #require(yrm_texture_create(context))
	defer { yrm_texture_destroy(context, texture) }

	try body(texture)
}

/// A 2 × 2 BGRA texture's bytes, each different, so a readback that swaps or drops texels shows.
let twoByTwoTexels = (1...16).map { UInt8($0) }

/// Runs `body` with a 2 × 2 texture holding `twoByTwoTexels`, made and written through the C API, and destroys it after.
func withWrittenTexture(_ context: OpaquePointer, _ body: (OpaquePointer) throws -> Void) throws {
	try withTexture(context) { texture in
		yrm_texture_set_data(context, texture, twoByTwoTexels, 2, 2)
		try body(texture)
	}
}

/// The texture's size, as the engine reads it.
func size(of texture: OpaquePointer, in context: OpaquePointer) -> (width: Int32, height: Int32) {
	var width: Int32 = 0
	var height: Int32 = 0
	yrm_texture_size(context, texture, &width, &height)
	return (width, height)
}

/// Reads `texture` back into `capacity` bytes as the engine does: the bytes, or nil and why the read was refused.
func readBack(_ context: OpaquePointer, _ texture: OpaquePointer, capacity: Int) -> (bytes: [UInt8]?, refusal: String) {
	var bytes = [UInt8](repeating: 0, count: capacity)
	var error = [CChar](repeating: 0, count: 256)
	let read = bytes.withUnsafeMutableBufferPointer { bgra in
		error.withUnsafeMutableBufferPointer {
			yrm_texture_get_data(context, texture, bgra.baseAddress, Int32(bgra.count), $0.baseAddress, Int32($0.count))
		}
	}
	return (read ? bytes : nil, text(of: error))
}
