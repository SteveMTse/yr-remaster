import CYRMetal
import Testing

/// The engine draws nearly every sprite alpha-blended over what a pass drew before, so a draw after the blend mode
/// changes within a pass must blend with the target through a pipeline of that mode. Its colours are premultiplied,
/// so half-transparent red is (0.5, 0, 0, 0.5).
@Test func aDrawAfterTheBlendModeChangesBlendsWithWhatThePassDrew() throws {
	try withFrame { context, shader, framebuffer in
		try drawQuad(context, shader, color: blue)
		yrm_set_blend_mode(context, Int32(YRM_BLEND_ALPHA))
		try drawQuad(context, shader, color: SIMD4(0.5, 0, 0, 0.5))

		#expect(nextMessage(context) == nil)
		let drawn = try pixels(context, ofFramebuffer: framebuffer)
		let halfway = 127...128
		#expect(drawn.allSatisfy { row in
			row.allSatisfy { halfway.contains(Int($0[0])) && $0[1] == 0 && halfway.contains(Int($0[2])) }
		})
	}
}
