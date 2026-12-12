import CYRMetal
import Foundation
import Testing
@testable import YRMetal

// Whole frames drawn through the C API alone, as the engine draws them, and judged by the pixels read back.

private let red = SIMD4<Float>(1, 0, 0, 1)
private let green = SIMD4<Float>(0, 1, 0, 1)
private let blue = SIMD4<Float>(0, 0, 1, 1)
private let redPixel: [UInt8] = [255, 0, 0, 255]
private let bluePixel: [UInt8] = [0, 0, 255, 255]
private let blackPixel: [UInt8] = [0, 0, 0, 255]

/// The side of every test's square framebuffer, in pixels.
private let side = 4

/// Makes the test program through the C API as the engine does: its vertex function `test`, and `fragmentName`.
private func makeTestShader(_ context: OpaquePointer, fragmentName: String = "test_solid") throws -> OpaquePointer {
	// The C attributes borrow their names, so the copies have to outlive the call.
	let names = TestShaders.attributes.map { strdup($0.name) }
	defer { names.forEach { free($0) } }

	let attributes = zip(TestShaders.attributes, names).map { attribute, name in
		yrm_vertex_attribute(name: name, type: attribute.type, components: Int32(attribute.components),
			offset: Int32(attribute.offset))
	}
	var error = [CChar](repeating: 0, count: 256)
	let shader = error.withUnsafeMutableBufferPointer {
		yrm_shader_create(context, "test", fragmentName, Int32(TestShaders.stride), attributes, Int32(attributes.count),
			$0.baseAddress, Int32($0.count))
	}
	return try #require(shader, "refused: \(text(of: error))")
}

/// Runs `body` with a context on the test shaders, the test program and a bound framebuffer cleared to `clearColor`,
/// all made through the C API and destroyed after.
private func withFrame(clearColor: SIMD4<Float> = SIMD4(0, 0, 0, 1),
	_ body: (_ context: OpaquePointer, _ shader: OpaquePointer, _ framebuffer: OpaquePointer) throws -> Void) throws {
	let shaders = try TestShaders()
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

/// Draws a quad over the whole target in `color` at depth `z` through a vertex buffer made for it, as the engine does:
/// every vertex, or the first `count` of `indices`.
private func drawQuad(_ context: OpaquePointer, _ shader: OpaquePointer, color: SIMD4<Float>, z: Float = 0,
	indices: OpaquePointer? = nil, count: Int32? = nil) throws {
	let vertices = GPURig.quad(left: -1, bottom: -1, right: 1, top: 1, z: z, color: color)
	let vertexCount = Int32(vertices.count / GPURig.floatsPerVertex)
	let buffer = try #require(yrm_vertex_buffer_create(context, Int32(TestShaders.stride), vertexCount))
	defer { yrm_vertex_buffer_destroy(context, buffer) }

	yrm_vertex_buffer_write(context, buffer, 0, vertices, vertexCount)
	var call = yrm_draw_call(shader: shader, vertices: buffer, indices: indices,
		primitive: Int32(YRM_PRIMITIVE_TRIANGLE_LIST), first: 0, count: count ?? vertexCount, vertex_uniforms: nil,
		vertex_uniforms_size: 0, fragment_uniforms: nil, fragment_uniforms_size: 0, textures: nil, texture_count: 0)
	yrm_draw(context, &call)
}

/// Reads `texture` back as the engine does, as rows of `[R, G, B, A]` pixels, row 0 (OpenGL's bottom row) first.
private func pixels(_ context: OpaquePointer, of texture: OpaquePointer) throws -> [[[UInt8]]] {
	var bgra = [UInt8](repeating: 0, count: side * side * 4)
	var error = [CChar](repeating: 0, count: 256)
	let read = yrm_texture_get_data(context, texture, &bgra, Int32(bgra.count), &error, Int32(error.count))
	try #require(read, "no pixels: \(text(of: error))")

	let pixels = stride(from: 0, to: bgra.count, by: 4).map { [bgra[$0 + 2], bgra[$0 + 1], bgra[$0], bgra[$0 + 3]] }
	return stride(from: 0, to: pixels.count, by: side).map { Array(pixels[$0..<$0 + side]) }
}

/// The pixels of the framebuffer's colour texture, read through the C API.
private func pixels(_ context: OpaquePointer, ofFramebuffer framebuffer: OpaquePointer) throws -> [[[UInt8]]] {
	try pixels(context, of: try #require(yrm_framebuffer_texture(context, framebuffer)))
}

/// A whole target of `pixel`.
private func filled(_ pixel: [UInt8]) -> [[[UInt8]]] {
	Array(repeating: Array(repeating: pixel, count: side), count: side)
}

/// The engine draws only through these calls, so a frame drawn with them must reach its framebuffer's pixels, and be
/// counted as the perf graph reads it: one draw, then one frame once presented.
@Test func aFrameDrawnThroughTheCAPILandsInItsFramebuffer() throws {
	try withFrame { context, shader, framebuffer in
		try drawQuad(context, shader, color: red)
		#expect(try pixels(context, ofFramebuffer: framebuffer) == filled(redPixel))

		var stats = yrm_stats()
		yrm_context_stats(context, &stats)
		#expect(stats.draws == 1)

		yrm_present(context)
		yrm_context_stats(context, &stats)
		#expect(stats.frames == 1)
		#expect(nextMessage(context) == nil)
	}
}

/// The engine's widgets clip what they draw with a scissor in OpenGL's terms, from the bottom left, so one set through
/// the C API must keep a draw inside it.
@Test func theScissorSetThroughTheCAPILimitsADraw() throws {
	try withFrame { context, shader, framebuffer in
		yrm_set_scissor(context, 0, 0, 2, Int32(side))
		try drawQuad(context, shader, color: red)
		yrm_disable_scissor(context)

		let left = [redPixel, redPixel, blackPixel, blackPixel]
		#expect(try pixels(context, ofFramebuffer: framebuffer) == Array(repeating: left, count: side))
	}
}

/// With the depth test on, a fragment behind one already drawn must lose, and win once the engine turns the test off.
@Test func theDepthTestSetThroughTheCAPIRejectsFartherFragments() throws {
	try withFrame { context, shader, framebuffer in
		yrm_set_depth_test(context, true)
		try drawQuad(context, shader, color: red)
		try drawQuad(context, shader, color: green, z: 0.5)
		#expect(try pixels(context, ofFramebuffer: framebuffer) == filled(redPixel))

		yrm_set_depth_test(context, false)
		try drawQuad(context, shader, color: blue, z: 0.5)
		#expect(try pixels(context, ofFramebuffer: framebuffer) == filled(bluePixel))
	}
}

/// The engine draws batches through a shared index buffer, so an indexed draw must take only the indices it names.
@Test func anIndexedDrawThroughTheCAPIDrawsOnlyItsIndices() throws {
	try withFrame { context, shader, framebuffer in
		// The quad's second triangle, (left, bottom), (right, top), (left, top): a draw that ignored the indices and took
		// the first three vertices would fill the other half. Pixels on the diagonal are left out.
		let secondTriangle: [UInt32] = [3, 4, 5]
		let indices = try #require(yrm_index_buffer_create(context, secondTriangle, Int32(secondTriangle.count)))
		defer { yrm_index_buffer_destroy(context, indices) }

		try drawQuad(context, shader, color: red, indices: indices, count: Int32(secondTriangle.count))
		let drawn = try pixels(context, ofFramebuffer: framebuffer)
		#expect(drawn[side - 1][0] == redPixel)
		#expect(drawn[0][side - 1] == blackPixel)
	}
}

/// A copy of the bound framebuffer into a texture works as glCopyTexImage2D does, so the texture must take both the
/// pixels and the size copied.
@Test func aCopyFromTheBoundFramebufferReachesTheTexture() throws {
	try withFrame(clearColor: red) { context, _, _ in
		let texture = try #require(yrm_texture_create(context))
		defer { yrm_texture_destroy(context, texture) }

		yrm_texture_copy_from_target(context, texture, 0, 0, Int32(side), Int32(side))
		var width: Int32 = 0
		var height: Int32 = 0
		yrm_texture_size(context, texture, &width, &height)
		#expect(width == Int32(side) && height == Int32(side))
		#expect(try pixels(context, of: texture) == filled(redPixel))
		#expect(nextMessage(context) == nil)
	}
}

/// The engine passes its blend modes straight through, so one it doesn't have must be refused by name, not break the
/// frame.
@Test func anUnknownBlendModeIsRefusedThroughTheCAPI() throws {
	try withContext { context in
		yrm_set_blend_mode(context, 99)
		#expect(nextMessage(context) == "blend mode 99 isn't one of the engine's; the mode didn't change")

		yrm_set_blend_mode(context, Int32(YRM_BLEND_ALPHA))
		#expect(nextMessage(context) == nil)
	}
}
