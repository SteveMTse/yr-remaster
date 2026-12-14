import Testing
import Metal
@testable import YRMetal

/// Bytes with a different value at every position, so a test can tell the right ones from the wrong ones.
private func pattern(_ length: Int) -> [UInt8] {
	(0..<length).map { UInt8(truncatingIfNeeded: $0 &* 31 &+ 7) }
}

/// A ring on the real default device, with the progress it shares so a test can complete serials by hand.
private func makeRing(chunkSize: Int = 256, sourceLocation: SourceLocation = #_sourceLocation) throws -> (UploadRing, GPUProgress) {
	let device = try #require(MTLCreateSystemDefaultDevice(), sourceLocation: sourceLocation)

	let progress = GPUProgress()
	return (UploadRing(device: device, progress: progress, chunkSize: chunkSize), progress)
}

/// Uploads a recognisable run of bytes and returns where the ring put them.
@discardableResult
private func upload(_ ring: UploadRing, _ length: Int, serial: UInt64) -> RingSpan {
	let bytes = pattern(length)
	let source = UnsafeMutableRawPointer.allocate(byteCount: length, alignment: UploadRing.alignment)
	defer { source.deallocate() }

	let destination = source.bindMemory(to: UInt8.self, capacity: length)
	for (index, byte) in bytes.enumerated() {
		destination[index] = byte
	}

	return ring.upload(source, length: length, serial: serial)
}

/// The bytes sitting at `span`, read straight back out of the buffer.
private func contents(of span: RingSpan, count: Int) -> [UInt8] {
	let start = span.buffer.contents().advanced(by: span.offset).assumingMemoryBound(to: UInt8.self)
	return (0..<count).map { start[$0] }
}

/// Whether two spans point into the same buffer; a chunk is an object, so identity is what matters.
private func isSameBuffer(_ lhs: any MTLBuffer, _ rhs: any MTLBuffer) -> Bool {
	(lhs as AnyObject) === (rhs as AnyObject)
}

@Test func theUploadedBytesAreAtTheSpanThatIsReturned() throws {
	let (ring, _) = try makeRing()
	let span = upload(ring, 64, serial: 1)

	#expect(contents(of: span, count: 64) == pattern(64))
}

@Test func uploadsOfThirtyTwoBytesFollowEachOtherWithNoGap() throws {
	let (ring, _) = try makeRing()
	let first = upload(ring, 32, serial: 1)
	let second = upload(ring, 32, serial: 2)
	let third = upload(ring, 32, serial: 3)

	let offsets = [first.offset, second.offset, third.offset]
	#expect(offsets == [0, 32, 64])
}

@Test func anUploadStartsAtTheNextMultipleOfSixteen() throws {
	let (ring, _) = try makeRing()
	upload(ring, 20, serial: 1)
	let next = upload(ring, 16, serial: 2)

	#expect(next.offset == 32)
}

@Test func unequalUploadsKeepEachOthersBytes() throws {
	let (ring, _) = try makeRing()
	let spans = [20, 16, 48, 4].map { upload(ring, $0, serial: 1) }

	#expect(spans.map(\.offset) == [0, 32, 48, 96])
	for (span, length) in zip(spans, [20, 16, 48, 4]) {
		#expect(contents(of: span, count: length) == pattern(length))
	}
}

@Test func aFullBusyChunkMovesTheNextUploadToANewChunk() throws {
	let (ring, _) = try makeRing(chunkSize: 256)
	let first = upload(ring, 256, serial: 1)
	let second = upload(ring, 32, serial: 2)

	#expect(ring.chunkCount == 2)
	#expect(!isSameBuffer(first.buffer, second.buffer))
}

@Test func aCompletedChunkTakesTheUploadsBack() throws {
	let (ring, progress) = try makeRing(chunkSize: 256)
	let first = upload(ring, 256, serial: 1)
	upload(ring, 32, serial: 2)

	progress.complete(1)
	upload(ring, 224, serial: 3)
	let back = upload(ring, 32, serial: 4)

	#expect(isSameBuffer(first.buffer, back.buffer))
	#expect(back.offset == 0)
	#expect(ring.chunkCount == 2)
}

@Test func anUploadLongerThanAChunkGetsItsOwnBuffer() throws {
	let (ring, _) = try makeRing(chunkSize: 256)
	upload(ring, 32, serial: 1)
	let large = upload(ring, 1024, serial: 2)

	#expect(large.offset == 0)
	#expect(large.buffer.length >= 1024)
	#expect(ring.chunkCount == 1)
}

@Test func uploadedBytesCountsEveryUpload() throws {
	let (ring, _) = try makeRing(chunkSize: 256)
	upload(ring, 32, serial: 1)
	upload(ring, 20, serial: 2)
	upload(ring, 48, serial: 3)
	upload(ring, 1024, serial: 4)

	#expect(ring.uploadedBytes == 1124)
}
