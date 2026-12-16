import Metal
import Testing
import YRMetalFX

/// Runs `upscaler` over a uniform input of `texel` and reads the whole output back.
private func upscaleUniform(_ upscaler: SpatialUpscaler, texel: [UInt8], device: any MTLDevice) throws -> [UInt8] {
	let input = MTLTextureDescriptor.texture2DDescriptor(
		pixelFormat: upscaler.pixelFormat, width: upscaler.inputWidth, height: upscaler.inputHeight, mipmapped: false)
	input.usage = upscaler.inputUsage
	input.storageMode = .shared
	let output = MTLTextureDescriptor.texture2DDescriptor(
		pixelFormat: upscaler.pixelFormat, width: upscaler.outputWidth, height: upscaler.outputHeight,
		mipmapped: false)
	output.usage = upscaler.outputUsage
	output.storageMode = .private
	let length = upscaler.outputWidth * upscaler.outputHeight * 4
	let inputTexture = try #require(device.makeTexture(descriptor: input))
	let outputTexture = try #require(device.makeTexture(descriptor: output))
	let readback = try #require(device.makeBuffer(length: length, options: .storageModeShared))
	let commandBuffer = try #require(device.makeCommandQueue()?.makeCommandBuffer())

	let texels = [UInt8]((0..<upscaler.inputWidth * upscaler.inputHeight).flatMap { _ in texel })
	texels.withUnsafeBytes {
		inputTexture.replace(
			region: MTLRegionMake2D(0, 0, upscaler.inputWidth, upscaler.inputHeight), mipmapLevel: 0,
			withBytes: $0.baseAddress!, bytesPerRow: upscaler.inputWidth * 4)
	}
	upscaler.encode(
		commandBuffer: commandBuffer, input: inputTexture, output: outputTexture,
		contentWidth: upscaler.inputWidth, contentHeight: upscaler.inputHeight)
	let blit = try #require(commandBuffer.makeBlitCommandEncoder())
	blit.copy(
		from: outputTexture, sourceSlice: 0, sourceLevel: 0, sourceOrigin: MTLOrigin(x: 0, y: 0, z: 0),
		sourceSize: MTLSize(width: upscaler.outputWidth, height: upscaler.outputHeight, depth: 1), to: readback,
		destinationOffset: 0, destinationBytesPerRow: upscaler.outputWidth * 4, destinationBytesPerImage: length)
	blit.endEncoding()
	commandBuffer.commit()
	commandBuffer.waitUntilCompleted()
	#expect(commandBuffer.error == nil)
	return [UInt8](UnsafeRawBufferPointer(start: readback.contents(), count: length))
}

@Suite struct SpatialUpscalerTests {
	let device = MTLCreateSystemDefaultDevice()!

	@Test(arguments: [2, 4])
	func uniformColourStaysUniform(scale: Int) throws {
		// An upscaler adds detail at edges; a frame without edges must come out as it went in, or
		// the run-time column of the comparison sheet would shift every colour.
		let upscaler = try SpatialUpscaler(
			device: device, inputWidth: 16, inputHeight: 8, outputWidth: 16 * scale, outputHeight: 8 * scale)
		let texel: [UInt8] = [200, 80, 40, 255]
		let output = try upscaleUniform(upscaler, texel: texel, device: device)
		for (index, value) in output.enumerated() {
			#expect(abs(Int(value) - Int(texel[index % 4])) <= 2, "texel \(index / 4) channel \(index % 4)")
		}
	}

	@Test func refusesEmptySizes() {
		#expect(throws: SpatialUpscalerError.emptySize) {
			_ = try SpatialUpscaler(device: device, inputWidth: 0, inputHeight: 8, outputWidth: 16, outputHeight: 16)
		}
	}
}
