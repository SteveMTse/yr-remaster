import Metal
import Synchronization

/// What the GPU's completion handlers, which run on Metal's threads, hand back to the
/// context's thread: the GPU time of the last frame, and the first command buffer that failed.
final class GPUReports: Sendable {
	/// GPU time of the frame's command buffers that completed before the one presenting it.
	private let frameSoFar = Atomic<UInt64>(0)
	private let lastFrame = Atomic<UInt64>(0)
	private let firstError = Mutex<String?>(nil)

	/// Records that `buffer` completed; `endsFrame` when it is the one that presented a frame.
	func completed(_ buffer: any MTLCommandBuffer, endsFrame: Bool) {
		if let error = buffer.error {
			firstError.withLock { $0 = $0 ?? error.localizedDescription }
		}

		let nanoseconds = UInt64(max(0, buffer.gpuEndTime - buffer.gpuStartTime) * 1e9)
		if endsFrame {
			lastFrame.store(frameSoFar.exchange(0, ordering: .relaxed) + nanoseconds, ordering: .relaxed)
		} else {
			frameSoFar.add(nanoseconds, ordering: .relaxed)
		}
	}

	var lastFrameMilliseconds: Double {
		Double(lastFrame.load(ordering: .relaxed)) / 1e6
	}

	/// The first error since the last call, if any command buffer failed.
	func takeError() -> String? {
		firstError.withLock { error in
			defer { error = nil }
			return error
		}
	}
}
