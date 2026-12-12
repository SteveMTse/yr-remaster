import Metal
import Testing

@testable import YRMetal

/// The blend factors and equations each engine blend mode sets on a pipeline's colour
/// attachment, compared with what the engine's OpenGL renderer sets, so that sprites, shadows
/// and effects composite the same on both renderers.
struct BlendModeTableTests {
	/// An attachment from a fresh pipeline descriptor, as `Shader` makes them.
	private func freshAttachment() throws -> MTLRenderPipelineColorAttachmentDescriptor {
		try #require(MTLRenderPipelineDescriptor().colorAttachments[0])
	}

	/// The engine passes its C# BlendMode byte across the C interface: a reordered
	/// case would draw every sprite of one mode in another.
	@Test func theRawValuesAreTheEnginesBytes() {
		let expected: [BlendMode] = [
			.none, .alpha, .additive, .subtractive, .multiply, .multiplicative,
			.doubleMultiplicative, .lowAdditive, .screen, .translucent
		]
		#expect(BlendMode.allCases == expected)
		#expect(BlendMode.allCases.map(\.rawValue) == Array(Int32(0)...Int32(9)))
	}

	/// None draws opaque, as OpenGL does with blending disabled; blending zero alpha in
	/// would erase what is drawn.
	@Test func noneDisablesBlending() throws {
		let attachment = try freshAttachment()
		BlendMode.none.configure(attachment)
		#expect(!attachment.isBlendingEnabled)
	}

	/// Each mode must composite exactly as the OpenGL renderer does, or shadows,
	/// lights and effects look different on Metal.
	@Test func eachBlendingModeSetsOpenGLsFactors() throws {
		for mode in BlendMode.allCases {
			guard let reference = OpenGLBlend.of(mode) else {
				continue
			}

			let attachment = try freshAttachment()
			mode.configure(attachment)

			#expect(attachment.isBlendingEnabled, "\(mode)")
			#expect(attachment.sourceRGBBlendFactor == reference.source, "\(mode)")
			#expect(attachment.sourceAlphaBlendFactor == reference.source, "\(mode)")
			#expect(attachment.destinationRGBBlendFactor == reference.destination, "\(mode)")
			#expect(attachment.destinationAlphaBlendFactor == reference.destination, "\(mode)")
			#expect(attachment.rgbBlendOperation == reference.rgbOperation, "\(mode)")
			#expect(attachment.alphaBlendOperation == .add, "\(mode)")
		}
	}

	/// A mode with no OpenGL blending in the reference would silently draw opaque.
	@Test func onlyNoneHasNoOpenGLBlending() {
		let modesWithNoOpenGL = BlendMode.allCases.filter { OpenGLBlend.of($0) == nil }
		#expect(modesWithNoOpenGL == [.none])
	}

	/// One pipeline descriptor is configured for one mode after another, so a field the
	/// previous mode set must not survive.
	@Test func reconfiguringReplacesEveryField() throws {
		let attachment = try freshAttachment()

		BlendMode.subtractive.configure(attachment)
		BlendMode.alpha.configure(attachment)

		let alpha = try #require(OpenGLBlend.of(.alpha))

		#expect(attachment.rgbBlendOperation == .add)
		#expect(attachment.sourceRGBBlendFactor == alpha.source)
		#expect(attachment.sourceAlphaBlendFactor == alpha.source)
		#expect(attachment.destinationRGBBlendFactor == alpha.destination)
		#expect(attachment.destinationAlphaBlendFactor == alpha.destination)

		BlendMode.none.configure(attachment)
		#expect(!attachment.isBlendingEnabled)
	}
}
