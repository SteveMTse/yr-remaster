import Metal

/// The engine's blend modes (its BlendMode enum; YRM_BLEND_* in yrmetal.h), blending as
/// the engine's OpenGL renderer does.
enum BlendMode: Int32, CaseIterable {
	case none = 0
	case alpha = 1
	case additive = 2
	case subtractive = 3
	case multiply = 4
	case multiplicative = 5
	case doubleMultiplicative = 6
	case lowAdditive = 7
	case screen = 8
	case translucent = 9

	/// Sets `attachment` up to blend in this mode.
	func configure(_ attachment: MTLRenderPipelineColorAttachmentDescriptor) {
		switch self {
		case .none:
			attachment.isBlendingEnabled = false
		case .alpha:
			set(attachment, source: .one, destination: .oneMinusSourceAlpha)
		case .additive:
			set(attachment, source: .one, destination: .one)
		case .subtractive:
			set(attachment, source: .one, destination: .one, rgbOperation: .reverseSubtract)
		case .multiply:
			set(attachment, source: .destinationColor, destination: .oneMinusSourceAlpha)
		case .multiplicative:
			set(attachment, source: .zero, destination: .sourceColor)
		case .doubleMultiplicative:
			set(attachment, source: .destinationColor, destination: .sourceColor)
		case .lowAdditive:
			set(attachment, source: .destinationColor, destination: .one)
		case .screen:
			set(attachment, source: .sourceColor, destination: .oneMinusSourceColor)
		case .translucent:
			set(attachment, source: .destinationColor, destination: .oneMinusDestinationColor)
		}
	}

	/// glBlendFunc takes one factor pair for both RGB and alpha, so the same factors go to all
	/// four Metal slots; only subtractive changes the equation (reverse subtract for RGB while
	/// alpha still adds).
	private func set(_ attachment: MTLRenderPipelineColorAttachmentDescriptor, source: MTLBlendFactor,
		destination: MTLBlendFactor, rgbOperation: MTLBlendOperation = .add) {
		attachment.isBlendingEnabled = true
		attachment.sourceRGBBlendFactor = source
		attachment.sourceAlphaBlendFactor = source
		attachment.destinationRGBBlendFactor = destination
		attachment.destinationAlphaBlendFactor = destination
		attachment.rgbBlendOperation = rgbOperation
		attachment.alphaBlendOperation = .add
	}
}
