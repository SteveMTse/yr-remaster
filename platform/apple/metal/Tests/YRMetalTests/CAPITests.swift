import CYRMetal
import Foundation
import Testing
@testable import YRMetal

/// The engine's combined program declares its vertices so.
private let combinedStride: Int32 = 48
private let combinedAttributes: [(name: String, type: Int32, components: Int32, offset: Int32)] = [
	("aVertexPosition", Int32(YRM_ATTRIBUTE_FLOAT), 3, 0),
	("aVertexTexCoord", Int32(YRM_ATTRIBUTE_FLOAT), 4, 12),
	("aVertexAttributes", Int32(YRM_ATTRIBUTE_UINT), 1, 28),
	("aVertexTint", Int32(YRM_ATTRIBUTE_FLOAT), 4, 32)
]

/// Makes the engine's combined program through the C API as the engine does, with its vertex function named
/// `vertexName`: the shader, or nil and why it was refused.
private func makeCombinedShader(_ context: OpaquePointer, vertexName: String = "combined")
	-> (shader: OpaquePointer?, refusal: String) {
	// The C attributes borrow their names, so the copies have to outlive the call.
	let names = combinedAttributes.map { strdup($0.name) }
	defer { names.forEach { free($0) } }

	let attributes = zip(combinedAttributes, names).map { attribute, name in
		yrm_vertex_attribute(name: name, type: attribute.type, components: attribute.components, offset: attribute.offset)
	}
	var error = [CChar](repeating: 0, count: 256)
	let shader = error.withUnsafeMutableBufferPointer {
		yrm_shader_create(context, vertexName, "combined", combinedStride, attributes, Int32(attributes.count),
			$0.baseAddress, Int32($0.count))
	}
	return (shader, text(of: error))
}

/// The refusals below must come from bad requests only: a good one is made and leaves no report.
@Test func aVertexBufferOfSomeVerticesIsMadeWithoutAReport() throws {
	try withContext { context in
		let buffer = try #require(yrm_vertex_buffer_create(context, 16, 4))
		yrm_vertex_buffer_destroy(context, buffer)
		#expect(nextMessage(context) == nil)
	}
}

/// A vertex of no bytes has nothing to draw, so the request is refused.
@Test func aVertexBufferOfNoBytesPerVertexIsRefused() throws {
	try withContext { context in
		#expect(yrm_vertex_buffer_create(context, 0, 10) == nil)
		#expect(nextMessage(context) == "a vertex buffer of 0 \u{D7} 10 vertices was asked for; none was made")
	}
}

/// Fewer than no vertices is a mistake on the engine's side, so the request is refused by name.
@Test func aVertexBufferOfANegativeCountIsRefused() throws {
	try withContext { context in
		#expect(yrm_vertex_buffer_create(context, 16, -1) == nil)
		#expect(nextMessage(context) == "a vertex buffer of 16 \u{D7} -1 vertices was asked for; none was made")
	}
}

/// The engine makes a buffer of no vertices when no voxel model loaded, as OpenGL lets it, and writes nothing to it.
@Test func aVertexBufferOfNoVerticesIsMadeWithoutAReport() throws {
	try withContext { context in
		let buffer = try #require(yrm_vertex_buffer_create(context, 16, 0))
		yrm_vertex_buffer_write(context, buffer, 0, nil, 0)
		yrm_vertex_buffer_destroy(context, buffer)
		#expect(nextMessage(context) == nil)
	}
}

/// An index buffer with no indices would leave the engine drawing nothing, so the request is refused.
@Test func anIndexBufferOfNoIndicesIsRefused() throws {
	try withContext { context in
		#expect(yrm_index_buffer_create(context, nil, 0) == nil)
		#expect(nextMessage(context) == "an index buffer of 0 indices was asked for; none was made")
	}
}

/// A NULL handle passed every frame must not flood the log: the first is reported by name, the rest not.
@Test func aNullHandleIsSkippedAndReportedOnce() throws {
	try withContext { context in
		yrm_vertex_buffer_write(context, nil, 0, nil, 0)
		yrm_texture_destroy(context, nil)
		#expect(nextMessage(context) == "yrm_vertex_buffer_write got a NULL handle; the call was skipped")
		#expect(nextMessage(context) == nil)
	}
}

/// The engine shows why a shader was refused, so that a bad request can be told from a bad build.
@Test func aShaderWithoutItsNamesIsRefusedWithAReason() throws {
	try withContext { context in
		var error = [CChar](repeating: 0, count: 256)
		let shader = error.withUnsafeMutableBufferPointer {
			yrm_shader_create(context, nil, "combined", combinedStride, nil, 0, $0.baseAddress, Int32($0.count))
		}
		#expect(shader == nil)
		#expect(text(of: error) == "the shader's names, stride or attributes are missing")
	}
}

/// A program the shaders lack is refused by its function's name, so the engine's log points at it.
@Test func aShaderOfAMissingProgramIsRefusedWithAReason() throws {
	try withContext { context in
		let made = makeCombinedShader(context, vertexName: "no_such_program")
		#expect(made.shader == nil)
		#expect(made.refusal == "the shaders have no function no_such_program_vertex")
	}
}

/// The engine's own program is made and leaves no report, so the refusals around it come from their requests.
@Test func theCombinedProgramIsMadeWithoutAReport() throws {
	try withContext { context in
		let made = makeCombinedShader(context)
		let shader = try #require(made.shader, "refused: \(made.refusal)")
		defer { yrm_shader_destroy(context, shader) }

		#expect(yrm_shader_block_size(context, shader, Int32(YRM_STAGE_VERTEX)) > 0)
		#expect(nextMessage(context) == nil)
	}
}

/// A stage the engine doesn't have is answered with no size, never with one the engine would trust.
@Test func aBlockSizeOfAnUnknownStageIsRefused() throws {
	try withContext { context in
		let made = makeCombinedShader(context)
		let shader = try #require(made.shader, "refused: \(made.refusal)")
		defer { yrm_shader_destroy(context, shader) }

		#expect(yrm_shader_block_size(context, shader, 7) == 0)
		#expect(nextMessage(context) == "block size 7 isn't one of the engine's stages; it wasn't answered")
	}
}

/// A NULL draw call is skipped and reported instead of being read.
@Test func aNullDrawCallIsSkippedAndReported() throws {
	try withContext { context in
		yrm_draw(context, nil)
		#expect(nextMessage(context) == "yrm_draw got a NULL draw call; the draw was skipped")
	}
}

/// A filter the engine doesn't have must not change how a texture samples: the last good one stays.
@Test func anUnknownFilterIsRefusedAndTheFilterKept() throws {
	try withContext { context in
		let texture = try #require(yrm_texture_create(context))
		defer { yrm_texture_destroy(context, texture) }

		yrm_texture_set_filter(context, texture, Int32(YRM_FILTER_LINEAR))
		yrm_texture_set_filter(context, texture, 7)
		#expect(nextMessage(context) == "texture filter 7 isn't one of the engine's; it didn't change")
		#expect(nextMessage(context) == nil)
		#expect(Handle.object(texture, as: Texture.self)?.filter == .linear)
	}
}

/// The frame buffer keeps drawing into its texture, so destroying that texture alone is refused and leaves it whole.
@Test func aFramebuffersTextureIsNotDestroyedOnItsOwn() throws {
	try withContext { context in
		let framebuffer = try #require(yrm_framebuffer_create(context, 16, 8, 0, 0, 0, 1))
		defer { yrm_framebuffer_destroy(context, framebuffer) }

		let texture = try #require(yrm_framebuffer_texture(context, framebuffer))
		yrm_texture_destroy(context, texture)
		#expect(nextMessage(context) == "a framebuffer's texture goes with its framebuffer; destroying it was skipped")

		var width: Int32 = 0
		var height: Int32 = 0
		yrm_texture_size(context, texture, &width, &height)
		#expect(width == 16)
		#expect(height == 8)
		#expect(nextMessage(context) == nil)
	}
}

/// A frame buffer without pixels can't be drawn into, so it is refused by its size instead of made.
@Test func aFramebufferWithoutPixelsIsRefused() throws {
	try withContext { context in
		#expect(yrm_framebuffer_create(context, 0, 8, 0, 0, 0, 1) == nil)
		#expect(nextMessage(context) == "a 0\u{D7}8 framebuffer could not be made")
	}
}

/// Screenshots and sheets whose own copy was released are read back from their textures, so the texels must come back
/// as they were written.
@Test func aReadbackGivesBackTheTexelsWritten() throws {
	try withContext { context in
		try withWrittenTexture(context) { texture in
			let read = readBack(context, texture, capacity: twoByTwoTexels.count)
			#expect(read.bytes == twoByTwoTexels, "refused: \(read.refusal)")
		}
	}
}

/// Writing past the engine's buffer would corrupt its memory, so too small a buffer is refused, and the engine told why.
@Test func aReadbackIntoTooSmallABufferIsRefusedWithAReason() throws {
	try withContext { context in
		try withWrittenTexture(context) { texture in
			let read = readBack(context, texture, capacity: 8)
			#expect(read.bytes == nil)
			#expect(read.refusal == "reading back a 2\u{D7}2 texture needs 16 bytes, not 8")
		}
	}
}

/// The engine ignores a sampler the program lacks, as OpenGL does, which it can tell only from a slot of -1.
@Test func aSamplerTheProgramLacksHasNoSlot() throws {
	try withContext { context in
		let made = makeCombinedShader(context)
		let shader = try #require(made.shader, "refused: \(made.refusal)")
		defer { yrm_shader_destroy(context, shader) }

		#expect(yrm_shader_texture_slot(context, shader, "Texture0") >= 0)
		#expect(yrm_shader_texture_slot(context, shader, "NoSuchSampler") == -1)
	}
}

/// The engine sizes every draw's texture array by this count and binds each sampler at its slot, so the slots of
/// the combined program's ten samplers must be exactly the indices below the count.
@Test func aShadersTextureSlotsAreTheIndicesBelowItsCount() throws {
	try withContext { context in
		let made = makeCombinedShader(context)
		let shader = try #require(made.shader, "refused: \(made.refusal)")
		defer { yrm_shader_destroy(context, shader) }

		let names = (0..<8).map { "Texture\($0)" } + ["Palette", "ColorShifts"]
		let slots = Set(names.map { yrm_shader_texture_slot(context, shader, $0) })
		#expect(yrm_shader_texture_slot_count(context, shader) == 10)
		#expect(slots == Set(0..<10))
	}
}

/// The engine sets uniforms by the names it reads here, so every uniform must carry its name, and no index past the
/// last may answer.
@Test func everyUniformOfTheCombinedProgramHasItsName() throws {
	try withContext { context in
		let made = makeCombinedShader(context)
		let shader = try #require(made.shader, "refused: \(made.refusal)")
		defer { yrm_shader_destroy(context, shader) }

		let count = yrm_shader_uniform_count(context, shader)
		let names = try (0..<count).map { index in
			var info = yrm_uniform_info()
			try #require(yrm_shader_uniform(context, shader, index, &info))
			return withUnsafeBytes(of: info.name) { String(decoding: $0.prefix { $0 != 0 }, as: UTF8.self) }
		}

		#expect(!names.contains(""))
		#expect(names.contains("Scroll"))
		var past = yrm_uniform_info()
		#expect(!yrm_shader_uniform(context, shader, count, &past))
	}
}
