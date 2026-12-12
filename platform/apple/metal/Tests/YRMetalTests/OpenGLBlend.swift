import Metal

@testable import YRMetal

/// How the engine's OpenGL renderer blends in one mode (Sdl2GraphicsContext.SetBlendMode), in
/// Metal's names: the reference the Metal blend modes are tested against. `glBlendFunc` gives RGB
/// and alpha the same factors, and only Subtractive changes the equation, for RGB alone.
struct OpenGLBlend {
	let source: MTLBlendFactor
	let destination: MTLBlendFactor
	let rgbOperation: MTLBlendOperation

	/// The blending of `mode`, or nil for None, which draws with blending disabled.
	static func of(_ mode: BlendMode) -> OpenGLBlend? {
		switch mode {
		case .none:
			nil
		case .alpha:
			OpenGLBlend(source: .one, destination: .oneMinusSourceAlpha, rgbOperation: .add)
		case .additive:
			OpenGLBlend(source: .one, destination: .one, rgbOperation: .add)
		case .subtractive:
			OpenGLBlend(source: .one, destination: .one, rgbOperation: .reverseSubtract)
		case .multiply:
			OpenGLBlend(source: .destinationColor, destination: .oneMinusSourceAlpha, rgbOperation: .add)
		case .multiplicative:
			OpenGLBlend(source: .zero, destination: .sourceColor, rgbOperation: .add)
		case .doubleMultiplicative:
			OpenGLBlend(source: .destinationColor, destination: .sourceColor, rgbOperation: .add)
		case .lowAdditive:
			OpenGLBlend(source: .destinationColor, destination: .one, rgbOperation: .add)
		case .screen:
			OpenGLBlend(source: .sourceColor, destination: .oneMinusSourceColor, rgbOperation: .add)
		case .translucent:
			OpenGLBlend(source: .destinationColor, destination: .oneMinusDestinationColor, rgbOperation: .add)
		}
	}
}
