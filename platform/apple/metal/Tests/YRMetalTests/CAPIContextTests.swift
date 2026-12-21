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
		yrm_context_stats(context, &stats, Int32(MemoryLayout<yrm_stats>.size))
		#expect(stats.frames == 0)
		#expect(stats.draws == 0)
		#expect(stats.render_passes == 0)
		#expect(stats.upload_bytes == 0)
	}
}

/// A caller's NULL must be skipped, not written through.
@Test func statsIntoNoBufferAreSkippedQuietly() throws {
	try withContext { context in
		yrm_context_stats(context, nil, Int32(MemoryLayout<yrm_stats>.size))
		#expect(nextMessage(context) == nil)
	}
}

/// The game's assembly may be older than the library and have a shorter struct, behind which its own memory goes on.
@Test(arguments: [0, 8, -1]) func statsFillNoMoreThanTheCallersStruct(size: Int32) throws {
	try withContext { context in
		yrm_present(context)
		var stats = yrm_stats(
			frames: 77, shown_frames: 77, draws: 77, render_passes: 77, splits: 77, folds: 77, upload_bytes: 77, ring_bytes: 77,
			gpu_milliseconds: 77, drawable_wait_milliseconds: 77, gpu_wait_milliseconds: 77, peak_allocated_bytes: 77)
		yrm_context_stats(context, &stats, size)
		#expect(stats.frames == (size == 8 ? 1 : 77))
		#expect(stats.shown_frames == 77)
		#expect(stats.peak_allocated_bytes == 77)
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
		yrm_context_stats(context, &stats, Int32(MemoryLayout<yrm_stats>.size))
		#expect(stats.frames == 2)
		#expect(nextMessage(context) == nil)
	}
}
