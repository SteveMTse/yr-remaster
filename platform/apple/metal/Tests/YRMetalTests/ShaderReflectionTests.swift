import CYRMetal
import Foundation
import Metal
import Testing

@testable import YRMetal

/// One of the engine's shader programs as its C# bindings declare it, with the uniforms and
/// textures the engine sets on it: what each Metal port must offer under the same names.
struct EngineProgram: Sendable, CustomTestStringConvertible {
	/// One attribute of the engine's vertex struct.
	struct Attribute: Sendable {
		let name: String
		let type: Int32
		let components: Int
		let offset: Int
	}

	let vertexName: String
	let fragmentName: String
	let attributes: [Attribute]
	/// Uniform name to YRM_UNIFORM_* type.
	let uniforms: [String: Int32]
	let textures: Set<String>

	var testDescription: String { fragmentName }
	var stride: Int { attributes.reduce(0) { $0 + $1.components * 4 } }

	/// The layout as the engine hands it to the renderer.
	var vertexAttributes: [VertexAttribute] {
		attributes.map { VertexAttribute(name: $0.name, type: $0.type, components: $0.components, offset: $0.offset) }
	}

	private static let float = Int32(YRM_UNIFORM_FLOAT)
	private static let float2 = Int32(YRM_UNIFORM_FLOAT2)
	private static let float3 = Int32(YRM_UNIFORM_FLOAT3)
	private static let float4 = Int32(YRM_UNIFORM_FLOAT4)
	private static let float4x4 = Int32(YRM_UNIFORM_FLOAT4X4)
	private static let bool = Int32(YRM_UNIFORM_BOOL)

	private static let floatAttribute = Int32(YRM_ATTRIBUTE_FLOAT)
	private static let uintAttribute = Int32(YRM_ATTRIBUTE_UINT)

	// MARK: Programs

	static let combined = EngineProgram(
		vertexName: "combined",
		fragmentName: "combined",
		attributes: [
			Attribute(name: "aVertexPosition", type: floatAttribute, components: 3, offset: 0),
			Attribute(name: "aVertexTexCoord", type: floatAttribute, components: 4, offset: 12),
			Attribute(name: "aVertexAttributes", type: uintAttribute, components: 1, offset: 28),
			Attribute(name: "aVertexTint", type: floatAttribute, components: 4, offset: 32)
		],
		uniforms: [
			"Scroll": float3,
			"p1": float3,
			"p2": float3,
			"DepthTextureScale": float,
			"PaletteRows": float,
			"EnableDepthPreview": bool,
			"DepthPreviewParams": float2,
			"EnablePixelArtScaling": bool
		],
		textures: [
			"Texture0", "Texture1", "Texture2", "Texture3", "Texture4",
			"Texture5", "Texture6", "Texture7", "Palette", "ColorShifts"
		]
	)

	static let model = EngineProgram(
		vertexName: "model",
		fragmentName: "model",
		attributes: [
			Attribute(name: "aVertexPosition", type: floatAttribute, components: 3, offset: 0),
			Attribute(name: "aVertexTexCoord", type: floatAttribute, components: 4, offset: 12),
			Attribute(name: "aVertexTexMetadata", type: floatAttribute, components: 2, offset: 28)
		],
		uniforms: [
			"View": float4x4,
			"TransformMatrix": float4x4,
			"LightDirection": float4,
			"AmbientLight": float3,
			"DiffuseLight": float3,
			"Palettes": float2,
			"PaletteRows": float
		],
		textures: ["DiffuseTexture", "Palette"]
	)

	/// A full-screen pass over the world, as every postprocess effect is.
	static func postprocess(_ fragmentName: String, uniforms: [String: Int32]) -> EngineProgram {
		EngineProgram(
			vertexName: "postprocess",
			fragmentName: fragmentName,
			attributes: [Attribute(name: "aVertexPosition", type: floatAttribute, components: 2, offset: 0)],
			uniforms: uniforms,
			textures: ["WorldTexture"]
		)
	}

	static let menufade = postprocess(
		"postprocess_menufade", uniforms: ["From": float, "To": float, "Blend": float])
	static let tint = postprocess("postprocess_tint", uniforms: ["Tint": float3])
	static let flash = postprocess("postprocess_flash", uniforms: ["Blend": float, "Color": float3])
	static let chronoshift = postprocess("postprocess_chronoshift", uniforms: ["Blend": float])

	static let vortex = EngineProgram(
		vertexName: "postprocess_textured",
		fragmentName: "postprocess_textured_vortex",
		attributes: [
			Attribute(name: "aVertexPosition", type: floatAttribute, components: 2, offset: 0),
			Attribute(name: "aVertexTexCoord", type: floatAttribute, components: 2, offset: 8)
		],
		uniforms: [
			"Scroll": float2,
			"p1": float2,
			"p2": float2,
			"Pos": float2,
			"RenderScale": float
		],
		textures: ["WorldTexture", "VortexTexture"]
	)

	/// Every program the engine and the RA2 and YR mods draw with.
	static let all: [EngineProgram] = [combined, model, menufade, tint, flash, chronoshift, vortex]
}

/// The engine sets uniforms and textures by name, so each Metal port must declare exactly the
/// engine's names: a missing one fails the engine's call, an extra one stays zero.
struct ShaderReflectionTests {
	/// The shaders as the game ships them.
	private func makeTestContext() throws -> Context {
		try Context(view: nil, shaderDirectory: repositoryShaders)
	}

	/// `program` as the engine loads it.
	private func makeShader(_ program: EngineProgram) throws -> Shader {
		let context = try makeTestContext()
		return try context.makeShader(
			vertexName: program.vertexName,
			fragmentName: program.fragmentName,
			stride: program.stride,
			attributes: program.vertexAttributes
		)
	}

	/// The engine's vertex structs must feed each shader as they are, byte for byte.
	@Test(arguments: EngineProgram.all)
	func compilesWithTheEnginesVertexLayout(_ program: EngineProgram) throws {
		_ = try makeShader(program)
	}

	/// A stage is bound everything it declares, and Metal's validation fails a binding its function never reads.
	@Test(arguments: EngineProgram.all)
	func readsEveryBindingItDeclares(_ program: EngineProgram) throws {
		let shader = try makeShader(program)
		let device = try #require(shader.descriptor.vertexFunction?.device)
		var reflection: MTLAutoreleasedRenderPipelineReflection?
		_ = try device.makeRenderPipelineState(descriptor: shader.descriptor, options: [.bindingInfo],
			reflection: &reflection)
		let stages = try #require(reflection)

		let unread = (stages.vertexBindings + stages.fragmentBindings).filter { !$0.isUsed }.map(\.name)
		#expect(unread.isEmpty, "\(program.vertexName)/\(program.fragmentName) declares \(unread) without reading them")
	}

	/// A uniform the engine sets must exist with the type its call writes.
	@Test(arguments: EngineProgram.all)
	func declaresExactlyTheUniformsTheEngineSets(_ program: EngineProgram) throws {
		let shader = try makeShader(program)

		#expect(Set(shader.uniforms.map(\.name)) == Set(program.uniforms.keys))

		for (name, expectedType) in program.uniforms {
			let declared = shader.uniforms.filter { $0.name == name }
			#expect(!declared.isEmpty && declared.allSatisfy { $0.type == expectedType }, "\(name)")
		}
	}

	/// Sprites, palettes and the world snapshot reach the shaders by these names.
	@Test(arguments: EngineProgram.all)
	func bindsExactlyTheTexturesTheEngineSets(_ program: EngineProgram) throws {
		let shader = try makeShader(program)

		#expect(Set(shader.textureSlots.compactMap { $0 }) == program.textures)
	}

	/// An engine program the shaders lack must fail at load, not draw nothing.
	@Test func aMissingFunctionIsRefused() throws {
		let context = try makeTestContext()
		#expect(throws: RendererError.self) {
			try context.makeShader(
				vertexName: "no_such_program",
				fragmentName: "combined",
				stride: EngineProgram.combined.stride,
				attributes: EngineProgram.combined.vertexAttributes
			)
		}
	}

	/// A vertex struct without an input the shader reads must fail at load, not read garbage.
	@Test func aVertexLayoutWithoutAnAttributeTheShaderReadsIsRefused() throws {
		let context = try makeTestContext()
		#expect(throws: RendererError.self) {
			try context.makeShader(
				vertexName: "combined",
				fragmentName: "combined",
				stride: 32,
				attributes: EngineProgram.combined.vertexAttributes.filter { $0.name != "aVertexTint" }
			)
		}
	}

	/// A program whose fragment half is missing must fail at load too, and say which half.
	@Test func aMissingFragmentFunctionIsRefused() throws {
		let context = try makeTestContext()
		let error = #expect(throws: RendererError.self) {
			try context.makeShader(
				vertexName: "combined",
				fragmentName: "no_such_program",
				stride: EngineProgram.combined.stride,
				attributes: EngineProgram.combined.vertexAttributes
			)
		}
		#expect(error?.description == "the shaders have no function no_such_program_fragment")
	}

	/// An attribute the engine declares as another type than the shader reads must fail at load, not
	/// feed the shader reinterpreted bits.
	@Test func anAttributeOfTheWrongTypeIsRefused() throws {
		let context = try makeTestContext()
		let tint = try #require(EngineProgram.combined.vertexAttributes.first { $0.name == "aVertexTint" })
		let attributes = EngineProgram.combined.vertexAttributes.map {
			$0.name == tint.name
				? VertexAttribute(name: tint.name, type: Int32(YRM_ATTRIBUTE_INT), components: tint.components, offset: tint.offset)
				: $0
		}

		let error = #expect(throws: RendererError.self) {
			try context.makeShader(
				vertexName: "combined",
				fragmentName: "combined",
				stride: EngineProgram.combined.stride,
				attributes: attributes
			)
		}
		#expect(error?.description == "combined_vertex declares aVertexTint differently from the engine's vertices")
	}

	/// Every shader includes common.metal's declarations, so a folder without it must be refused by
	/// name rather than fail to compile with a list of undeclared types.
	@Test func aShaderFolderWithoutCommonMetalIsRefused() throws {
		let device = try #require(MTLCreateSystemDefaultDevice())
		let folder = FileManager.default.temporaryDirectory.appendingPathComponent(UUID().uuidString)
		try FileManager.default.createDirectory(at: folder, withIntermediateDirectories: false)
		defer { try? FileManager.default.removeItem(at: folder) }

		let error = #expect(throws: RendererError.self) {
			try Shader.makeLibrary(device: device, directory: folder.path)
		}
		#expect(error?.description == "\(folder.path) has no common.metal")
	}
}
