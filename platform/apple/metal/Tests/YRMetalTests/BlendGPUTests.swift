import Metal
import Testing
@testable import YRMetal

/// Why the rig could not draw one frame: a resource Metal would not hand back, naming which one.
enum BlendRigError: Error {
	/// A texture, function or command buffer was missing; the payload says which.
	case unavailable(String)
}

/// The drawing harness for one test: the device, its queue and the shading library every draw is
/// compiled against.
struct BlendRig {
	/// The Metal shading source of `fill_vertex` and `fill_fragment`, verbatim.
	static let source = #"""
	#include <metal_stdlib>
	using namespace metal;

	struct FillVaryings {
		float4 position [[position]];
	};

	// One triangle that covers the whole target.
	vertex FillVaryings fill_vertex(uint vertexID [[vertex_id]])
	{
		float2 corner = float2((vertexID << 1) & 2, vertexID & 2);
		FillVaryings out;
		out.position = float4(corner * 2.0 - 1.0, 0.0, 1.0);
		return out;
	}

	fragment float4 fill_fragment(constant float4& color [[buffer(0)]])
	{
		return color;
	}
	"""#

	/// The bytes OpenGL's blending rules give for `source` over `destination`, as [R, G, B, A], or nil
	/// when the reference names a factor outside the seven it can describe.
	static func expected(_ mode: BlendMode, source: SIMD4<Float>, destination: SIMD4<Float>) -> [UInt8]? {
		guard let blend = OpenGLBlend.of(mode) else {
			return (0..<4).map { blendByte(source[$0]) }
		}

		var stored = destination
		for channel in 0..<4 {
			stored[channel] = Float((destination[channel] * 255).rounded()) / 255
		}

		var channels = [UInt8]()
		for channel in 0..<4 {
			guard
				let sourceFactor = factorValue(blend.source, source: source, destination: stored, channel: channel),
				let destinationFactor = factorValue(
					blend.destination, source: source, destination: stored, channel: channel)
			else {
				return nil
			}

			let operation = channel < 3 ? blend.rgbOperation : MTLBlendOperation.add
			let result: Float
			if operation == .add {
				result = source[channel] * sourceFactor + stored[channel] * destinationFactor
			} else if operation == .reverseSubtract {
				result = stored[channel] * destinationFactor - source[channel] * sourceFactor
			} else {
				Issue.record("The reference named a blend operation the formula does not describe.")
				return nil
			}
			channels.append(blendByte(result))
		}
		return channels
	}

	/// The value OpenGL gives factor `factor` for channel `channel`, given the fragment colour S and
	/// the stored destination D, or nil when it is a factor outside the seven; an unknown factor is
	/// recorded as a test failure rather than crashing.
	static func factorValue(
		_ factor: MTLBlendFactor, source: SIMD4<Float>, destination: SIMD4<Float>, channel: Int
	) -> Float? {
		switch factor {
		case .zero: return 0
		case .one: return 1
		case .sourceColor: return source[channel]
		case .oneMinusSourceColor: return 1 - source[channel]
		case .destinationColor: return destination[channel]
		case .oneMinusDestinationColor: return 1 - destination[channel]
		case .oneMinusSourceAlpha: return 1 - source[3]
		default:
			Issue.record("The reference named a blend factor the formula does not describe.")
			return nil
		}
	}

	/// The device every draw is made on.
	let device: MTLDevice
	/// The queue the command buffers are submitted to.
	let queue: MTLCommandQueue
	/// The library holding the full-target triangle and its fragment function.
	let library: MTLLibrary

	/// Makes the device, its queue and the shading library from `source`.
	init() throws {
		let device = try #require(MTLCreateSystemDefaultDevice())
		let queue = try #require(device.makeCommandQueue())
		let library = try device.makeLibrary(source: Self.source, options: nil)
		self.device = device
		self.queue = queue
		self.library = library
	}

	/// Draws one full-target triangle in `mode`, with fragment colour `source` over a target cleared
	/// to `destination`, and returns texel 0 as [R, G, B, A].
	func draw(_ mode: BlendMode, source: SIMD4<Float>, over destination: SIMD4<Float>) throws -> [UInt8] {
		let textureDescriptor = MTLTextureDescriptor.texture2DDescriptor(
			pixelFormat: .bgra8Unorm, width: 2, height: 2, mipmapped: false)
		textureDescriptor.usage = [.renderTarget]
		textureDescriptor.storageMode = .shared

		guard let target = device.makeTexture(descriptor: textureDescriptor) else {
			throw BlendRigError.unavailable("The device would not make the render target.")
		}

		guard let vertexFunction = library.makeFunction(name: "fill_vertex"),
			  let fragmentFunction = library.makeFunction(name: "fill_fragment") else {
			throw BlendRigError.unavailable("The library has no fill_vertex or fill_fragment.")
		}

		let pipelineDescriptor = MTLRenderPipelineDescriptor()
		pipelineDescriptor.vertexFunction = vertexFunction
		pipelineDescriptor.fragmentFunction = fragmentFunction
		pipelineDescriptor.colorAttachments[0].pixelFormat = .bgra8Unorm
		mode.configure(pipelineDescriptor.colorAttachments[0])

		let pipelineState = try device.makeRenderPipelineState(descriptor: pipelineDescriptor)

		let passDescriptor = MTLRenderPassDescriptor()
		passDescriptor.colorAttachments[0].texture = target
		passDescriptor.colorAttachments[0].loadAction = .clear
		passDescriptor.colorAttachments[0].clearColor = MTLClearColor(
			red: Double(destination.x), green: Double(destination.y), blue: Double(destination.z),
			alpha: Double(destination.w))
		passDescriptor.colorAttachments[0].storeAction = .store

		guard
			let commandBuffer = queue.makeCommandBuffer(),
			let encoder = commandBuffer.makeRenderCommandEncoder(descriptor: passDescriptor)
		else {
			throw BlendRigError.unavailable("The queue would not make a command buffer and its encoder.")
		}

		var colour = source
		encoder.setRenderPipelineState(pipelineState)
		encoder.setFragmentBytes(&colour, length: MemoryLayout<SIMD4<Float>>.stride, index: 0)
		encoder.drawPrimitives(type: .triangle, vertexStart: 0, vertexCount: 3)
		encoder.endEncoding()

		commandBuffer.commit()
		commandBuffer.waitUntilCompleted()

		#expect(commandBuffer.error == nil)

		var bytes = [UInt8](repeating: 0, count: 16)
		target.getBytes(&bytes, bytesPerRow: 8, from: MTLRegionMake2D(0, 0, 2, 2), mipmapLevel: 0)

		let texels = (0..<4).map { Array(bytes[($0 * 4)..<($0 * 4 + 4)]) }
		for texel in texels.dropFirst() {
			#expect(texel == texels[0])
		}
		return [texels[0][2], texels[0][1], texels[0][0], texels[0][3]]
	}
}

/// The 8-bit code the target stores for a channel whose blended value is `value`, after clamping it
/// into the target's range and rounding to the nearest code.
func blendByte(_ value: Float) -> UInt8 {
	UInt8(clamping: Int((min(max(value, 0), 1) * 255).rounded()))
}

/// Checks that `actual` and `expected` hold the same channels within one byte of each other, the slack
/// the GPU's own rounding may take; `comment` says which draw they belong to.
func expectClose(_ actual: [UInt8], _ expected: [UInt8], _ comment: Comment) {
	#expect(actual.count == expected.count, "The drawn and expected colours have different lengths.")
	for index in 0..<min(actual.count, expected.count) {
		let difference = abs(Int(actual[index]) - Int(expected[index]))
		#expect(difference <= 1, comment)
	}
}

/// Every engine blend mode drawn on the GPU and compared with OpenGL's formula for that mode.
struct BlendGPUTests {
	/// The two source/destination pairs every mode is drawn over; each factor changes the result for at
	/// least one of them.
	static let pairs: [(source: SIMD4<Float>, destination: SIMD4<Float>)] = [
		(SIMD4<Float>(0.8, 0.4, 0.2, 0.6), SIMD4<Float>(0.3, 0.5, 0.9, 0.7)),
		(SIMD4<Float>(0.25, 0.75, 0.5, 0.3), SIMD4<Float>(0.6, 0.2, 0.4, 1))
	]

	/// Each mode over both pairs: the bytes the GPU produced must be OpenGL's formula for that mode.
	@Test(arguments: BlendMode.allCases)
	func eachModeBlendsAsOpenGLDoes(mode: BlendMode) throws {
		let rig = try BlendRig()
		for (index, pair) in Self.pairs.enumerated() {
			let expected = try #require(BlendRig.expected(mode, source: pair.source, destination: pair.destination))
			let actual = try rig.draw(mode, source: pair.source, over: pair.destination)
			expectClose(actual, expected, "Source and destination pair \(index).")
		}
	}

	/// Subtractive of white over grey drives its RGB below zero, so it clamps there and alpha stays
	/// fully opaque.
	@Test func subtractiveClampsAtZero() throws {
		let rig = try BlendRig()
		let actual = try rig.draw(
			.subtractive, source: SIMD4<Float>(1, 1, 1, 0.5), over: SIMD4<Float>(0.2, 0.2, 0.2, 0.5))
		expectClose(actual, [0, 0, 0, 255], "Subtractive clamps its RGB at zero.")
	}

	/// Additive of grey over grey pushes every channel past one, so all four clamp to fully lit.
	@Test func additiveClampsAtOne() throws {
		let rig = try BlendRig()
		let actual = try rig.draw(
			.additive, source: SIMD4<Float>(0.8, 0.8, 0.8, 0.8), over: SIMD4<Float>(0.5, 0.5, 0.5, 0.5))
		expectClose(actual, [255, 255, 255, 255], "Additive clamps every channel at one.")
	}

	/// The engine's sprites are premultiplied, so Alpha composites the source over the destination:
	/// each channel is its own colour plus the destination times the source alpha.
	@Test func alphaComposesPremultipliedColour() throws {
		let rig = try BlendRig()
		let actual = try rig.draw(
			.alpha, source: SIMD4<Float>(0.3, 0.15, 0, 0.5), over: SIMD4<Float>(0.2, 0.4, 0.8, 1))
		expectClose(actual, [102, 89, 102, 255], "Premultiplied Alpha composites over the destination.")
	}
}
