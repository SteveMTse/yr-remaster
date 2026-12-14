import Metal
import Testing

@testable import YRMetal

/// Writes to a vertex buffer: straight into the base while no command buffer that may still run
/// reads it, into the upload ring as pieces while one may, and folded back by a blit
/// (docs/design/metal-renderer.md, "Updates without hazards"); and which index buffers hold the
/// engine's quads. Every vertex here is eight bytes.
struct VertexBufferTests {
	/// With no command buffer reading the base, a write lands in it at once and leaves no piece
	/// for draws to read.
	@Test func aWriteToAnIdleBufferGoesIntoTheBase() throws {
		let fixture = try Fixture(vertexCount: 6)
		let written = pattern(first: 1, count: 3)

		#expect(try !fixture.write(written, first: 1))
		#expect(fixture.baseBytes(first: 1, count: 3) == written)
		#expect(fixture.buffer.pieces.isEmpty)
	}

	/// While command buffer 1 may still read the base, a write must not touch it: its bytes go to
	/// the ring, and draws read them from there.
	@Test func aWriteToABusyBufferBecomesAPiece() throws {
		let fixture = try Fixture(vertexCount: 8)
		fixture.buffer.lastUse = 1
		let before = fixture.baseBytes(first: 0, count: 8)
		let written = pattern(first: 3, count: 4)

		#expect(try fixture.write(written, first: 3))
		#expect(fixture.baseBytes(first: 0, count: 8) == before)
		var sources: [PieceMap<any MTLBuffer>.Source] = []
		#expect(fixture.buffer.pieces.sources(of: 3..<7, into: &sources))
		guard let source = sources.first else {
			Issue.record("the written vertices are not one run")
			return
		}

		#expect(sources.count == 1)
		#expect(source.vertices == 3..<7)
		guard case .piece(let storage, let offset) = source.location else {
			Issue.record("the written vertices are drawn from the base, not from a piece")
			return
		}

		#expect(bytes(of: storage, offset: offset, count: 4 * bytesPerVertex) == written)
	}

	/// Once the command buffer that read the base completes, rewriting the same vertices goes
	/// into the base and drops the piece, so draws stop reading the older bytes from the ring.
	@Test func aRewriteOnceTheBaseIsIdleReplacesThePiece() throws {
		let fixture = try Fixture(vertexCount: 8)
		fixture.buffer.lastUse = 1
		#expect(try fixture.write(pattern(first: 2, count: 3), first: 2))

		fixture.progress.complete(1)
		// Numbered from elsewhere, so the base can't hold these bytes by chance.
		let rewritten = pattern(first: 40, count: 3)

		#expect(try !fixture.write(rewritten, first: 2, serial: 2))
		#expect(fixture.baseBytes(first: 2, count: 3) == rewritten)
		#expect(fixture.buffer.pieces.isEmpty)
	}

	/// A fold copies every piece into the base on the GPU and leaves none, and the base then
	/// belongs to the fold's command buffer.
	@Test func foldCopiesEveryPieceIntoTheBase() throws {
		let fixture = try Fixture(vertexCount: 8)
		let queue = try #require(fixture.device.makeCommandQueue())
		fixture.buffer.lastUse = 1
		// Vertices 2 to 4 lie between the two ranges, so they stay two pieces.
		let first = pattern(first: 0, count: 2)
		let second = pattern(first: 5, count: 3)
		#expect(try fixture.write(first, first: 0))
		#expect(try fixture.write(second, first: 5))

		let commandBuffer = try #require(queue.makeCommandBuffer())
		let blit = try #require(commandBuffer.makeBlitCommandEncoder())
		#expect(fixture.buffer.fold(with: blit, serial: 2) == 2)
		blit.endEncoding()
		commandBuffer.commit()
		commandBuffer.waitUntilCompleted()

		#expect(fixture.baseBytes(first: 0, count: 2) == first)
		#expect(fixture.baseBytes(first: 5, count: 3) == second)
		#expect(fixture.buffer.pieces.isEmpty)
		#expect(fixture.buffer.lastUse == 2)
	}

	/// OpenGL makes a buffer of no vertices, and the engine asks for one when no voxel model loaded. Metal makes no
	/// empty buffer, so this one holds a vertex's bytes that no write or draw can reach.
	@Test func aVertexBufferOfNoVerticesIsMadeAsOpenGLMakesOne() throws {
		let device = try #require(MTLCreateSystemDefaultDevice())

		let buffer = try #require(VertexBuffer(device: device, vertexSize: bytesPerVertex, vertexCount: 0))
		#expect(buffer.vertexCount == 0)
		#expect(buffer.base.length == bytesPerVertex)
	}

	/// A vertex of no bytes, or fewer than no vertices, is no buffer the engine could use.
	@Test func aVertexBufferNeedsVerticesOfSomeSizeAndNoNegativeCount() throws {
		let device = try #require(MTLCreateSystemDefaultDevice())

		#expect(VertexBuffer(device: device, vertexSize: 0, vertexCount: 8) == nil)
		#expect(VertexBuffer(device: device, vertexSize: bytesPerVertex, vertexCount: -1) == nil)
	}

	/// The engine's quad index buffer is recognised, so draws from it can split between quads,
	/// and it holds exactly the indices given.
	@Test func anIndexBufferOfTheEnginesQuadsIsQuads() throws {
		let device = try #require(MTLCreateSystemDefaultDevice())
		let indices: [UInt32] = [0, 1, 2, 2, 3, 0, 4, 5, 6, 6, 7, 4]
		let buffer = try #require(try makeIndexBuffer(device, indices))

		#expect(buffer.isQuads)
		#expect(buffer.count == 12)
		let stored = UnsafeBufferPointer(
			start: buffer.buffer.contents().assumingMemoryBound(to: UInt32.self), count: buffer.count)
		#expect(Array(stored) == indices)
	}

	/// Splitting between quads is only right for the engine's exact pattern, so anything else is
	/// not quads.
	@Test func otherIndexBuffersAreNotQuads() throws {
		let device = try #require(MTLCreateSystemDefaultDevice())
		// The two triangles of a quad, in another order than the engine's 0, 1, 2, 2, 3, 0.
		let otherOrder = try #require(try makeIndexBuffer(device, [0, 1, 2, 0, 2, 3]))
		// The pattern, but stopping halfway through the second quad.
		let partQuad = try #require(try makeIndexBuffer(device, [0, 1, 2, 2, 3, 0, 4, 5, 6]))

		#expect(!otherOrder.isQuads)
		#expect(!partQuad.isQuads)
	}

	/// An index buffer of no indices is refused, as Metal can't make an empty buffer.
	@Test func anIndexBufferNeedsIndices() throws {
		let device = try #require(MTLCreateSystemDefaultDevice())
		let one: [UInt32] = [0]

		let made = try one.withUnsafeBufferPointer { indices in
			IndexBuffer(device: device, indices: try #require(indices.baseAddress), count: 0)
		}

		#expect(made == nil)
	}
}

private let bytesPerVertex = 8

/// A vertex buffer of eight-byte vertices and the ring and progress its writes need.
private struct Fixture {
	let device: any MTLDevice
	let progress: GPUProgress
	let ring: UploadRing
	let buffer: VertexBuffer

	init(vertexCount: Int) throws {
		let device = try #require(MTLCreateSystemDefaultDevice())
		let progress = GPUProgress()
		self.device = device
		self.progress = progress
		ring = UploadRing(device: device, progress: progress)
		buffer = try #require(VertexBuffer(device: device, vertexSize: bytesPerVertex, vertexCount: vertexCount))
	}

	/// Writes `bytes` from vertex `first` while command buffer `serial` is being encoded; true
	/// when the write became a piece.
	func write(_ bytes: [UInt8], first: Int, serial: UInt64 = 1) throws -> Bool {
		try bytes.withUnsafeBytes { raw in
			buffer.write(first: first, data: try #require(raw.baseAddress), count: bytes.count / bytesPerVertex,
				ring: ring, progress: progress, serial: serial)
		}
	}

	func baseBytes(first: Int, count: Int) -> [UInt8] {
		bytes(of: buffer.base, offset: first * bytesPerVertex, count: count * bytesPerVertex)
	}
}

private func makeIndexBuffer(_ device: any MTLDevice, _ indices: [UInt32]) throws -> IndexBuffer? {
	try indices.withUnsafeBufferPointer { indices in
		IndexBuffer(device: device, indices: try #require(indices.baseAddress), count: indices.count)
	}
}

private func bytes(of storage: any MTLBuffer, offset: Int, count: Int) -> [UInt8] {
	Array(UnsafeRawBufferPointer(start: storage.contents() + offset, count: count))
}

/// The bytes of `count` vertices from vertex `first`, each byte numbered by its place in the
/// whole buffer, so a test can tell which vertices landed where.
private func pattern(first: Int, count: Int) -> [UInt8] {
	(first * bytesPerVertex..<(first + count) * bytesPerVertex).map { UInt8(truncatingIfNeeded: $0) }
}
