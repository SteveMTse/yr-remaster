import CYRMetal
import Metal
import Testing

/// The GPU's name, read through the C API into a buffer of `capacity` bytes: the text, and the bytes copied.
private func deviceName(_ context: OpaquePointer, capacity: Int) -> (text: String, copied: Int32) {
	var buffer = [CChar](repeating: 0, count: capacity)
	let copied = buffer.withUnsafeMutableBufferPointer {
		yrm_context_device_name(context, $0.baseAddress, Int32($0.count))
	}
	return (text(of: buffer), copied)
}

/// The engine logs the renderer as "Metal (<GPU>)", so the name must come through whole.
@Test func theDeviceNameIsTheGPUsName() throws {
	try withContext { context in
		let name = try #require(MTLCreateSystemDefaultDevice()?.name)
		let read = deviceName(context, capacity: 256)
		#expect(read.text == name)
		#expect(Int(read.copied) == name.utf8.count)
	}
}

/// A name cut without its terminator would send the engine reading past its buffer.
@Test func aDeviceNameCutToItsBufferStaysTerminated() throws {
	try withContext { context in
		let name = try #require(MTLCreateSystemDefaultDevice()?.name)
		let read = deviceName(context, capacity: 5)
		#expect(read.text == String(name.prefix(4)))
		#expect(read.copied == 4)
	}
}

/// The perf graph and the benchmark read these counters as totals since the context began, so they start at zero.
@Test func aNewContextHasCountedNothing() throws {
	try withContext { context in
		var stats = yrm_stats()
		yrm_context_stats(context, &stats)
		#expect(stats.frames == 0)
		#expect(stats.draws == 0)
		#expect(stats.render_passes == 0)
		#expect(stats.upload_bytes == 0)
	}
}

/// A caller's NULL must be skipped, not written through.
@Test func statsIntoNoBufferAreSkippedQuietly() throws {
	try withContext { context in
		yrm_context_stats(context, nil)
		#expect(nextMessage(context) == nil)
	}
}

/// Without a window, presenting still ends the frame, so offscreen frames are counted as the window's would be.
@Test func aWindowlessContextPresentsFrames() throws {
	try withContext { context in
		yrm_context_set_vsync(context, true)
		yrm_bind_window(context)
		yrm_present(context)
		yrm_present(context)

		var stats = yrm_stats()
		yrm_context_stats(context, &stats)
		#expect(stats.frames == 2)
		#expect(nextMessage(context) == nil)
	}
}
