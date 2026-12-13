import Testing

@testable import YRMetal

/// The window's passes, drawn into an offscreen window's drawables and read back after they were presented.
struct WindowPassGPUTests {
	private static let blackPixel: [UInt8] = [0, 0, 0, 255]

	/// OpenGL clears the window when asked, whatever is bound when the frame is presented, so a window clear still
	/// pending when a framebuffer was bound must be presented all the same.
	@Test func aWindowClearPendingWhenAFramebufferIsBoundIsPresented() throws {
		let rig = try GPURig(window: (width: 4, height: 4))
		let window = try #require(rig.window)
		rig.context.clear(color: true, depth: true)
		_ = try rig.framebuffer(width: 2, height: 2)
		try rig.fill(GPURig.quad(left: -1, bottom: -1, right: 1, top: 1, color: SIMD4(0, 0, 1, 1)))

		rig.context.present()
		try rig.waitForGPU()

		#expect(window.drawablesTaken == 1)
		#expect(window.framesEnded == [true])
		#expect(try window.lastDrawablePixels() == Array(repeating: Array(repeating: Self.blackPixel, count: 4), count: 4))
		#expect(rig.context.nextMessage() == nil)
	}
}
