import Metal

/// A render target the engine draws into and then draws with: a BGRA colour texture and a
/// depth buffer, both in GPU-only memory.
final class Framebuffer {
	/// The colour attachment, which the engine samples like any texture.
	let color: Texture
	let depth: any MTLTexture
	/// What binding the framebuffer clears its colour to, like the engine's OpenGL ones.
	let clearColor: MTLClearColor

	init?(device: any MTLDevice, width: Int, height: Int, clearColor: MTLClearColor) {
		let colorDescriptor = MTLTextureDescriptor.texture2DDescriptor(
			pixelFormat: .bgra8Unorm, width: width, height: height, mipmapped: false)
		colorDescriptor.usage = [.renderTarget, .shaderRead]
		colorDescriptor.storageMode = .private
		let depthDescriptor = MTLTextureDescriptor.texture2DDescriptor(
			pixelFormat: .depth32Float, width: width, height: height, mipmapped: false)
		depthDescriptor.usage = .renderTarget
		depthDescriptor.storageMode = .private
		guard let color = device.makeTexture(descriptor: colorDescriptor),
			let depth = device.makeTexture(descriptor: depthDescriptor)
		else {
			return nil
		}

		self.color = Texture(attachment: color)
		self.depth = depth
		self.clearColor = clearColor
	}
}
