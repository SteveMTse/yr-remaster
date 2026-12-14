import CYRMetal
import Testing

// The copies into a texture the renderer skips. None of the engine's own copies is one of these, so a report names a
// bug on the engine's side, and the texture keeps what it held.

/// Copies read the bound framebuffer, as glCopyTexImage2D does, and the window's drawable isn't one.
@Test func aCopyWhileTheWindowIsBoundIsRefused() throws {
	try withContext { context in
		try withWrittenTexture(context) { texture in
			yrm_texture_copy_from_target(context, texture, 0, 0, 2, 2)
			#expect(nextMessage(context) == "copies come from framebuffers; one from the window was skipped")
			#expect(readBack(context, texture, capacity: twoByTwoTexels.count).bytes == twoByTwoTexels)
		}
	}
}

/// The GPU draws a framebuffer's colour, so a copy over it would race those draws.
@Test func aCopyIntoAFramebuffersTextureIsRefused() throws {
	try withFrame { context, _, _ in
		let other = try #require(yrm_framebuffer_create(context, 2, 2, 0, 0, 0, 1))
		defer { yrm_framebuffer_destroy(context, other) }

		let texture = try #require(yrm_framebuffer_texture(context, other))
		yrm_texture_copy_from_target(context, texture, 0, 0, 2, 2)
		#expect(nextMessage(context) == "a copy into a framebuffer's texture, or of no pixels, was skipped")
	}
}

/// The engine never copies nothing, so a copy of no pixels is a bug to name, and the texture keeps its texels.
@Test func aCopyOfNoPixelsIsRefused() throws {
	try withFrame { context, _, _ in
		try withWrittenTexture(context) { texture in
			yrm_texture_copy_from_target(context, texture, 0, 0, 0, 2)
			#expect(nextMessage(context) == "a copy into a framebuffer's texture, or of no pixels, was skipped")
			#expect(readBack(context, texture, capacity: twoByTwoTexels.count).bytes == twoByTwoTexels)
		}
	}
}

/// A rectangle wholly outside the framebuffer has no pixels to copy, however large it is.
@Test func aCopyFromOutsideTheFramebufferIsRefused() throws {
	try withFrame { context, _, _ in
		try withWrittenTexture(context) { texture in
			yrm_texture_copy_from_target(context, texture, Int32(side), 0, 2, 2)
			#expect(nextMessage(context) == "a copy from outside the framebuffer was skipped")
			#expect(readBack(context, texture, capacity: twoByTwoTexels.count).bytes == twoByTwoTexels)
		}
	}
}
