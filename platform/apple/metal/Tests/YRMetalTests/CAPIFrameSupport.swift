import CYRMetal
import Foundation
import Testing
@testable import YRMetal

// What the frame tests share: a square framebuffer bound on a context of the test shaders, quads drawn into it, and
// its pixels read back, all through the C API as the engine does it.

let red = SIMD4<Float>(1, 0, 0, 1)
let green = SIMD4<Float>(0, 1, 0, 1)
let blue = SIMD4<Float>(0, 0, 1, 1)
let redPixel: [UInt8] = [255, 0, 0, 255]
let bluePixel: [UInt8] = [0, 0, 255, 255]
let blackPixel: [UInt8] = [0, 0, 0, 255]

/// The side of every test's square framebuffer, in pixels.
let side = 4

/// Makes a program of the test shaders through the C API as the engine does: `<vertexName>_vertex` and
/// `<fragmentName>_fragment`, fed `TestShaders.attributes`.
func makeTestShader(_ context: OpaquePointer, vertexName: String = "test", fragmentName: String = "test_solid") throws
	-> OpaquePointer {
	// The C attributes borrow their names, so the copies have to outlive the call.
	let names = TestShaders.attributes.map { strdup($0.name) }
	defer { names.forEach { free($0) } }

	let attributes = zip(TestShaders.attributes, names).map { attribute, name in
		yrm_vertex_attribute(name: name, type: attribute.type, components: Int32(attribute.components),
			offset: Int32(attribute.offset))
	}
	var error = [CChar](repeating: 0, count: 256)
	let shader = error.withUnsafeMutableBufferPointer {
		yrm_shader_create(context, vertexName, fragmentName, Int32(TestShaders.stride), attributes,
			Int32(attributes.count), $0.baseAddress, Int32($0.count))
	}
	return try #require(shader, "refused: \(text(of: error))")
}

/// Runs `body` with a context on the test shaders (and `extraSource`, as `TestShaders` takes it), the test program
/// and a bound framebuffer cleared to `clearColor`, all made through the C API and destroyed after.
func withFrame(extraSource: String? = nil, clearColor: SIMD4<Float> = SIMD4(0, 0, 0, 1),
	_ body: (_ context: OpaquePointer, _ shader: OpaquePointer, _ framebuffer: OpaquePointer) throws -> Void) throws {
	let shaders = try TestShaders(extraSource: extraSource)
	try withContext(shaderDirectory: shaders.folder.path) { context in
		let shader = try makeTestShader(context)
		defer { yrm_shader_destroy(context, shader) }

		let framebuffer = try #require(yrm_framebuffer_create(context, Int32(side), Int32(side), clearColor.x,
			clearColor.y, clearColor.z, clearColor.w))
		defer { yrm_framebuffer_destroy(context, framebuffer) }

		yrm_bind_framebuffer(context, framebuffer)
		try body(context, shader, framebuffer)
	}
}

/// A draw of the first `count` vertices of `vertices`, or of `indices`, with no uniforms or textures.
func drawCall(_ shader: OpaquePointer, _ vertices: OpaquePointer, indices: OpaquePointer? = nil, count: Int32)
	-> yrm_draw_call {
	yrm_draw_call(shader: shader, vertices: vertices, indices: indices, primitive: Int32(YRM_PRIMITIVE_TRIANGLE_LIST),
		first: 0, count: count, vertex_uniforms: nil, vertex_uniforms_size: 0, fragment_uniforms: nil,
		fragment_uniforms_size: 0, textures: nil, texture_count: 0)
}

/// Runs `body` with a vertex buffer holding `vertices`, and their count, made through the C API and destroyed after.
func withVertices(_ context: OpaquePointer, _ vertices: [Float],
	_ body: (_ buffer: OpaquePointer, _ count: Int32) throws -> Void) throws {
	let count = Int32(vertices.count / GPURig.floatsPerVertex)
	let buffer = try #require(yrm_vertex_buffer_create(context, Int32(TestShaders.stride), count))
	defer { yrm_vertex_buffer_destroy(context, buffer) }

	yrm_vertex_buffer_write(context, buffer, 0, vertices, count)
	try body(buffer, count)
}

/// Draws `vertices` through a vertex buffer made for them, as the engine does: every vertex, or the first `count` of
/// `indices`.
func draw(_ context: OpaquePointer, _ shader: OpaquePointer, _ vertices: [Float], indices: OpaquePointer? = nil,
	count: Int32? = nil) throws {
	try withVertices(context, vertices) { buffer, vertexCount in
		var call = drawCall(shader, buffer, indices: indices, count: count ?? vertexCount)
		yrm_draw(context, &call)
	}
}

/// Draws a quad over the whole target in `color` at depth `z`: every vertex, or the first `count` of `indices`.
func drawQuad(_ context: OpaquePointer, _ shader: OpaquePointer, color: SIMD4<Float>, z: Float = 0,
	indices: OpaquePointer? = nil, count: Int32? = nil) throws {
	let quad = GPURig.quad(left: -1, bottom: -1, right: 1, top: 1, z: z, color: color)
	try draw(context, shader, quad, indices: indices, count: count)
}

/// Reads `texture` back as the engine does, as rows of `[R, G, B, A]` pixels, row 0 (OpenGL's bottom row) first.
func pixels(_ context: OpaquePointer, of texture: OpaquePointer) throws -> [[[UInt8]]] {
	var bgra = [UInt8](repeating: 0, count: side * side * 4)
	var error = [CChar](repeating: 0, count: 256)
	let read = yrm_texture_get_data(context, texture, &bgra, Int32(bgra.count), &error, Int32(error.count))
	try #require(read, "no pixels: \(text(of: error))")

	let pixels = stride(from: 0, to: bgra.count, by: 4).map { [bgra[$0 + 2], bgra[$0 + 1], bgra[$0], bgra[$0 + 3]] }
	return stride(from: 0, to: pixels.count, by: side).map { Array(pixels[$0..<$0 + side]) }
}

/// The pixels of the framebuffer's colour texture, read through the C API.
func pixels(_ context: OpaquePointer, ofFramebuffer framebuffer: OpaquePointer) throws -> [[[UInt8]]] {
	try pixels(context, of: try #require(yrm_framebuffer_texture(context, framebuffer)))
}

/// A whole target of `pixel`.
func filled(_ pixel: [UInt8]) -> [[[UInt8]]] {
	Array(repeating: Array(repeating: pixel, count: side), count: side)
}
