/// Where the newest data of each vertex of a vertex buffer is, until its pieces are folded
/// into the base buffer (docs/design/metal-renderer.md, "Vertex buffers: a base buffer plus
/// pending pieces"). Pure bookkeeping in vertices and bytes; the vertex buffer copies.
struct PieceMap<Storage: AnyObject> {
	/// Vertices `vertices` are in `storage`, the first of them at byte `offset`.
	struct Piece {
		var vertices: Range<Int>
		var storage: Storage
		var offset: Int
	}

	enum Location {
		case base
		/// In a piece's storage, the run's first vertex at byte `offset`.
		case piece(Storage, offset: Int)
	}

	/// A run of vertices that are all in one place.
	struct Source {
		var vertices: Range<Int>
		var location: Location
	}

	let vertexSize: Int

	/// Sorted, disjoint and none empty.
	private(set) var pieces: [Piece] = []

	init(vertexSize: Int) {
		precondition(vertexSize > 0, "a vertex has at least one byte")
		self.vertexSize = vertexSize
	}

	var isEmpty: Bool {
		pieces.isEmpty
	}

	/// Vertices `vertices` were written to `storage` from byte `offset`, replacing any older
	/// piece's data for them. A piece that continues the one before it, in both vertices and
	/// bytes, is merged with it, so rows written one after another draw as one run.
	mutating func add(_ vertices: Range<Int>, storage: Storage, offset: Int) {
		guard !vertices.isEmpty else {
			return
		}

		let index = cut(vertices)
		var piece = Piece(vertices: vertices, storage: storage, offset: offset)
		var replaced = index..<index
		if index > 0, continues(pieces[index - 1], with: piece) {
			piece = Piece(vertices: pieces[index - 1].vertices.lowerBound..<vertices.upperBound,
				storage: storage, offset: pieces[index - 1].offset)
			replaced = index - 1..<index
		}

		if index < pieces.count, continues(piece, with: pieces[index]) {
			piece.vertices = piece.vertices.lowerBound..<pieces[index].vertices.upperBound
			replaced = replaced.lowerBound..<index + 1
		}

		pieces.replaceSubrange(replaced, with: CollectionOfOne(piece))
	}

	/// Vertices `vertices` were written into the base, so no piece holds them any more.
	mutating func remove(_ vertices: Range<Int>) {
		guard !vertices.isEmpty else {
			return
		}

		_ = cut(vertices)
	}

	/// Calls `body` with every piece, in vertex order, to be folded into the base, then forgets
	/// them all. Returns how many there were.
	mutating func takeAll(_ body: (Piece) -> Void) -> Int {
		let folded = pieces.count
		for piece in pieces {
			body(piece)
		}

		pieces.removeAll(keepingCapacity: true)
		return folded
	}

	/// The runs that make up `vertices`, in order, replacing whatever `sources` held. A draw of
	/// whole primitives of `verticesPerPrimitive` vertices, counted from `vertices.lowerBound`, can
	/// only be split between primitives: false if a run other than the last ends inside one, and
	/// then `sources` holds nothing useful. The caller reuses one array for every draw, so splitting
	/// a draw allocates nothing.
	func sources(of vertices: Range<Int>, verticesPerPrimitive: Int = 1, into sources: inout [Source]) -> Bool {
		sources.removeAll(keepingCapacity: true)
		guard !vertices.isEmpty else {
			return true
		}

		var next = vertices.lowerBound
		for piece in pieces where piece.vertices.overlaps(vertices) {
			let lower = max(piece.vertices.lowerBound, vertices.lowerBound)
			let upper = min(piece.vertices.upperBound, vertices.upperBound)
			if next < lower {
				sources.append(Source(vertices: next..<lower, location: .base))
			}

			let offset = piece.offset + (lower - piece.vertices.lowerBound) * vertexSize
			sources.append(Source(vertices: lower..<upper, location: .piece(piece.storage, offset: offset)))
			next = upper
		}

		if next < vertices.upperBound {
			sources.append(Source(vertices: next..<vertices.upperBound, location: .base))
		}

		let splitsAPrimitive = sources.dropLast().contains {
			($0.vertices.upperBound - vertices.lowerBound) % verticesPerPrimitive != 0
		}

		return !splitsAPrimitive
	}

	/// Removes `vertices` from every piece, in place so that a write allocates nothing, and returns
	/// where a piece holding them would go.
	private mutating func cut(_ vertices: Range<Int>) -> Int {
		guard let first = pieces.firstIndex(where: { $0.vertices.upperBound > vertices.lowerBound }) else {
			return pieces.count
		}

		var last = first
		while last < pieces.count, pieces[last].vertices.lowerBound < vertices.upperBound {
			last += 1
		}

		guard first < last else {
			return first
		}

		// Read before shortening: one piece cut in the middle is both head and tail.
		let head = pieces[first]
		let tail = pieces[last - 1]
		var kept = first
		if head.vertices.lowerBound < vertices.lowerBound {
			pieces[first].vertices = head.vertices.lowerBound..<vertices.lowerBound
			kept += 1
		}

		if tail.vertices.upperBound > vertices.upperBound {
			let skipped = vertices.upperBound - tail.vertices.lowerBound
			let remainder = Piece(vertices: vertices.upperBound..<tail.vertices.upperBound, storage: tail.storage,
				offset: tail.offset + skipped * vertexSize)
			pieces.replaceSubrange(kept..<last, with: CollectionOfOne(remainder))
		} else {
			pieces.removeSubrange(kept..<last)
		}

		return head.vertices.lowerBound < vertices.lowerBound ? first + 1 : first
	}

	private func continues(_ earlier: Piece, with later: Piece) -> Bool {
		earlier.vertices.upperBound == later.vertices.lowerBound && earlier.storage === later.storage
			&& earlier.offset + earlier.vertices.count * vertexSize == later.offset
	}
}
