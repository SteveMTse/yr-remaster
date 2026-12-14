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

/// The engine sets a sheet's filter for the sprites it draws next, between draws of one pass, so the next draw must
/// sample through the new filter. Both draws sample a quarter of the way from a black texel's centre to a white one's,
/// which nearest filtering gives as black and linear filtering as a quarter of white.
@Test func aFilterChangedBetweenDrawsReachesTheNextDraw() throws {
	try withFrame { context, _, framebuffer in
		let shader = try makeTestShader(context, fragmentName: "test_textured")
		defer { yrm_shader_destroy(context, shader) }

		let texture = try #require(yrm_texture_create(context))
		defer { yrm_texture_destroy(context, texture) }

		let blackThenWhite: [UInt8] = [0, 0, 0, 255, 255, 255, 255, 255]
		yrm_texture_set_data(context, texture, blackThenWhite, 2, 1)
		let quarterAcross = SIMD4<Float>(0.375, 0.5, 0, 1)

		yrm_texture_set_filter(context, texture, Int32(YRM_FILTER_NEAREST))
		try draw(context, shader, sampling: texture, GPURig.quad(left: -1, bottom: -1, right: 0, top: 1,
			color: quarterAcross))
		yrm_texture_set_filter(context, texture, Int32(YRM_FILTER_LINEAR))
		try draw(context, shader, sampling: texture, GPURig.quad(left: 0, bottom: -1, right: 1, top: 1,
			color: quarterAcross))

		#expect(nextMessage(context) == nil)
		let drawn = try pixels(context, ofFramebuffer: framebuffer)
		let aQuarterOfWhite = 48...80
		#expect(drawn.allSatisfy { row in row.prefix(side / 2).allSatisfy { $0 == blackPixel } })
		#expect(drawn.allSatisfy { row in row.suffix(side / 2).allSatisfy { aQuarterOfWhite.contains(Int($0[0])) } })
	}
}

/// Draws `vertices` with `texture` in the first of `shader`'s texture slots.
private func draw(_ context: OpaquePointer, _ shader: OpaquePointer, sampling texture: OpaquePointer,
	_ vertices: [Float]) throws {
	try withVertices(context, vertices) { buffer, count in
		let slots: [OpaquePointer?] = [texture]
		slots.withUnsafeBufferPointer { textures in
			var call = drawCall(shader, buffer, count: count)
			call.textures = textures.baseAddress
			call.texture_count = 1
			yrm_draw(context, &call)
		}
	}
}
