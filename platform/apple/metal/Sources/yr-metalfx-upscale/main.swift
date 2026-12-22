// Upscales one PNG image with MetalFX spatial scaling, through the same SpatialUpscaler the game
// would use at run time. It makes the MetalFX column of M6's comparison sheet
// (docs/design/hd-art.md): the classic frame goes in, the upscaled frame comes out.

import CoreGraphics
import Foundation
import ImageIO
import Metal
import UniformTypeIdentifiers
import YRMetalFX

struct ToolError: Error, CustomStringConvertible {
	let description: String
}

/// An image as 8-bit RGBA texels, rows from the top, alpha premultiplied as CoreGraphics keeps it.
struct RGBAImage {
	let width: Int
	let height: Int
	var texels: [UInt8]
}

let sRGB = CGColorSpace(name: CGColorSpace.sRGB)!
let rgbaInfo = CGImageAlphaInfo.premultipliedLast.rawValue

func readPNG(_ url: URL) throws -> RGBAImage {
	guard let source = CGImageSourceCreateWithURL(url as CFURL, nil),
		let image = CGImageSourceCreateImageAtIndex(source, 0, nil)
	else { throw ToolError(description: "\(url.path): not an image") }

	var result = RGBAImage(width: image.width, height: image.height, texels: [UInt8](repeating: 0, count: image.width * image.height * 4))
	let drawn = result.texels.withUnsafeMutableBytes { bytes -> Bool in
		guard let context = CGContext(
			data: bytes.baseAddress, width: image.width, height: image.height, bitsPerComponent: 8,
			bytesPerRow: image.width * 4, space: sRGB, bitmapInfo: rgbaInfo)
		else { return false }
		context.draw(image, in: CGRect(x: 0, y: 0, width: image.width, height: image.height))
		return true
	}
	guard drawn else { throw ToolError(description: "\(url.path): can't draw it as RGBA") }
	return result
}

func writePNG(_ image: RGBAImage, to url: URL) throws {
	var texels = image.texels
	let made = texels.withUnsafeMutableBytes { bytes -> CGImage? in
		CGContext(
			data: bytes.baseAddress, width: image.width, height: image.height, bitsPerComponent: 8,
			bytesPerRow: image.width * 4, space: sRGB, bitmapInfo: rgbaInfo)?.makeImage()
	}
	guard let cgImage = made,
		let destination = CGImageDestinationCreateWithURL(url as CFURL, UTType.png.identifier as CFString, 1, nil)
	else { throw ToolError(description: "\(url.path): can't write a PNG there") }
	CGImageDestinationAddImage(destination, cgImage, nil)
	guard CGImageDestinationFinalize(destination) else { throw ToolError(description: "\(url.path): writing failed") }
}

func upscale(_ input: RGBAImage, scale: Int, device: any MTLDevice) throws -> RGBAImage {
	let outputWidth = input.width * scale
	let outputHeight = input.height * scale
	let upscaler = try SpatialUpscaler(
		device: device, inputWidth: input.width, inputHeight: input.height,
		outputWidth: outputWidth, outputHeight: outputHeight)

	let inputDescriptor = MTLTextureDescriptor.texture2DDescriptor(
		pixelFormat: upscaler.pixelFormat, width: input.width, height: input.height, mipmapped: false)
	inputDescriptor.usage = upscaler.inputUsage
	inputDescriptor.storageMode = .shared
	let outputDescriptor = MTLTextureDescriptor.texture2DDescriptor(
		pixelFormat: upscaler.pixelFormat, width: outputWidth, height: outputHeight, mipmapped: false)
	outputDescriptor.usage = upscaler.outputUsage
	outputDescriptor.storageMode = .private
	let readbackLength = outputWidth * outputHeight * 4
	guard let inputTexture = device.makeTexture(descriptor: inputDescriptor),
		let outputTexture = device.makeTexture(descriptor: outputDescriptor),
		let readback = device.makeBuffer(length: readbackLength, options: .storageModeShared),
		let queue = device.makeCommandQueue(),
		let commandBuffer = queue.makeCommandBuffer()
	else { throw ToolError(description: "the GPU refused a texture, a buffer or a queue") }

	input.texels.withUnsafeBytes { bytes in
		inputTexture.replace(
			region: MTLRegionMake2D(0, 0, input.width, input.height), mipmapLevel: 0,
			withBytes: bytes.baseAddress!, bytesPerRow: input.width * 4)
	}
	upscaler.encode(
		commandBuffer: commandBuffer, input: inputTexture, output: outputTexture,
		contentWidth: input.width, contentHeight: input.height)
	guard let blit = commandBuffer.makeBlitCommandEncoder() else {
		throw ToolError(description: "the GPU refused a blit encoder")
	}
	blit.copy(
		from: outputTexture, sourceSlice: 0, sourceLevel: 0, sourceOrigin: MTLOrigin(x: 0, y: 0, z: 0),
		sourceSize: MTLSize(width: outputWidth, height: outputHeight, depth: 1), to: readback,
		destinationOffset: 0, destinationBytesPerRow: outputWidth * 4, destinationBytesPerImage: readbackLength)
	blit.endEncoding()
	commandBuffer.commit()
	commandBuffer.waitUntilCompleted()
	if let error = commandBuffer.error {
		throw ToolError(description: "the GPU failed: \(error.localizedDescription)")
	}

	let texels = [UInt8](UnsafeRawBufferPointer(start: readback.contents(), count: readbackLength))
	return RGBAImage(width: outputWidth, height: outputHeight, texels: texels)
}

func run(_ arguments: [String]) throws {
	guard arguments.count == 3, let scale = Int(arguments[2]), scale >= 1, scale <= 4 else {
		throw ToolError(description: "usage: yr-metalfx-upscale <input.png> <output.png> <scale 1-4>")
	}
	guard let device = MTLCreateSystemDefaultDevice() else { throw ToolError(description: "no Metal device") }
	let input = try readPNG(URL(fileURLWithPath: arguments[0]))
	try writePNG(try upscale(input, scale: scale, device: device), to: URL(fileURLWithPath: arguments[1]))
}

do {
	try run(Array(CommandLine.arguments.dropFirst()))
} catch {
	FileHandle.standardError.write(Data("yr-metalfx-upscale: \(error)\n".utf8))
	exit(1)
}
