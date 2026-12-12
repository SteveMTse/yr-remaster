import Synchronization

/// How far the GPU has got. Command buffers are numbered from 1 as they are created; a
/// resource remembers the number of the last one that used it, and the CPU may change the
/// resource once the GPU has completed that command buffer.
final class GPUProgress: Sendable {
	private let completed = Atomic<UInt64>(0)

	/// The highest command buffer the GPU has completed; every earlier one has completed too,
	/// because one queue completes its command buffers in order.
	var completedSerial: UInt64 {
		completed.load(ordering: .acquiring)
	}

	/// Whether nothing still running on the GPU can use a resource last used by `lastUse`.
	/// A resource never used has `lastUse` 0, which is always idle.
	func isIdle(lastUse: UInt64) -> Bool {
		lastUse <= completedSerial
	}

	/// Called from command-buffer completion handlers, on Metal's threads.
	func complete(_ serial: UInt64) {
		var current = completed.load(ordering: .relaxed)
		while current < serial {
			let (exchanged, original) = completed.compareExchange(
				expected: current, desired: serial, ordering: .acquiringAndReleasing)
			if exchanged {
				return
			}

			current = original
		}
	}
}
