import CYRMetal
import Testing

// The texture writes the renderer skips. None of the engine's own writes is one of these, so a report names a bug on
// the engine's side, and the texture keeps what it held.

/// The GPU draws a framebuffer's colour, so texels written over it from the CPU would race those draws.
@Test func aWriteIntoAFramebuffersTextureIsRefused() throws {
	try withContext { context in
		let framebuffer = try #require(yrm_framebuffer_create(context, 2, 2, 0, 0, 0, 1))
		defer { yrm_framebuffer_destroy(context, framebuffer) }

		let texture = try #require(yrm_framebuffer_texture(context, framebuffer))
		yrm_texture_set_data(context, texture, twoByTwoTexels, 2, 2)
		#expect(nextMessage(context) == "a write to a framebuffer's texture was skipped; only the GPU draws into it")
		#expect(size(of: texture, in: context) == (2, 2))
	}
}

/// A negative size describes no texels at all, and the sprites the texture holds must survive the bad write.
@Test func aWriteOfANegativeSizeIsRefused() throws {
	try withContext { context in
		try withWrittenTexture(context) { texture in
			yrm_texture_set_data(context, texture, nil, -1, 2)
			#expect(nextMessage(context) == "a texture write with a negative size was skipped")
			#expect(readBack(context, texture, capacity: twoByTwoTexels.count).bytes == twoByTwoTexels)
		}
	}
}

/// Texels missing for a real size would be read from memory that isn't there.
@Test func aWriteWithoutTexelsIsRefused() throws {
	try withContext { context in
		try withWrittenTexture(context) { texture in
			yrm_texture_set_data(context, texture, nil, 2, 2)
			#expect(nextMessage(context) == "a texture write without texels was skipped")
			#expect(readBack(context, texture, capacity: twoByTwoTexels.count).bytes == twoByTwoTexels)
		}
	}
}

/// C# pins an empty array as NULL, so a write of nothing without texels is the engine emptying a texture, not a bug.
@Test func anEmptyWriteWithoutTexelsIsAccepted() throws {
	try withContext { context in
		try withWrittenTexture(context) { texture in
			yrm_texture_set_data(context, texture, nil, 0, 0)
			#expect(nextMessage(context) == nil)
			#expect(size(of: texture, in: context) == (0, 0))
		}
	}
}
