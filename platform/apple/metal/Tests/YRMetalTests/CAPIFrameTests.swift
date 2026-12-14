import CYRMetal
import Testing

// Whole frames drawn through the C API alone, as the engine draws them, and judged by the pixels read back.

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

/// The engine's own draws all fit their shaders, so a refusal is a bug worth naming instead of a silently blank frame.
struct DrawRefusal: Sendable, CustomTestStringConvertible {
	let name: String
	let report: String
	let vertexSize: Int32
	let draw: @Sendable (_ context: OpaquePointer, _ call: yrm_draw_call) -> Void

	var testDescription: String { name }

	static let all: [DrawRefusal] = [
		DrawRefusal(name: "lines",
			report: "only triangle lists, the engine's only primitive, are drawn; a draw was skipped",
			vertexSize: 32) { context, call in
				var call = call
				call.primitive = Int32(YRM_PRIMITIVE_LINE_LIST)
				yrm_draw(context, &call)
			},
		DrawRefusal(name: "uniforms",
			report: "a draw whose uniform blocks aren't its shader's size was skipped",
			vertexSize: 32) { context, call in
				let uniforms = [UInt8](repeating: 0, count: 16)
				uniforms.withUnsafeBytes { bytes in
					var call = call
					call.vertex_uniforms = bytes.baseAddress
					call.vertex_uniforms_size = Int32(uniforms.count)
					yrm_draw(context, &call)
				}
			},
		DrawRefusal(name: "textures",
			report: "a draw whose texture slots aren't its shader's was skipped",
			vertexSize: 32) { context, call in
				let textures: [OpaquePointer?] = [nil]
				textures.withUnsafeBufferPointer { slots in
					var call = call
					call.textures = slots.baseAddress
					call.texture_count = Int32(textures.count)
					yrm_draw(context, &call)
				}
			},
		DrawRefusal(name: "stride",
			report: "a draw whose vertices aren't the size its shader reads was skipped",
			vertexSize: 16) { context, call in
				var call = call
				yrm_draw(context, &call)
			},
		DrawRefusal(name: "past the end",
			report: "a draw reaching past the end of its buffer was skipped",
			vertexSize: 32) { context, call in
				var call = call
				call.count = 7
				yrm_draw(context, &call)
			},
		DrawRefusal(name: "before the start",
			report: "a draw reaching past the end of its buffer was skipped",
			vertexSize: 32) { context, call in
				var call = call
				call.first = -1
				call.count = 1
				yrm_draw(context, &call)
			},
	]
}

/// A draw that doesn't fit its shader would make Metal read the wrong memory, so it is skipped, reported, and leaves
/// the target as it was.
@Test(arguments: DrawRefusal.all)
func aDrawThatDoesNotFitItsShaderIsSkippedAndReported(_ refusal: DrawRefusal) throws {
	try withFrame { context, shader, framebuffer in
		// A quad over the whole target, so a draw that went through would show in red.
		let vertices = GPURig.quad(left: -1, bottom: -1, right: 1, top: 1, color: red)
		let buffer = try #require(yrm_vertex_buffer_create(context, refusal.vertexSize, 6))
		defer { yrm_vertex_buffer_destroy(context, buffer) }

		yrm_vertex_buffer_write(context, buffer, 0, vertices, 6)
		let call = yrm_draw_call(shader: shader, vertices: buffer, indices: nil,
			primitive: Int32(YRM_PRIMITIVE_TRIANGLE_LIST), first: 0, count: 6, vertex_uniforms: nil,
			vertex_uniforms_size: 0, fragment_uniforms: nil, fragment_uniforms_size: 0, textures: nil, texture_count: 0)
		refusal.draw(context, call)

		#expect(nextMessage(context) == refusal.report)
		#expect(try pixels(context, ofFramebuffer: framebuffer) == filled(blackPixel))
	}
}

/// The engine clears a target as soon as it binds it, before drawing, as glClear does, so such a clear must replace
/// the colour the framebuffer was made with.
@Test func aClearBeforeAnyDrawReplacesTheFramebuffersColour() throws {
	try withFrame(clearColor: red) { context, _, framebuffer in
		yrm_clear(context, true, true)
		let cleared = try pixels(context, ofFramebuffer: framebuffer)
		#expect(cleared == filled(blackPixel))
	}
}

/// The engine may draw with a framebuffer's texture after binding another target, so a framebuffer left before any
/// draw must still have its colour.
@Test func aFramebufferLeftBeforeAnyDrawStillGetsItsColour() throws {
	try withFrame(clearColor: red) { context, _, framebuffer in
		let second = try #require(yrm_framebuffer_create(context, Int32(side), Int32(side), 0, 0, 0, 1))
		defer { yrm_framebuffer_destroy(context, second) }

		yrm_bind_framebuffer(context, second)
		#expect(try pixels(context, ofFramebuffer: framebuffer) == filled(redPixel))
	}
}

/// A texture the engine hasn't loaded leaves its slot empty, and sampling there must give a defined colour, not
/// whatever a missing binding reads.
@Test func anEmptyTextureSlotSamplesOpaqueBlack() throws {
	try withFrame(clearColor: red) { context, _, framebuffer in
		let shader = try makeTestShader(context, fragmentName: "test_textured")
		defer { yrm_shader_destroy(context, shader) }

		let vertices = GPURig.quad(left: -1, bottom: -1, right: 1, top: 1, color: red)
		let buffer = try #require(yrm_vertex_buffer_create(context, Int32(TestShaders.stride), 6))
		defer { yrm_vertex_buffer_destroy(context, buffer) }

		yrm_vertex_buffer_write(context, buffer, 0, vertices, 6)
		let empty: [OpaquePointer?] = [nil]
		empty.withUnsafeBufferPointer { slots in
			var call = yrm_draw_call(shader: shader, vertices: buffer, indices: nil,
				primitive: Int32(YRM_PRIMITIVE_TRIANGLE_LIST), first: 0, count: 6, vertex_uniforms: nil,
				vertex_uniforms_size: 0, fragment_uniforms: nil, fragment_uniforms_size: 0, textures: slots.baseAddress,
				texture_count: 1)
			yrm_draw(context, &call)
		}

		#expect(nextMessage(context) == nil)
		let drawn = try pixels(context, ofFramebuffer: framebuffer)
		#expect(drawn == filled(blackPixel))
	}
}
