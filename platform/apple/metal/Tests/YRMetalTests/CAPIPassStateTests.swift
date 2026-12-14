import CYRMetal
import Testing

// A pass sets only the state a draw changes (D-031), so every change the engine makes between draws of one pass must
// still reach the draw after it.

/// The engine resizes the scissor between draws of one pass, often from the same corner, so the next draw must be
/// clipped to the new size, not the old one.
@Test func aScissorGrownBetweenDrawsLetsTheNextDrawThrough() throws {
	try withFrame { context, shader, framebuffer in
		yrm_set_scissor(context, 0, 0, 2, 2)
		try drawQuad(context, shader, color: red)
		yrm_set_scissor(context, 0, 0, Int32(side), Int32(side))
		try drawQuad(context, shader, color: blue)

		#expect(nextMessage(context) == nil)
		let drawn = try pixels(context, ofFramebuffer: framebuffer)
		#expect(drawn == filled(bluePixel))
	}
}

/// The engine turns the scissor off between draws of one pass, so the next draw must reach the whole target.
@Test func aScissorTurnedOffBetweenDrawsLetsTheNextDrawThrough() throws {
	try withFrame { context, shader, framebuffer in
		yrm_set_scissor(context, 0, 0, 2, 2)
		try drawQuad(context, shader, color: red)
		yrm_disable_scissor(context)
		try drawQuad(context, shader, color: blue)

		#expect(nextMessage(context) == nil)
		let drawn = try pixels(context, ofFramebuffer: framebuffer)
		#expect(drawn == filled(bluePixel))
	}
}
