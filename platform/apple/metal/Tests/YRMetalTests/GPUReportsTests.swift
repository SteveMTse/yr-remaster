import Metal
import Testing
@testable import YRMetal

// The perf graph shows each frame's GPU time, which the frame's command buffers add up to as they complete.

/// Commits a command buffer that fills `scratch`, so the GPU has work to time, and waits for it.
private func finishedCommandBuffer(_ queue: any MTLCommandQueue, _ scratch: any MTLBuffer) throws
	-> any MTLCommandBuffer {
	let buffer = try #require(queue.makeCommandBuffer())
	let encoder = try #require(buffer.makeBlitCommandEncoder())
	encoder.fill(buffer: scratch, range: 0..<scratch.length, value: 7)
	encoder.endEncoding()
	buffer.commit()
	buffer.waitUntilCompleted()
	try #require(buffer.gpuEndTime > buffer.gpuStartTime, "the GPU timed none of the work")
	return buffer
}

/// The GPU time `buffer` took, in seconds.
private func seconds(_ buffer: any MTLCommandBuffer) -> Double {
	buffer.gpuEndTime - buffer.gpuStartTime
}

/// A queue, and a buffer for its command buffers to fill.
private func makeQueue() throws -> (queue: any MTLCommandQueue, scratch: any MTLBuffer) {
	let device = try #require(MTLCreateSystemDefaultDevice())
	let queue = try #require(device.makeCommandQueue())
	let scratch = try #require(device.makeBuffer(length: 4 * 1024 * 1024, options: .storageModePrivate))
	return (queue, scratch)
}

/// A frame drawn in several command buffers costs the GPU all of them, so the graph must show their sum.
@Test func aFramesGPUTimeIsTheSumOfItsCommandBuffers() throws {
	let (queue, scratch) = try makeQueue()
	let reports = GPUReports()
	let first = try finishedCommandBuffer(queue, scratch)
	let second = try finishedCommandBuffer(queue, scratch)

	reports.completed(first, endsFrame: false)
	reports.completed(second, endsFrame: true)
	#expect(abs(reports.lastFrameMilliseconds - (seconds(first) + seconds(second)) * 1000) < 0.0001)
}

/// The graph shows the last whole frame, so work of the next one must not change it before that frame ends.
@Test func aCommandBufferThatEndsNoFrameLeavesTheLastFrameAsItWas() throws {
	let (queue, scratch) = try makeQueue()
	let reports = GPUReports()
	reports.completed(try finishedCommandBuffer(queue, scratch), endsFrame: true)
	let shown = reports.lastFrameMilliseconds

	reports.completed(try finishedCommandBuffer(queue, scratch), endsFrame: false)
	#expect(reports.lastFrameMilliseconds == shown)
}

/// Each frame's time must start from nothing, or the graph would climb with every frame.
@Test func eachFrameCountsOnlyItsOwnCommandBuffers() throws {
	let (queue, scratch) = try makeQueue()
	let reports = GPUReports()
	reports.completed(try finishedCommandBuffer(queue, scratch), endsFrame: false)
	reports.completed(try finishedCommandBuffer(queue, scratch), endsFrame: true)

	let last = try finishedCommandBuffer(queue, scratch)
	reports.completed(last, endsFrame: true)
	#expect(abs(reports.lastFrameMilliseconds - seconds(last) * 1000) < 0.0001)
}

/// A failed command buffer reaches the engine as a report, so command buffers that succeed must leave none.
@Test func nothingIsReportedWhileEveryCommandBufferSucceeds() throws {
	let (queue, scratch) = try makeQueue()
	let reports = GPUReports()
	reports.completed(try finishedCommandBuffer(queue, scratch), endsFrame: false)
	reports.completed(try finishedCommandBuffer(queue, scratch), endsFrame: true)

	#expect(reports.takeError() == nil)
}
