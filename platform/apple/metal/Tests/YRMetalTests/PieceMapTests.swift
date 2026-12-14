import Testing
@testable import YRMetal

/// Stands in for a chunk of the upload ring.
private final class Chunk {}

private typealias Map = PieceMap<Chunk>

/// Each source as (vertices, nil for the base or the byte offset in `chunk`).
private func layout(_ sources: [Map.Source]?, in chunk: Chunk) -> [(Range<Int>, Int?)]? {
	sources?.map { source in
		switch source.location {
		case .base:
			(source.vertices, nil)
		case let .piece(storage, offset):
			(source.vertices, storage === chunk ? offset : -1)
		}
	}
}

private func expectLayout(_ map: Map, _ vertices: Range<Int>, in chunk: Chunk, _ expected: [(Range<Int>, Int?)],
	sourceLocation: SourceLocation = #_sourceLocation) {
	let actual = layout(map.sources(of: vertices), in: chunk)
	#expect(actual?.map(\.0) == expected.map(\.0), sourceLocation: sourceLocation)
	#expect(actual?.map(\.1) == expected.map(\.1), sourceLocation: sourceLocation)
}

@Test func aBufferWithoutPiecesIsAllBase() {
	let map = Map(vertexSize: 48)
	expectLayout(map, 0..<100, in: Chunk(), [(0..<100, nil)])
	#expect(map.isEmpty)
}

@Test func aDrawSeesThePieceBetweenTwoRunsOfBase() {
	let chunk = Chunk()
	var map = Map(vertexSize: 48)
	map.add(40..<60, storage: chunk, offset: 4800)

	expectLayout(map, 0..<100, in: chunk, [(0..<40, nil), (40..<60, 4800), (60..<100, nil)])
	expectLayout(map, 50..<70, in: chunk, [(50..<60, 4800 + 10 * 48), (60..<70, nil)])
	expectLayout(map, 60..<70, in: chunk, [(60..<70, nil)])
}

@Test func aNewerWriteWinsOverTheMiddleOfAnOlderPiece() {
	let older = Chunk()
	let newer = Chunk()
	var map = Map(vertexSize: 10)
	map.add(0..<100, storage: older, offset: 0)
	map.add(40..<60, storage: newer, offset: 5000)

	#expect(map.pieces.map(\.vertices) == [0..<40, 40..<60, 60..<100])
	#expect(map.pieces.map(\.offset) == [0, 5000, 600])
	#expect(map.pieces[0].storage === older)
	#expect(map.pieces[1].storage === newer)
	#expect(map.pieces[2].storage === older)
}

@Test func aNewerWriteTrimsTheEndsOfTheOlderPiecesItOverlaps() {
	let older = Chunk()
	let newer = Chunk()
	var map = Map(vertexSize: 10)
	map.add(0..<30, storage: older, offset: 0)
	map.add(50..<80, storage: older, offset: 1000)
	map.add(20..<60, storage: newer, offset: 2000)

	#expect(map.pieces.map(\.vertices) == [0..<20, 20..<60, 60..<80])
	#expect(map.pieces.map(\.offset) == [0, 2000, 1100])
}

@Test func aNewerWriteReplacesTheOlderPiecesItCovers() {
	let older = Chunk()
	let newer = Chunk()
	var map = Map(vertexSize: 10)
	map.add(10..<20, storage: older, offset: 0)
	map.add(30..<40, storage: older, offset: 100)
	map.add(0..<50, storage: newer, offset: 700)

	#expect(map.pieces.map(\.vertices) == [0..<50])
	#expect(map.pieces[0].storage === newer)
}

@Test func rowsWrittenOneAfterAnotherMergeIntoOneRun() {
	let chunk = Chunk()
	var map = Map(vertexSize: 48)
	map.add(0..<8, storage: chunk, offset: 1024)
	map.add(8..<16, storage: chunk, offset: 1024 + 8 * 48)
	map.add(16..<24, storage: chunk, offset: 1024 + 16 * 48)

	#expect(map.pieces.map(\.vertices) == [0..<24])
	#expect(map.pieces.map(\.offset) == [1024])
}

@Test func aWriteThatFillsAGapMergesWithBothNeighbours() {
	let chunk = Chunk()
	var map = Map(vertexSize: 4)
	map.add(0..<4, storage: chunk, offset: 0)
	map.add(8..<12, storage: chunk, offset: 32)
	map.add(4..<8, storage: chunk, offset: 16)

	#expect(map.pieces.map(\.vertices) == [0..<12])
	#expect(map.pieces.map(\.offset) == [0])
}

@Test func runsWhoseBytesDontFollowStaySeparate() {
	let chunk = Chunk()
	var map = Map(vertexSize: 48)
	map.add(0..<8, storage: chunk, offset: 0)
	map.add(8..<16, storage: chunk, offset: 8 * 48 + 16)

	#expect(map.pieces.map(\.vertices) == [0..<8, 8..<16])
}

@Test func runsInDifferentChunksStaySeparate() {
	var map = Map(vertexSize: 48)
	map.add(0..<8, storage: Chunk(), offset: 0)
	map.add(8..<16, storage: Chunk(), offset: 8 * 48)

	#expect(map.pieces.map(\.vertices) == [0..<8, 8..<16])
}

@Test func aWriteIntoTheBaseRemovesThoseVerticesFromThePieces() {
	let chunk = Chunk()
	var map = Map(vertexSize: 10)
	map.add(0..<100, storage: chunk, offset: 0)
	map.remove(30..<50)

	expectLayout(map, 0..<100, in: chunk, [(0..<30, 0), (30..<50, nil), (50..<100, 500)])
}

@Test func emptyWritesChangeNothing() {
	let chunk = Chunk()
	var map = Map(vertexSize: 10)
	map.add(0..<10, storage: chunk, offset: 0)
	map.add(5..<5, storage: Chunk(), offset: 999)
	map.remove(3..<3)

	#expect(map.pieces.map(\.vertices) == [0..<10])
	#expect(map.sources(of: 4..<4)?.isEmpty == true)
}

@Test func takingThePiecesForAFoldForgetsThem() {
	let chunk = Chunk()
	var map = Map(vertexSize: 10)
	map.add(0..<10, storage: chunk, offset: 0)
	map.add(20..<30, storage: chunk, offset: 256)

	let folded = map.takeAll()

	#expect(folded.map(\.vertices) == [0..<10, 20..<30])
	#expect(map.isEmpty)
	expectLayout(map, 0..<30, in: chunk, [(0..<30, nil)])
}

@Test func aQuadDrawSplitsOnlyBetweenQuads() {
	let chunk = Chunk()
	var map = Map(vertexSize: 48)
	map.add(8..<16, storage: chunk, offset: 0)
	#expect(map.sources(of: 0..<24, verticesPerPrimitive: 4)?.count == 3)

	map.add(18..<20, storage: chunk, offset: 4096)
	#expect(map.sources(of: 0..<24, verticesPerPrimitive: 4) == nil)
	#expect(map.sources(of: 0..<16, verticesPerPrimitive: 4)?.count == 2)
}

@Test func aTriangleDrawCountsItsPrimitivesFromItsFirstVertex() {
	let chunk = Chunk()
	var map = Map(vertexSize: 16)
	map.add(5..<11, storage: chunk, offset: 0)

	#expect(map.sources(of: 2..<14, verticesPerPrimitive: 3)?.map(\.vertices) == [2..<5, 5..<11, 11..<14])
	#expect(map.sources(of: 0..<12, verticesPerPrimitive: 3) == nil)
}
