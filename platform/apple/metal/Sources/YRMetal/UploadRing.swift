import Metal

/// Where an upload went: at byte `offset` of `buffer`.
struct RingSpan {
	let buffer: any MTLBuffer
	let offset: Int
}

/// Vertex data the CPU writes while the GPU may still be reading the buffer it belongs to.
/// A chunk is only handed out again once every command buffer that could read it has
/// completed, so an upload never overwrites bytes the GPU hasn't drawn yet.
final class UploadRing {
	/// Every upload starts at a multiple of this, enough for any vertex attribute.
	static let alignment = 16

	/// A chunk and the number of the last command buffer that may still read it; `0` means no
	/// command buffer has used it yet, so it is idle from the start.
	private struct Chunk {
		let buffer: any MTLBuffer
		var lastUse: UInt64
	}

	private let device: any MTLDevice
	private let progress: GPUProgress
	private let chunkSize: Int

	/// Chunks in creation order. `currentIndex` is the one uploads fill; reuse walks on from it,
	/// so the chunk just written is the last one considered again and the oldest data goes first.
	private var chunks: [Chunk] = []
	private var currentIndex: Int?
	private var head = 0

	/// The bytes uploaded since the ring was made.
	private(set) var uploadedBytes: UInt64 = 0

	init(device: any MTLDevice, progress: GPUProgress, chunkSize: Int = 4 << 20) {
		self.device = device
		self.progress = progress
		self.chunkSize = chunkSize
	}

	/// Copies `length` bytes (more than 0) from `bytes` into the ring for command buffer
	/// `serial`, which may read them until it completes, and returns where they went.
	func upload(_ bytes: UnsafeRawPointer, length: Int, serial: UInt64) -> RingSpan {
		precondition(length > 0, "an upload has at least one byte")
		uploadedBytes += UInt64(length)
		guard length <= chunkSize else {
			let buffer = makeBuffer(length: length)
			buffer.contents().copyMemory(from: bytes, byteCount: length)
			return RingSpan(buffer: buffer, offset: 0)
		}

		let (index, offset) = place(length)
		head = offset + length
		chunks[index].lastUse = max(chunks[index].lastUse, serial)
		chunks[index].buffer.contents().advanced(by: offset).copyMemory(from: bytes, byteCount: length)

		return RingSpan(buffer: chunks[index].buffer, offset: offset)
	}

	/// The chunks the ring keeps; an upload too large for a chunk isn't kept.
	var chunkCount: Int { chunks.count }

	/// Where `length` bytes go: after the current chunk's head if they fit, otherwise at the
	/// start of the first idle chunk after it, or of a new chunk. The chunk becomes current.
	private func place(_ length: Int) -> (chunk: Int, offset: Int) {
		if let current = currentIndex {
			let offset = Self.roundUp(head)
			if offset + length <= chunkSize {
				return (current, offset)
			}
		}

		let index = idleChunk() ?? appendChunk()
		currentIndex = index
		return (index, 0)
	}

	/// The first chunk the GPU is done with, looking from the one after the current chunk, so the
	/// chunk written longest ago is reused first.
	private func idleChunk() -> Int? {
		let start = currentIndex.map { $0 + 1 } ?? 0
		for step in 0..<chunks.count {
			let index = (start + step) % chunks.count
			if progress.isIdle(lastUse: chunks[index].lastUse) {
				return index
			}
		}

		return nil
	}

	private func appendChunk() -> Int {
		chunks.append(Chunk(buffer: makeBuffer(length: chunkSize), lastUse: 0))
		return chunks.count - 1
	}

	/// The first multiple of `alignment` at or after `value`, so every upload starts where any
	/// vertex attribute can be read from.
	private static func roundUp(_ value: Int) -> Int {
		(value + alignment - 1) / alignment * alignment
	}

	/// The CPU only writes these buffers, so they are write-combined.
	private func makeBuffer(length: Int) -> any MTLBuffer {
		guard let buffer = device.makeBuffer(
			length: length, options: [.storageModeShared, .cpuCacheModeWriteCombined]) else {
			fatalError("Upload ring ran out of GPU memory for \(length) bytes.")
		}

		return buffer
	}
}
