import Metal
import MetalFX

/// Why a spatial upscaler can't be made.
public enum SpatialUpscalerError: Error, Equatable {
	/// The GPU has no MetalFX spatial scaling.
	case unsupportedDevice
	/// MetalFX refused the sizes or formats.
	case scalerUnavailable
	/// An input or output size of zero.
	case emptySize
}

/// MetalFX spatial upscaling of one frame size to another: the run-time HD candidate of
/// docs/design/hd-art.md, which upscales the composed classic world frame instead of the sprites.
/// The scaler is made once per pair of sizes, since making one compiles its kernels.
public final class SpatialUpscaler {
	public let inputWidth: Int
	public let inputHeight: Int
	public let outputWidth: Int
	public let outputHeight: Int
	public let pixelFormat: MTLPixelFormat

	private let scaler: any MTLFXSpatialScaler

	/// The usage the input texture must have been made with.
	public var inputUsage: MTLTextureUsage { scaler.colorTextureUsage }
	/// The usage the output texture must have been made with.
	public var outputUsage: MTLTextureUsage { scaler.outputTextureUsage }

	/// A scaler from `inputWidth` × `inputHeight` to `outputWidth` × `outputHeight` texels of
	/// `pixelFormat`. The game's frames hold sRGB-encoded values in a linear format, so MetalFX is
	/// told the colour is perceptual, as Apple advises for such data.
	public init(
		device: any MTLDevice, inputWidth: Int, inputHeight: Int, outputWidth: Int, outputHeight: Int,
		pixelFormat: MTLPixelFormat = .rgba8Unorm
	) throws {
		guard inputWidth > 0, inputHeight > 0, outputWidth > 0, outputHeight > 0 else {
			throw SpatialUpscalerError.emptySize
		}
		guard MTLFXSpatialScalerDescriptor.supportsDevice(device) else {
			throw SpatialUpscalerError.unsupportedDevice
		}

		let descriptor = MTLFXSpatialScalerDescriptor()
		descriptor.inputWidth = inputWidth
		descriptor.inputHeight = inputHeight
		descriptor.outputWidth = outputWidth
		descriptor.outputHeight = outputHeight
		descriptor.colorTextureFormat = pixelFormat
		descriptor.outputTextureFormat = pixelFormat
		descriptor.colorProcessingMode = .perceptual
		guard let scaler = descriptor.makeSpatialScaler(device: device) else {
			throw SpatialUpscalerError.scalerUnavailable
		}

		self.inputWidth = inputWidth
		self.inputHeight = inputHeight
		self.outputWidth = outputWidth
		self.outputHeight = outputHeight
		self.pixelFormat = pixelFormat
		self.scaler = scaler
	}

	/// Encodes the upscaling of `input`'s top-left `contentWidth` × `contentHeight` texels into
	/// the whole of `output`. The world buffer is larger than the view it holds (a power of two),
	/// so only its content rectangle is read.
	public func encode(
		commandBuffer: any MTLCommandBuffer, input: any MTLTexture, output: any MTLTexture,
		contentWidth: Int, contentHeight: Int
	) {
		precondition(contentWidth > 0 && contentWidth <= inputWidth, "content wider than the input")
		precondition(contentHeight > 0 && contentHeight <= inputHeight, "content taller than the input")
		scaler.colorTexture = input
		scaler.outputTexture = output
		scaler.inputContentWidth = contentWidth
		scaler.inputContentHeight = contentHeight
		scaler.encode(commandBuffer: commandBuffer)
	}
}
