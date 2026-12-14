import Metal

/// A vertex buffer the engine writes and draws: a base buffer, plus the pieces written while
/// the GPU could still read the base (docs/design/metal-renderer.md, "Vertex buffers").
final class VertexBuffer {
	let vertexSize: Int
	let vertexCount: Int
	let base: any MTLBuffer
	/// The last command buffer that may read or write `base`.
	var lastUse: UInt64 = 0
	/// Where vertices written while the base was busy are, until they are folded into it.
	private(set) var pieces: PieceMap<any MTLBuffer>

	init?(device: any MTLDevice, vertexSize: Int, vertexCount: Int) {
		guard vertexSize > 0, vertexCount >= 0 else {
			return nil
		}

		// OpenGL makes a buffer of no vertices, and the engine asks for one when no voxel model loaded, but Metal
		// makes no empty buffer: this one gets a vertex's bytes, which no write or draw reaches past the count.
		guard let base = device.makeBuffer(
			length: vertexSize * max(vertexCount, 1), options: [.storageModeShared, .cpuCacheModeWriteCombined]) else {
			return nil
		}

		self.vertexSize = vertexSize
		self.vertexCount = vertexCount
		self.base = base
		pieces = PieceMap(vertexSize: vertexSize)
	}

	/// Writes `count` vertices from vertex `first`: into the base if the GPU is done with
	/// it, otherwise into `ring` for command buffer `serial`. Returns whether that added a
	/// piece, which must be folded before `serial` is committed.
	func write(first: Int, data: UnsafeRawPointer, count: Int, ring: UploadRing, progress: GPUProgress,
		serial: UInt64) -> Bool {
		precondition(
			first >= 0 && count > 0 && first + count <= vertexCount, "a write stays inside the buffer")

		let vertices = first..<first + count
		let length = count * vertexSize
		guard progress.isIdle(lastUse: lastUse) else {
			let span = ring.upload(data, length: length, serial: serial)
			pieces.add(vertices, storage: span.buffer, offset: span.offset)
			return true
		}

		base.contents().advanced(by: first * vertexSize).copyMemory(from: data, byteCount: length)
		pieces.remove(vertices)
		return false
	}

	/// Copies every piece into the base with `blit`, in command buffer `serial`, and returns
	/// how many it copied.
	func fold(with blit: any MTLBlitCommandEncoder, serial: UInt64) -> Int {
		let folded = pieces.takeAll { piece in
			blit.copy(
				from: piece.storage, sourceOffset: piece.offset, to: base,
				destinationOffset: piece.vertices.lowerBound * vertexSize, size: piece.vertices.count * vertexSize)
		}

		if folded > 0 {
			lastUse = max(lastUse, serial)
		}

		return folded
	}
}

/// An index buffer: the engine's indices, fixed when it is made.
final class IndexBuffer {
	let buffer: any MTLBuffer
	let count: Int
	/// Whether the indices are the engine's quads (0, 1, 2, 2, 3, 0, then 4 more per quad),
	/// so a draw can be split between quads.
	let isQuads: Bool

	/// The corners of one quad's two triangles, as the engine's quad indices repeat them.
	private static let quadCorners: [UInt32] = [0, 1, 2, 2, 3, 0]

	init?(device: any MTLDevice, indices: UnsafePointer<UInt32>, count: Int) {
		guard count > 0 else {
			return nil
		}

		guard let buffer = device.makeBuffer(bytes: indices, length: count * 4, options: .storageModeShared) else {
			return nil
		}

		self.buffer = buffer
		self.count = count
		isQuads = count % 6 == 0 && (0..<count).allSatisfy { index in
			indices[index] == UInt32(4 * (index / 6)) + Self.quadCorners[index % 6]
		}
	}
}
