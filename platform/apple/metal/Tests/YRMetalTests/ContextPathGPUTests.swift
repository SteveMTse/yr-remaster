import CYRMetal
import Metal
import Testing

@testable import YRMetal

/// The context's piece, copy and framebuffer paths, checked on pixels that really went through Metal.
struct ContextPathGPUTests {
	/// Opaque colours, which no blending or rounding can change: a texel holds exactly its quad's.
	private static let red = SIMD4<Float>(1, 0, 0, 1)
	private static let green = SIMD4<Float>(0, 1, 0, 1)
	private static let blue = SIMD4<Float>(0, 0, 1, 1)

	/// Those colours read back as `[R, G, B, A]` bytes.
	private static let redPixel: [UInt8] = [255, 0, 0, 255]
	private static let greenPixel: [UInt8] = [0, 255, 0, 255]
	private static let bluePixel: [UInt8] = [0, 0, 255, 255]
	private static let blackPixel: [UInt8] = [0, 0, 0, 255]

	/// One quad's four vertices in the order the engine's indices use them: left-bottom, right-bottom, right-top,
	/// left-top.
	private static func corners(left: Float, bottom: Float, right: Float, top: Float, color: SIMD4<Float>) -> [Float] {
		let points: [(x: Float, y: Float)] = [
			(left, bottom), (right, bottom), (right, top), (left, top)
		]
		return points.flatMap { [$0.x, $0.y, 0, 1, color.x, color.y, color.z, color.w] }
	}

	/// The engine's quad indices: two triangles per quad, each next quad four vertices further on.
	private static func quadIndexBuffer(_ rig: GPURig, quads: Int) throws -> IndexBuffer {
		var indices = [UInt32]()
		for quad in 0..<quads {
			let base = UInt32(quad * 4)
			indices.append(contentsOf: [base, base + 1, base + 2, base + 2, base + 3, base])
		}
		return try indices.withUnsafeBufferPointer { pointer in
			let start = try #require(pointer.baseAddress)
			return try #require(rig.context.makeIndexBuffer(indices: start, count: indices.count))
		}
	}

	/// Draws the given index range with the solid shader and no texture.
	private static func drawIndexed(_ rig: GPURig, _ buffer: VertexBuffer, indices: IndexBuffer, first: Int, count: Int) {
		let call = DrawCall(
			shader: rig.solidShader,
			vertices: buffer,
			indices: indices,
			primitive: Int32(YRM_PRIMITIVE_TRIANGLE_LIST),
			first: first,
			count: count,
			vertexUniforms: UnsafeRawBufferPointer(start: nil, count: 0),
			fragmentUniforms: UnsafeRawBufferPointer(start: nil, count: 0),
			textureCount: 0)
		rig.context.draw(call) { _ in nil }
	}

	/// Copies the vertices into a buffer from the given slot.
	private static func write(_ rig: GPURig, _ vertices: [Float], to buffer: VertexBuffer, from first: Int) {
		vertices.withUnsafeBufferPointer { pointer in
			rig.context.write(
				buffer, first: first, data: pointer.baseAddress, count: vertices.count / GPURig.floatsPerVertex)
		}
	}

	/// Reads a texture back as rows of `[R, G, B, A]` texels, row 0 (OpenGL's bottom row) first.
	private static func texels(_ rig: GPURig, of texture: Texture, width: Int, height: Int) throws -> [[[UInt8]]] {
		var bytes = [UInt8](repeating: 0, count: width * height * 4)
		try bytes.withUnsafeMutableBytes { pointer in
			try rig.context.read(texture, into: pointer)
		}
		let texels = stride(from: 0, to: bytes.count, by: 4).map { offset in
			[bytes[offset + 2], bytes[offset + 1], bytes[offset], bytes[offset + 3]]
		}
		return stride(from: 0, to: texels.count, by: width).map { Array(texels[$0..<$0 + width]) }
	}

	/// Rewriting vertices that an earlier draw in the pass reads puts them in pieces: that draw
	/// still gets the old vertices, and a later indexed draw gets the new ones, split between
	/// quads. The rewritten quads move to the top row, so both draws show where they read from.
	@Test func indexedQuadsReadEveryVertexFromItsNewestData() throws {
		let rig = try GPURig()
		let framebuffer = try rig.framebuffer(width: 4, height: 2)
		let buffer = try rig.buffer(vertexCount: 16)
		let indices = try Self.quadIndexBuffer(rig, quads: 4)

		var vertices = [Float]()
		for column in 0..<4 {
			let left = -1 + Float(column) * 0.5
			vertices += Self.corners(left: left, bottom: -1, right: left + 0.5, top: 0, color: Self.red)
		}
		Self.write(rig, vertices, to: buffer, from: 0)
		Self.drawIndexed(rig, buffer, indices: indices, first: 0, count: 24)

		Self.write(rig, Self.corners(left: -0.5, bottom: 0, right: 0, top: 1, color: Self.green), to: buffer, from: 4)
		Self.write(rig, Self.corners(left: 0.5, bottom: 0, right: 1, top: 1, color: Self.blue), to: buffer, from: 12)
		#expect(!buffer.pieces.isEmpty)
		Self.drawIndexed(rig, buffer, indices: indices, first: 0, count: 24)

		let pixels = try rig.pixels(of: framebuffer, width: 4, height: 2)
		#expect(pixels[0] == [Self.redPixel, Self.redPixel, Self.redPixel, Self.redPixel])
		#expect(pixels[1] == [Self.blackPixel, Self.greenPixel, Self.blackPixel, Self.bluePixel])
		// Every run holds whole quads, so nothing had to be folded early.
		#expect(rig.context.nextMessage() == nil)
	}

	/// The same for a draw without indices, which splits between triangles.
	@Test func triangleDrawsReadEveryVertexFromItsNewestData() throws {
		let rig = try GPURig()
		let framebuffer = try rig.framebuffer(width: 2, height: 2)
		let buffer = try rig.buffer(vertexCount: 12)

		var vertices = GPURig.quad(left: -1, bottom: -1, right: 0, top: 0, color: Self.red)
		vertices += GPURig.quad(left: 0, bottom: -1, right: 1, top: 0, color: Self.red)
		Self.write(rig, vertices, to: buffer, from: 0)
		rig.draw(buffer, count: 12, shader: rig.solidShader)

		Self.write(rig, GPURig.quad(left: 0, bottom: 0, right: 1, top: 1, color: Self.green), to: buffer, from: 6)
		#expect(!buffer.pieces.isEmpty)
		rig.draw(buffer, count: 12, shader: rig.solidShader)

		let pixels = try rig.pixels(of: framebuffer, width: 2, height: 2)
		#expect(pixels == [[Self.redPixel, Self.redPixel], [Self.blackPixel, Self.greenPixel]])
		#expect(rig.context.nextMessage() == nil)
	}

	/// Once a buffer has pieces, a draw from its base binds the base at the draw's first vertex, so the next such draw
	/// in the pass must move that offset rather than draw the vertices before it again.
	@Test func drawsFromTheBaseAtNewOffsetsReadTheirOwnVertices() throws {
		let rig = try GPURig()
		let framebuffer = try rig.framebuffer(width: 2, height: 2)
		let buffer = try rig.buffer(vertexCount: 12)

		// The left half in red, then the right half: its lower triangle in red and its upper one in blue.
		let triangle = 3 * GPURig.floatsPerVertex
		let right = GPURig.quad(left: 0, bottom: -1, right: 1, top: 1, color: Self.red)[..<triangle]
			+ GPURig.quad(left: 0, bottom: -1, right: 1, top: 1, color: Self.blue)[triangle...]
		Self.write(rig, GPURig.quad(left: -1, bottom: -1, right: 0, top: 1, color: Self.red) + right, to: buffer, from: 0)
		rig.draw(buffer, count: 6, shader: rig.solidShader)

		// Rewriting the left half, which that draw reads, makes a piece, so the next draws go run by run.
		Self.write(rig, GPURig.quad(left: -1, bottom: -1, right: 0, top: 1, color: Self.green), to: buffer, from: 0)
		#expect(!buffer.pieces.isEmpty)
		rig.draw(buffer, first: 6, count: 3, shader: rig.solidShader)
		rig.draw(buffer, first: 9, count: 3, shader: rig.solidShader)

		let pixels = try rig.pixels(of: framebuffer, width: 2, height: 2)
		#expect(pixels == [[Self.redPixel, Self.redPixel], [Self.redPixel, Self.bluePixel]])
		#expect(rig.context.nextMessage() == nil)
	}

	/// A draw that pieces would split inside a quad can't be drawn run by run, so the pieces are
	/// folded into the base first; the earlier draw keeps the old vertices and this one reads the
	/// new ones from the base.
	@Test func aDrawSplittingAQuadFoldsThePiecesIntoTheBase() throws {
		let rig = try GPURig()
		let framebuffer = try rig.framebuffer(width: 2, height: 2)
		let buffer = try rig.buffer(vertexCount: 8)
		let indices = try Self.quadIndexBuffer(rig, quads: 2)

		// Quad 0 spans the bottom row, but its second triangle (corners 2, 3 and 0) covers only
		// the left pixel's centre.
		Self.write(rig, Self.corners(left: -1, bottom: -1, right: 1, top: 0, color: Self.red), to: buffer, from: 0)
		Self.write(rig, Self.corners(left: 0, bottom: -1, right: 1, top: 0, color: Self.red), to: buffer, from: 4)
		Self.drawIndexed(rig, buffer, indices: indices, first: 0, count: 12)

		Self.write(rig, Self.corners(left: 0, bottom: 0, right: 1, top: 1, color: Self.green), to: buffer, from: 4)
		#expect(!buffer.pieces.isEmpty)

		// From index 3 the draw is quad 0's second triangle and then quad 1: no run of whole quads.
		Self.drawIndexed(rig, buffer, indices: indices, first: 3, count: 9)

		let pixels = try rig.pixels(of: framebuffer, width: 2, height: 2)
		#expect(pixels == [[Self.redPixel, Self.redPixel], [Self.blackPixel, Self.greenPixel]])
		let message = try #require(rig.context.nextMessage())
		#expect(message.contains("folded"))
		#expect(buffer.pieces.isEmpty)
	}

	/// A copy has to take what the bound framebuffer holds and give the texture exactly that size.
	@Test func aCopyTakesTheBoundFramebuffersPixels() throws {
		let rig = try GPURig()
		_ = try rig.framebuffer(width: 2, height: 1)
		try rig.fill(GPURig.quad(left: -1, bottom: -1, right: 0, top: 1, color: Self.red))
		try rig.fill(GPURig.quad(left: 0, bottom: -1, right: 1, top: 1, color: Self.green))

		let texture = rig.context.makeTexture()
		rig.context.copy(into: texture, x: 0, y: 0, width: 2, height: 1)

		#expect(texture.current?.width == 2)
		#expect(texture.current?.height == 1)
		#expect(try Self.texels(rig, of: texture, width: 2, height: 1) == [[Self.redPixel, Self.greenPixel]])
	}

	/// Destination texels hanging over the left edge are undefined, but the ones inside still have to land in their
	/// column.
	@Test func aCopyBeyondTheLeftEdgeLeavesOnlyTheOutsideTexelsUndefined() throws {
		let rig = try GPURig()
		_ = try rig.framebuffer(width: 2, height: 1)
		try rig.fill(GPURig.quad(left: -1, bottom: -1, right: 0, top: 1, color: Self.red))
		try rig.fill(GPURig.quad(left: 0, bottom: -1, right: 1, top: 1, color: Self.green))

		let texture = rig.context.makeTexture()
		rig.context.copy(into: texture, x: -1, y: 0, width: 2, height: 1)

		// Texel 0 falls outside the framebuffer and is undefined; texel 1 holds the left pixel.
		let copied = try Self.texels(rig, of: texture, width: 2, height: 1)
		#expect(copied[0][1] == Self.redPixel)
	}

	/// Binding a framebuffer clears it, and that clear has to happen before a copy made straight away.
	@Test func aCopyRightAfterBindingHoldsTheClearColour() throws {
		let rig = try GPURig()
		_ = try rig.framebuffer(width: 1, height: 1, clear: MTLClearColor(red: 0, green: 0, blue: 1, alpha: 1))

		let texture = rig.context.makeTexture()
		rig.context.copy(into: texture, x: 0, y: 0, width: 1, height: 1)

		#expect(try Self.texels(rig, of: texture, width: 1, height: 1) == [[Self.bluePixel]])
	}

	/// A copy must not disturb the target it reads from, so what was drawn before it survives and later draws still
	/// land.
	@Test func drawingAfterACopyKeepsTheEarlierDraws() throws {
		let rig = try GPURig()
		let framebuffer = try rig.framebuffer(width: 2, height: 1)
		try rig.fill(GPURig.quad(left: -1, bottom: -1, right: 0, top: 1, color: Self.red))

		let texture = rig.context.makeTexture()
		rig.context.copy(into: texture, x: 0, y: 0, width: 2, height: 1)

		try rig.fill(GPURig.quad(left: 0, bottom: -1, right: 1, top: 1, color: Self.green))

		let pixels = try rig.pixels(of: framebuffer, width: 2, height: 1)
		#expect(pixels == [[Self.redPixel, Self.greenPixel]])

		#expect(rig.context.nextMessage() == nil)
	}

	/// Forgetting the bound framebuffer makes the window the target, as deleting the bound
	/// framebuffer does in OpenGL: later draws stop landing in it, and binding another works.
	@Test func forgettingTheBoundFramebufferMakesTheWindowTheTarget() throws {
		let rig = try GPURig()
		let forgotten = try rig.framebuffer(width: 1, height: 1)
		try rig.fill(GPURig.quad(left: -1, bottom: -1, right: 1, top: 1, color: Self.red))
		rig.context.forget(forgotten)

		// The rig has no window, so this draw goes nowhere.
		try rig.fill(GPURig.quad(left: -1, bottom: -1, right: 1, top: 1, color: Self.green))

		let next = try rig.framebuffer(width: 1, height: 1)
		try rig.fill(GPURig.quad(left: -1, bottom: -1, right: 1, top: 1, color: Self.blue))

		#expect(try rig.pixels(of: next, width: 1, height: 1) == [[Self.bluePixel]])
		#expect(try rig.pixels(of: forgotten, width: 1, height: 1) == [[Self.redPixel]])
		#expect(rig.context.nextMessage() == nil)
	}
}
