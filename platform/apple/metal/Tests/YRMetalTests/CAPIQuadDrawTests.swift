import CYRMetal
import Testing

// The engine draws sprites as quads: four corners each, through one index buffer shared by every batch, which the
// renderer recognises so that a draw reads only the corners of the quads it names.

/// The four corners of a quad from `left` to `right`, bottom to top of the target, in the order the shared indices
/// take them.
private func corners(left: Float, right: Float, color: SIMD4<Float>) -> [Float] {
	[(left, -1), (right, -1), (right, 1), (left, 1)].flatMap { (x: Float, y: Float) in
		[x, y, 0, 1, color.x, color.y, color.z, color.w]
	}
}

/// The shared indices of the first two quads, as the engine's quad index buffer starts.
private let twoQuads: [UInt32] = [0, 1, 2, 2, 3, 0, 4, 5, 6, 6, 7, 4]

/// Runs `body` with a vertex buffer holding `vertices` and an index buffer of `twoQuads`, both made through the C API
/// and destroyed after.
private func withQuads(_ context: OpaquePointer, _ vertices: [Float],
	_ body: (_ vertices: OpaquePointer, _ indices: OpaquePointer) throws -> Void) throws {
	let count = Int32(vertices.count / GPURig.floatsPerVertex)
	let vertexBuffer = try #require(yrm_vertex_buffer_create(context, Int32(TestShaders.stride), count))
	defer { yrm_vertex_buffer_destroy(context, vertexBuffer) }

	yrm_vertex_buffer_write(context, vertexBuffer, 0, vertices, count)
	let indexBuffer = try #require(yrm_index_buffer_create(context, twoQuads, Int32(twoQuads.count)))
	defer { yrm_index_buffer_destroy(context, indexBuffer) }

	try body(vertexBuffer, indexBuffer)
}

/// Every sprite batch is drawn this way, so a quad must take its corners from the shared indices.
@Test func aQuadDrawTakesItsCornersFromTheSharedIndices() throws {
	try withFrame { context, shader, framebuffer in
		try withQuads(context, corners(left: -1, right: 1, color: red)) { vertices, indices in
			var call = drawCall(shader, vertices, indices: indices, count: 6)
			yrm_draw(context, &call)
		}

		#expect(nextMessage(context) == nil)
		let drawn = try pixels(context, ofFramebuffer: framebuffer)
		#expect(drawn == filled(redPixel))
	}
}

/// A batch drawn from the middle of the shared indices must start at its own quad, not the buffer's first.
@Test func aQuadDrawFromALaterQuadDrawsOnlyThatQuad() throws {
	try withFrame { context, shader, framebuffer in
		let vertices = corners(left: -1, right: 0, color: red) + corners(left: 0, right: 1, color: blue)
		try withQuads(context, vertices) { vertices, indices in
			var call = drawCall(shader, vertices, indices: indices, count: 6)
			call.first = 6
			yrm_draw(context, &call)
		}

		#expect(nextMessage(context) == nil)
		let drawn = try pixels(context, ofFramebuffer: framebuffer)
		#expect(drawn == Array(repeating: [blackPixel, blackPixel, bluePixel, bluePixel], count: side))
	}
}

/// The shared indices outnumber any batch's quads, so a draw naming quads its buffer lacks would read past its end.
@Test func aQuadDrawPastItsVerticesIsSkipped() throws {
	try withFrame { context, shader, framebuffer in
		try withQuads(context, corners(left: -1, right: 1, color: red)) { vertices, indices in
			var call = drawCall(shader, vertices, indices: indices, count: Int32(twoQuads.count))
			yrm_draw(context, &call)
		}

		#expect(nextMessage(context) == "a draw reaching past the end of its buffer was skipped")
		let drawn = try pixels(context, ofFramebuffer: framebuffer)
		#expect(drawn == filled(blackPixel))
	}
}
