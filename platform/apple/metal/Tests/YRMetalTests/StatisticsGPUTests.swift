import CYRMetal
import Metal
import Testing
@testable import YRMetal

/// Two triangles over the whole target in one colour, so the counters below are the only thing under test.
private let fullQuad = GPURig.quad(left: -1, bottom: -1, right: 1, top: 1, color: SIMD4<Float>(1, 0, 0, 1))

/// The engine's performance graph and the benchmark read these counters, so each one must count what its comment says.
struct StatisticsGPUTests {
	/// A frame only counts once it has been presented, so an unfinished frame must not show up in the graph.
	@Test func aPresentCountsAFrame() throws {
		let rig = try GPURig()
		#expect(rig.context.statistics().frames == 0)

		rig.context.present()
		#expect(rig.context.statistics().frames == 1)

		rig.context.present()
		#expect(rig.context.statistics().frames == 2)
	}

	/// The benchmark reports the bytes the engine wrote, so a vertex upload must be counted in full.
	@Test func aVertexWriteCountsItsBytes() throws {
		let rig = try drawingRig()
		try rig.fill(fullQuad)
		#expect(rig.context.statistics().upload_bytes == 6 * 32)
	}

	/// The graph counts the work the renderer did, so every draw call has to be counted, not just the first.
	@Test func everyDrawIsCounted() throws {
		let rig = try drawingRig()
		try rig.fill(fullQuad)
		try rig.fill(fullQuad)
		#expect(rig.context.statistics().draws == 2)
	}

	/// Two draws into the same framebuffer are one pass, so the pass counter must not follow the draw counter.
	@Test func drawsIntoOneFramebufferShareARenderPass() throws {
		let rig = try drawingRig()
		try rig.fill(fullQuad)
		try rig.fill(fullQuad)
		rig.context.present()
		#expect(rig.context.statistics().render_passes == 1)
	}

	/// An offscreen context has no window to wait for, so its wait must read as zero rather than as a fake cost.
	@Test func anOffscreenFrameWaitsForNoDrawable() throws {
		let rig = try drawingRig()
		try rig.fill(fullQuad)
		rig.context.present()
		#expect(rig.context.statistics().drawable_wait_milliseconds == 0)
	}

	/// A rig with a 2 × 2 framebuffer bound, so its draws land somewhere.
	private func drawingRig() throws -> GPURig {
		let rig = try GPURig()
		_ = try rig.framebuffer(width: 2, height: 2)
		return rig
	}
}
