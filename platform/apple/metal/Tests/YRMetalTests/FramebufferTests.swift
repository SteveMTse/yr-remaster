import Metal
import Testing
@testable import YRMetal

/// A framebuffer of 64 × 32 on the real default device.
private func makeFramebuffer() throws -> Framebuffer {
	let device = try #require(MTLCreateSystemDefaultDevice())
	return try #require(Framebuffer(device: device, width: 64, height: 32,
		clearColor: MTLClearColor(red: 0, green: 0, blue: 0, alpha: 1)))
}

/// The pipelines draw into `.bgra8Unorm` colour and `.depth32Float` depth, so a framebuffer in any
/// other format would fail every draw.
@Test func aFramebufferMakesTargetsInThePipelinesFormats() throws {
	let framebuffer = try makeFramebuffer()
	let color = try #require(framebuffer.color.current)

	#expect(color.pixelFormat == .bgra8Unorm)
	#expect(color.usage == [.renderTarget, .shaderRead])
	#expect(color.storageMode == .private)
	#expect(framebuffer.depth.pixelFormat == .depth32Float)
	#expect(framebuffer.depth.usage == .renderTarget)
	#expect(framebuffer.depth.storageMode == .private)
	#expect(framebuffer.color.isAttachment)
}

/// A render pass needs its targets the same size, and the engine reads the colour texture's size back
/// as the size of the texture it samples.
@Test func bothTargetsHaveTheFramebuffersSize() throws {
	let framebuffer = try makeFramebuffer()

	#expect(framebuffer.color.width == 64)
	#expect(framebuffer.color.height == 32)
	#expect(framebuffer.depth.width == 64)
	#expect(framebuffer.depth.height == 32)
}
