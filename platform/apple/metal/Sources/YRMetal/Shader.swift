import CYRMetal
import Foundation
import Metal

/// A problem the renderer reports to the engine instead of drawing wrongly.
struct RendererError: Error, CustomStringConvertible {
	let description: String

	init(_ description: String) {
		self.description = description
	}
}

/// One attribute of the engine's vertices (ShaderVertexAttribute).
struct VertexAttribute {
	let name: String
	let type: Int32
	let components: Int
	let offset: Int
}

/// A uniform the engine sets by name, and where it is in a stage's block.
struct Uniform {
	let name: String
	let stage: Int32
	let type: Int32
	let offset: Int
}

/// One of the engine's shader programs, ported to Metal: its two functions fed with the
/// engine's vertex layout, the uniform blocks and texture slots reflection reports, and a
/// pipeline per blend mode (docs/design/metal-renderer.md, "Shaders", "Pipelines and state").
final class Shader {
	/// Buffer indices shared with Shaders/common.metal.
	static let verticesIndex = 0
	static let uniformsIndex = 1
	static let passIndex = 2

	/// The bytes from one vertex to the next.
	let stride: Int
	let uniforms: [Uniform]
	let vertexBlockSize: Int
	let fragmentBlockSize: Int
	/// Fragment texture names by slot; nil where no texture binds.
	let textureSlots: [String?]
	/// Whether each slot also has a sampler, which takes its texture's filter.
	let samplerSlots: [Bool]
	/// Whether each function reads the pass constants at `passIndex`.
	let vertexReadsPass: Bool
	let fragmentReadsPass: Bool

	let descriptor: MTLRenderPipelineDescriptor
	private var pipelines: [(any MTLRenderPipelineState)?]

	/// Compiles common.metal and then every other .metal file of `directory` as one source.
	/// The system caches the compiled code, so only a game's first start pays for it.
	static func makeLibrary(device: any MTLDevice, directory: String) throws -> any MTLLibrary {
		let folder = URL(fileURLWithPath: directory, isDirectory: true)
		let files = try FileManager.default.contentsOfDirectory(at: folder, includingPropertiesForKeys: nil)
			.filter { $0.pathExtension == "metal" }
			.sorted { $0.lastPathComponent < $1.lastPathComponent }
		guard let common = files.first(where: { $0.lastPathComponent == "common.metal" }) else {
			throw RendererError("\(directory) has no common.metal")
		}

		// #line keeps the compiler's messages pointing at the right file and line.
		let source = try ([common] + files.filter { $0 != common }).map {
			"#line 1 \"\($0.lastPathComponent)\"\n" + (try String(contentsOf: $0, encoding: .utf8))
		}.joined(separator: "\n")
		let options = MTLCompileOptions()
		options.mathMode = .safe
		options.languageVersion = .version3_2
		return try device.makeLibrary(source: source, options: options)
	}

	init(device: any MTLDevice, library: any MTLLibrary, vertexName: String, fragmentName: String,
		stride: Int, attributes: [VertexAttribute]) throws {
		guard let vertexFunction = library.makeFunction(name: vertexName + "_vertex") else {
			throw RendererError("the shaders have no function \(vertexName)_vertex")
		}

		guard let fragmentFunction = library.makeFunction(name: fragmentName + "_fragment") else {
			throw RendererError("the shaders have no function \(fragmentName)_fragment")
		}

		self.stride = stride
		descriptor = MTLRenderPipelineDescriptor()
		descriptor.vertexFunction = vertexFunction
		descriptor.fragmentFunction = fragmentFunction
		descriptor.vertexDescriptor = try Self.vertexDescriptor(of: vertexFunction, stride: stride, attributes: attributes)
		descriptor.colorAttachments[0].pixelFormat = .bgra8Unorm
		descriptor.depthAttachmentPixelFormat = .depth32Float
		BlendMode.none.configure(descriptor.colorAttachments[0])

		var reflection: MTLAutoreleasedRenderPipelineReflection?
		let unblended = try device.makeRenderPipelineState(descriptor: descriptor, options: [.bindingInfo],
			reflection: &reflection)
		guard let reflection else {
			throw RendererError("Metal gave no reflection for \(vertexName)/\(fragmentName)")
		}

		// A stage is bound every buffer and texture it declares: the ports declare only what they read
		// (ShaderReflectionTests), so Metal's validation never finds a binding a function leaves unread.
		let vertexBlock = try Self.uniformBlock(reflection.vertexBindings, stage: Int32(YRM_STAGE_VERTEX))
		let fragmentBlock = try Self.uniformBlock(reflection.fragmentBindings, stage: Int32(YRM_STAGE_FRAGMENT))
		uniforms = vertexBlock.uniforms + fragmentBlock.uniforms
		vertexBlockSize = vertexBlock.size
		fragmentBlockSize = fragmentBlock.size
		(textureSlots, samplerSlots) = Self.textureSlots(reflection.fragmentBindings)
		vertexReadsPass = Self.readsPass(reflection.vertexBindings)
		fragmentReadsPass = Self.readsPass(reflection.fragmentBindings)
		pipelines = Array(repeating: nil, count: BlendMode.allCases.count)
		pipelines[Int(BlendMode.none.rawValue)] = unblended
	}

	/// The pipeline that draws this program with `mode`'s blending, made on first use.
	func pipeline(device: any MTLDevice, blendMode mode: BlendMode) throws -> any MTLRenderPipelineState {
		if let pipeline = pipelines[Int(mode.rawValue)] {
			return pipeline
		}

		mode.configure(descriptor.colorAttachments[0])
		let pipeline = try device.makeRenderPipelineState(descriptor: descriptor)
		pipelines[Int(mode.rawValue)] = pipeline
		return pipeline
	}

	/// The fragment slot of the texture the engine calls `name`, or nil.
	func textureSlot(named name: String) -> Int? {
		textureSlots.firstIndex { $0 == name }
	}

	/// Feeds each attribute the vertex function reads from the engine's vertex of the same
	/// name, as OpenGL binds attributes by name.
	private static func vertexDescriptor(of function: any MTLFunction, stride: Int,
		attributes: [VertexAttribute]) throws -> MTLVertexDescriptor {
		let descriptor = MTLVertexDescriptor()
		for input in function.vertexAttributes ?? [] where input.isActive {
			guard let attribute = attributes.first(where: { $0.name == input.name }) else {
				throw RendererError("\(function.name) reads \(input.name), which the engine's vertices don't have")
			}

			guard let format = vertexFormat(of: attribute), dataType(of: format) == input.attributeType else {
				throw RendererError("\(function.name) declares \(input.name) differently from the engine's vertices")
			}

			descriptor.attributes[input.attributeIndex].format = format
			descriptor.attributes[input.attributeIndex].offset = attribute.offset
			descriptor.attributes[input.attributeIndex].bufferIndex = verticesIndex
		}

		descriptor.layouts[verticesIndex].stride = stride
		return descriptor
	}

	private static func vertexFormat(of attribute: VertexAttribute) -> MTLVertexFormat? {
		let formats: [MTLVertexFormat]
		switch attribute.type {
		case Int32(YRM_ATTRIBUTE_FLOAT):
			formats = [.float, .float2, .float3, .float4]
		case Int32(YRM_ATTRIBUTE_INT):
			formats = [.int, .int2, .int3, .int4]
		case Int32(YRM_ATTRIBUTE_UINT):
			formats = [.uint, .uint2, .uint3, .uint4]
		default:
			return nil
		}

		return (1...4).contains(attribute.components) ? formats[attribute.components - 1] : nil
	}

	private static func dataType(of format: MTLVertexFormat) -> MTLDataType {
		switch format {
		case .float: .float
		case .float2: .float2
		case .float3: .float3
		case .float4: .float4
		case .int: .int
		case .int2: .int2
		case .int3: .int3
		case .int4: .int4
		case .uint: .uint
		case .uint2: .uint2
		case .uint3: .uint3
		case .uint4: .uint4
		default: .none
		}
	}

	/// The uniforms in a stage's struct at buffer index 1, by reflection, so the offsets have
	/// one source: the MSL.
	private static func uniformBlock(_ bindings: [any MTLBinding], stage: Int32) throws -> (size: Int, uniforms: [Uniform]) {
		let binding = bindings.first { $0.type == .buffer && $0.index == uniformsIndex }
		guard let binding = binding as? any MTLBufferBinding else {
			return (0, [])
		}

		guard let members = binding.bufferStructType?.members else {
			throw RendererError("the uniforms at buffer \(uniformsIndex) aren't a struct")
		}

		let uniforms = try members.map { member in
			guard let type = uniformType(of: member.dataType) else {
				throw RendererError("uniform \(member.name) has a type the engine can't set")
			}

			guard member.name.utf8.count < MemoryLayout.size(ofValue: yrm_uniform_info().name) else {
				throw RendererError("uniform \(member.name)'s name is too long for the engine's interface")
			}

			return Uniform(name: member.name, stage: stage, type: type, offset: member.offset)
		}

		return (binding.bufferDataSize, uniforms)
	}

	private static func uniformType(of type: MTLDataType) -> Int32? {
		switch type {
		case .bool: Int32(YRM_UNIFORM_BOOL)
		case .float: Int32(YRM_UNIFORM_FLOAT)
		case .float2: Int32(YRM_UNIFORM_FLOAT2)
		case .float3: Int32(YRM_UNIFORM_FLOAT3)
		case .float4: Int32(YRM_UNIFORM_FLOAT4)
		case .float4x4: Int32(YRM_UNIFORM_FLOAT4X4)
		default: nil
		}
	}

	private static func readsPass(_ bindings: [any MTLBinding]) -> Bool {
		bindings.contains { $0.type == .buffer && $0.index == passIndex }
	}

	private static func textureSlots(_ bindings: [any MTLBinding]) -> ([String?], [Bool]) {
		let slotCount = bindings.filter { $0.type == .texture || $0.type == .sampler }.map { $0.index + 1 }.max() ?? 0
		var textures = [String?](repeating: nil, count: slotCount)
		var samplers = [Bool](repeating: false, count: slotCount)
		for binding in bindings {
			switch binding.type {
			case .texture:
				textures[binding.index] = binding.name
			case .sampler:
				samplers[binding.index] = true
			default:
				break
			}
		}

		return (textures, samplers)
	}
}
