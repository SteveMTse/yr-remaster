import CYRMetal
import Testing

// The vertex writes the renderer skips. None of the engine's own writes is one of these, so a report names a bug on
// the engine's side, and the buffer keeps the vertices it held.

/// Runs `body` with a buffer of six of the test program's vertices, made through the C API and destroyed after.
private func withVertexBuffer(_ context: OpaquePointer, _ body: (OpaquePointer) throws -> Void) throws {
	let buffer = try #require(yrm_vertex_buffer_create(context, Int32(TestShaders.stride), 6))
	defer { yrm_vertex_buffer_destroy(context, buffer) }

	try body(buffer)
}

/// Vertices written past the end would land in memory the buffer doesn't own.
@Test func aVertexWritePastTheEndIsRefused() throws {
	try withContext { context in
		try withVertexBuffer(context) { buffer in
			yrm_vertex_buffer_write(context, buffer, 0, [Float](repeating: 0, count: 7 * 8), 7)
			#expect(nextMessage(context) == "a vertex write reaching past the end of its buffer was skipped")
		}
	}
}

/// A write from a negative vertex would land before the buffer's memory.
@Test func aVertexWriteFromBeforeTheStartIsRefused() throws {
	try withContext { context in
		try withVertexBuffer(context) { buffer in
			yrm_vertex_buffer_write(context, buffer, -1, [Float](repeating: 0, count: 8), 1)
			#expect(nextMessage(context) == "a vertex write reaching past the end of its buffer was skipped")
		}
	}
}

/// Vertices missing for a real count would be read from memory that isn't there.
@Test func aVertexWriteWithoutVerticesIsRefused() throws {
	try withContext { context in
		try withVertexBuffer(context) { buffer in
			yrm_vertex_buffer_write(context, buffer, 0, nil, 6)
			#expect(nextMessage(context) == "a vertex write without vertices was skipped")
		}
	}
}

/// C# pins an empty array as NULL, so a write of no vertices without data is the engine writing nothing, not a bug.
@Test func anEmptyVertexWriteIsAccepted() throws {
	try withContext { context in
		try withVertexBuffer(context) { buffer in
			yrm_vertex_buffer_write(context, buffer, 0, nil, 0)
			#expect(nextMessage(context) == nil)
		}
	}
}

/// A refused write must leave every vertex as it was, not write the part that fits.
@Test func aRefusedVertexWriteLeavesTheVerticesAsTheyWere() throws {
	try withFrame { context, shader, framebuffer in
		try withVertexBuffer(context) { buffer in
			let kept = GPURig.quad(left: -1, bottom: -1, right: 1, top: 1, color: red)
			let overrun = GPURig.quad(left: -1, bottom: -1, right: 1, top: 1, color: blue)
				+ Array(repeating: 0, count: 8)
			yrm_vertex_buffer_write(context, buffer, 0, kept, 6)
			yrm_vertex_buffer_write(context, buffer, 0, overrun, 7)
			#expect(nextMessage(context) == "a vertex write reaching past the end of its buffer was skipped")

			var call = drawCall(shader, buffer, count: 6)
			yrm_draw(context, &call)
			let drawn = try pixels(context, ofFramebuffer: framebuffer)
			#expect(drawn == filled(redPixel))
		}
	}
}
