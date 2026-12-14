import CYRMetal
import Testing

// The engine binds one target at a time, its framebuffers or the window, as OpenGL does. These contexts have no
// window, so what is drawn to it goes nowhere.

/// The engine binds the window after drawing into a framebuffer whose texture the frame may then sample, so draws
/// after that bind must not land in the framebuffer.
@Test func drawsAfterBindingTheWindowDoNotReachTheFramebuffer() throws {
	try withFrame { context, shader, framebuffer in
		yrm_bind_window(context)
		try drawQuad(context, shader, color: red)

		#expect(nextMessage(context) == nil)
		let drawn = try pixels(context, ofFramebuffer: framebuffer)
		#expect(drawn == filled(blackPixel))
	}
}

/// Destroying the bound framebuffer makes the window the target, as deleting a bound OpenGL framebuffer does, so
/// nothing later reaches the destroyed one.
@Test func destroyingTheBoundFramebufferBindsTheWindow() throws {
	try withFrame { context, _, _ in
		let other = try #require(yrm_framebuffer_create(context, Int32(side), Int32(side), 0, 0, 0, 1))
		yrm_bind_framebuffer(context, other)
		yrm_framebuffer_destroy(context, other)

		try withWrittenTexture(context) { texture in
			yrm_texture_copy_from_target(context, texture, 0, 0, 2, 2)
			#expect(nextMessage(context) == "copies come from framebuffers; one from the window was skipped")
		}
	}
}
