import Metal
import Testing
import YRMetalFX

/// Runs `upscaler` over the top-left `content` of an input whose texel in column x and row y is `texel(x, y)`, and
/// reads the whole output back.
private func upscale(
	_ upscaler: SpatialUpscaler, content: (width: Int, height: Int), device: any MTLDevice,
	texel: (_ x: Int, _ y: Int) -> [UInt8]
) throws -> [UInt8] {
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

	let texels = (0..<upscaler.inputHeight).flatMap { y in (0..<upscaler.inputWidth).flatMap { x in texel(x, y) } }
	texels.withUnsafeBytes {
		inputTexture.replace(
			region: MTLRegionMake2D(0, 0, upscaler.inputWidth, upscaler.inputHeight), mipmapLevel: 0,
			withBytes: $0.baseAddress!, bytesPerRow: upscaler.inputWidth * 4)
	}
	upscaler.encode(
		commandBuffer: commandBuffer, input: inputTexture, output: outputTexture,
		contentWidth: content.width, contentHeight: content.height)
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
		let output = try upscale(upscaler, content: (16, 8), device: device) { _, _ in texel }
		for (index, value) in output.enumerated() {
			#expect(abs(Int(value) - Int(texel[index % 4])) <= 2, "texel \(index / 4) channel \(index % 4)")
		}
	}

	@Test(arguments: [2, 4])
	func eachQuarterKeepsItsPlaceAndColour(scale: Int) throws {
		// A picture without edges looks the same when it is mirrored, upside down or shifted.
		let colours: [[UInt8]] = [[200, 40, 40, 255], [40, 200, 40, 255], [40, 40, 200, 255], [200, 200, 40, 255]]
		let upscaler = try SpatialUpscaler(
			device: device, inputWidth: 16, inputHeight: 24, outputWidth: 16 * scale, outputHeight: 24 * scale)
		let output = try upscale(upscaler, content: (16, 24), device: device) { x, y in
			colours[y / 12 * 2 + x / 8]
		}
		for (quarter, colour) in colours.enumerated() {
			let (x, y) = ((quarter % 2 * 8 + 4) * scale, (quarter / 2 * 12 + 6) * scale)
			let middle = output[((y * upscaler.outputWidth + x) * 4)...].prefix(4)
			for (value, expected) in zip(middle, colour) {
				#expect(abs(Int(value) - Int(expected)) <= 4, "the middle of quarter \(quarter) is \(Array(middle))")
			}
		}
	}

	@Test func readsOnlyTheContent() throws {
		// The world buffer is larger than the view that it holds: what lies beside the view isn't drawn.
		let view: [UInt8] = [40, 200, 40, 255]
		let upscaler = try SpatialUpscaler(
			device: device, inputWidth: 32, inputHeight: 32, outputWidth: 32, outputHeight: 32)
		let output = try upscale(upscaler, content: (16, 16), device: device) { x, y in
			x < 16 && y < 16 ? view : [200, 40, 200, 255]
		}
		for y in 0..<28 {
			for x in 0..<28 {
				let texel = output[((y * 32 + x) * 4)...].prefix(4)
				let isView = zip(texel, view).allSatisfy { abs(Int($0) - Int($1)) <= 4 }
				#expect(isView, "\(x), \(y) is \(Array(texel))")
			}
		}
	}

	@Test func refusesEmptySizes() {
		#expect(throws: SpatialUpscalerError.emptySize) {
			_ = try SpatialUpscaler(device: device, inputWidth: 0, inputHeight: 8, outputWidth: 16, outputHeight: 16)
		}
	}
}
