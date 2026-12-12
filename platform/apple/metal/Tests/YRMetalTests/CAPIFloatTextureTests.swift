import CYRMetal
import Testing

// The engine uploads its palettes as float textures, through these C functions.

/// Runs `body` with a texture made through the C API, and destroys the texture after.
private func withTexture(_ context: OpaquePointer, _ body: (OpaquePointer) throws -> Void) throws {
	let texture = try #require(yrm_texture_create(context))
	defer { yrm_texture_destroy(context, texture) }

	try body(texture)
}

/// The texture's size, as the engine reads it.
private func size(of texture: OpaquePointer, in context: OpaquePointer) -> (width: Int32, height: Int32) {
	var width: Int32 = 0
	var height: Int32 = 0
	yrm_texture_size(context, texture, &width, &height)
	return (width, height)
}

/// The engine sizes its palette sheet from the texture, so a float write must give the texture the size written.
@Test func aFloatWriteGivesTheTextureItsSize() throws {
	try withContext { context in
		try withTexture(context) { texture in
			yrm_texture_set_float_data(context, texture, [Float](repeating: 0, count: 8), 2, 1)
			#expect(size(of: texture, in: context) == (2, 1))
			#expect(nextMessage(context) == nil)
		}
	}
}

/// Float texels read as BGRA bytes would be garbage the engine trusts, so a float texture's readback is refused,
/// with the reason.
@Test func aFloatTextureIsNotReadBack() throws {
	try withContext { context in
		try withTexture(context) { texture in
			yrm_texture_set_float_data(context, texture, [Float](repeating: 0, count: 4), 1, 1)
			var bgra = [UInt8](repeating: 0, count: 4)
			var error = [CChar](repeating: 0, count: 256)
			#expect(!yrm_texture_get_data(context, texture, &bgra, Int32(bgra.count), &error, Int32(error.count)))
			#expect(text(of: error) == "only BGRA textures can be read back")
		}
	}
}

/// A palette lost by the engine must neither crash the game nor go unnoticed.
@Test func aFloatWriteToANullTextureIsReported() throws {
	try withContext { context in
		yrm_texture_set_float_data(context, nil, nil, 0, 0)
		#expect(nextMessage(context) == "yrm_texture_set_float_data got a NULL handle; the call was skipped")
	}
}

/// Each write replaces the whole texture, as OpenGL's does, so a smaller palette after a larger one leaves the
/// smaller size.
@Test func aLaterFloatWriteReplacesTheSize() throws {
	try withContext { context in
		try withTexture(context) { texture in
			yrm_texture_set_float_data(context, texture, [Float](repeating: 0, count: 16), 2, 2)
			yrm_texture_set_float_data(context, texture, [Float](repeating: 0, count: 4), 1, 1)
			#expect(size(of: texture, in: context) == (1, 1))
		}
	}
}
