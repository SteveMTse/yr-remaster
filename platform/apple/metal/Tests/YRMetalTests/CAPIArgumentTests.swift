import CYRMetal
import Foundation
import Testing
@testable import YRMetal

// Calls whose arguments the renderer refuses or reads as nothing, so that a mistake on the engine's side is named
// instead of reaching Metal.

/// The engine compiles its shaders once at start-up, so a context made with no shader folder must be refused by name.
@Test func aContextWithoutAShaderFolderIsRefused() throws {
	var error = [CChar](repeating: 0, count: 256)
	let context = error.withUnsafeMutableBufferPointer { yrm_context_create(nil, nil, $0.baseAddress, Int32($0.count)) }

	#expect(context == nil)
	#expect(text(of: error) == "no shader directory was given")
}

/// A folder that exists but holds no common.metal is as useless as none, and must say which one was empty.
@Test func aContextWhoseShaderFolderHasNoShadersIsRefusedWithTheReason() throws {
	let folder = FileManager.default.temporaryDirectory.appendingPathComponent(UUID().uuidString)
	try FileManager.default.createDirectory(at: folder, withIntermediateDirectories: true)
	defer { try? FileManager.default.removeItem(at: folder) }

	var error = [CChar](repeating: 0, count: 256)
	let context = error.withUnsafeMutableBufferPointer {
		yrm_context_create(nil, folder.path, $0.baseAddress, Int32($0.count))
	}

	#expect(context == nil)
	#expect(text(of: error) == "\(folder.path) has no common.metal")
}

/// A shader that doesn't compile is the build's mistake, so the context is refused with the compiler's own words,
/// which name the file and line.
@Test func aContextWhoseShadersDontCompileIsRefusedWithTheCompilersReason() throws {
	let folder = FileManager.default.temporaryDirectory.appendingPathComponent(UUID().uuidString)
	try FileManager.default.createDirectory(at: folder, withIntermediateDirectories: true)
	defer { try? FileManager.default.removeItem(at: folder) }
	try "this is no shader\n".write(to: folder.appendingPathComponent("common.metal"), atomically: true, encoding: .utf8)

	var error = [CChar](repeating: 0, count: 4096)
	let context = error.withUnsafeMutableBufferPointer {
		yrm_context_create(nil, folder.path, $0.baseAddress, Int32($0.count))
	}

	#expect(context == nil)
	#expect(text(of: error).contains("common.metal:1:"))
}

/// The context clears with common.metal's clear quad, so shaders that compile without both of its functions are the
/// build's mistake, refused by name.
@Test(arguments: [
	"",
	"#include <metal_stdlib>\nusing namespace metal;\nvertex float4 yr_clear_vertex() { return float4(0); }\n",
	"#include <metal_stdlib>\nusing namespace metal;\nfragment float4 yr_clear_fragment() { return float4(0); }\n",
])
func aContextWhoseShadersLackTheClearQuadIsRefusedByName(common: String) throws {
	let folder = FileManager.default.temporaryDirectory.appendingPathComponent(UUID().uuidString)
	try FileManager.default.createDirectory(at: folder, withIntermediateDirectories: true)
	defer { try? FileManager.default.removeItem(at: folder) }
	try common.write(to: folder.appendingPathComponent("common.metal"), atomically: true, encoding: .utf8)

	var error = [CChar](repeating: 0, count: 256)
	let context = error.withUnsafeMutableBufferPointer {
		yrm_context_create(nil, folder.path, $0.baseAddress, Int32($0.count))
	}

	#expect(context == nil)
	#expect(text(of: error) == "the shaders have no yr_clear_vertex and yr_clear_fragment")
}

/// A read into no buffer would send the texels nowhere, so a NULL buffer and a negative capacity are both refused.
@Test func aReadBackIntoNoBufferIsRefused() throws {
	try withContext { context in
		try withWrittenTexture(context) { texture in
			var error = [CChar](repeating: 0, count: 256)
			let refused = error.withUnsafeMutableBufferPointer {
				yrm_texture_get_data(context, texture, nil, 16, $0.baseAddress, Int32($0.count))
			}
			#expect(!refused)
			#expect(text(of: error) == "no buffer to read the texture into")

			var bytes = [UInt8](repeating: 0, count: 16)
			error = [CChar](repeating: 0, count: 256)
			let refusedAgain = bytes.withUnsafeMutableBufferPointer { bgra in
				error.withUnsafeMutableBufferPointer {
					yrm_texture_get_data(context, texture, bgra.baseAddress, -1, $0.baseAddress, Int32($0.count))
				}
			}
			#expect(!refusedAgain)
			#expect(text(of: error) == "no buffer to read the texture into")
		}
	}
}

/// The engine reads a texture it never wrote into an empty array, which C# pins as NULL with capacity 0: a read of
/// nothing, not a mistake.
@Test func aTextureNeverWrittenReadsBackAsNothing() throws {
	try withContext { context in
		try withTexture(context) { texture in
			var error = [CChar](repeating: 0, count: 256)
			let read = error.withUnsafeMutableBufferPointer {
				yrm_texture_get_data(context, texture, nil, 0, $0.baseAddress, Int32($0.count))
			}
			#expect(read)
			#expect(text(of: error) == "")
			#expect(nextMessage(context) == nil)
		}
	}
}

/// An attribute with no name has nothing to bind, so the program is refused before Metal ever sees it.
@Test func aShaderAttributeWithoutANameIsRefused() throws {
	let shaders = try TestShaders()
	try withContext(shaderDirectory: shaders.folder.path) { context in
		let names = TestShaders.attributes.map { strdup($0.name) }
		defer { names.forEach { free($0) } }

		var attributes = zip(TestShaders.attributes, names).map { attribute, name in
			yrm_vertex_attribute(name: name, type: attribute.type, components: Int32(attribute.components),
				offset: Int32(attribute.offset))
		}
		attributes[0].name = nil

		var error = [CChar](repeating: 0, count: 256)
		let shader = error.withUnsafeMutableBufferPointer {
			yrm_shader_create(context, "test", "test_solid", Int32(TestShaders.stride), attributes,
				Int32(attributes.count), $0.baseAddress, Int32($0.count))
		}
		#expect(shader == nil)
		#expect(text(of: error) == "the shader's names, stride or attributes are missing")
	}
}

/// The engine looks a slot up by name and reads -1 as none, so a nil name must answer that rather than crash.
@Test func aTextureSlotWithoutANameIsNone() throws {
	try withFrame { context, shader, _ in
		#expect(yrm_shader_texture_slot(context, shader, nil) == -1)
		#expect(nextMessage(context) == nil)
	}
}

/// Which of a draw's arguments the renderer reads as missing.
enum MissingDrawArgument: CaseIterable {
	case vertexUniforms, fragmentUniforms, textures
}

/// A draw that counts uniforms or textures but passes none would read through NULL, so it is skipped and named.
@Test(arguments: MissingDrawArgument.allCases)
func aDrawWithItsUniformsOrTexturesMissingIsSkipped(_ missing: MissingDrawArgument) throws {
	let quad = GPURig.quad(left: -1, bottom: -1, right: 1, top: 1, color: red)
	try withFrame { context, shader, framebuffer in
		try withVertices(context, quad) { buffer, count in
			var call = drawCall(shader, buffer, count: count)
			switch missing {
			case .vertexUniforms: call.vertex_uniforms_size = 16
			case .fragmentUniforms: call.fragment_uniforms_size = 16
			case .textures: call.texture_count = 1
			}

			yrm_draw(context, &call)
		}
		#expect(nextMessage(context) == "a draw with missing uniforms or textures was skipped")
		#expect(try pixels(context, ofFramebuffer: framebuffer) == filled(blackPixel))
	}
}

/// A clear of neither colour nor depth is the engine's clear of nothing, which must leave the target alone.
@Test func aClearOfNeitherColourNorDepthChangesNothing() throws {
	try withFrame { context, shader, framebuffer in
		try drawQuad(context, shader, color: red)
		yrm_clear(context, false, false)

		#expect(try pixels(context, ofFramebuffer: framebuffer) == filled(redPixel))
		#expect(nextMessage(context) == nil)
	}
}

/// An empty scissor clips a whole-target clear away; the pixels stay and nothing needs reporting.
@Test func aClearInsideAnEmptyScissorChangesNothing() throws {
	try withFrame { context, shader, framebuffer in
		try drawQuad(context, shader, color: red)
		yrm_set_scissor(context, 1, 1, 0, 2)
		yrm_clear(context, true, true)
		yrm_disable_scissor(context)

		#expect(try pixels(context, ofFramebuffer: framebuffer) == filled(redPixel))
		#expect(nextMessage(context) == nil)
	}
}

/// A float write without texels would upload garbage, so it is skipped and the texture keeps its bytes.
@Test func aFloatWriteWithoutTexelsIsSkipped() throws {
	try withContext { context in
		try withWrittenTexture(context) { texture in
			yrm_texture_set_float_data(context, texture, nil, 2, 2)

			#expect(nextMessage(context) == "a texture write without texels was skipped")
			#expect(readBack(context, texture, capacity: twoByTwoTexels.count).bytes == twoByTwoTexels)
		}
	}
}
