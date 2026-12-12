import CYRMetal
import Foundation
import Metal
import Testing

@testable import YRMetal

/// An offscreen `Context` with a throwaway shader folder, so a test can draw into it and read the pixels back.
final class GPURig {
	/// The clear colour every framebuffer starts from unless a test asks for another.
	static let black = MTLClearColor(red: 0, green: 0, blue: 0, alpha: 1)

	/// x, y, z, w, then r, g, b, a: the floats of one `TestVertex`.
	static let floatsPerVertex = 8

	/// `position` at offset 0 and `color` at offset 16, the layout of `TestVertex`.
	private static let attributes: [VertexAttribute] = [
		VertexAttribute(name: "position", type: Int32(YRM_ATTRIBUTE_FLOAT), components: 4, offset: 0),
		VertexAttribute(name: "color", type: Int32(YRM_ATTRIBUTE_FLOAT), components: 4, offset: 16)
	]

	/// The pipelines under test. The literal sits in the left margin so the Metal source keeps its own tabs.
	private static let source = """
struct TestVertex
{
	float4 position [[attribute(0)]];
	float4 color [[attribute(1)]];
};

struct TestVaryings
{
	float4 position [[position]];
	float4 color;
};

vertex TestVaryings test_vertex(TestVertex input [[stage_in]], constant YRPass& pass [[buffer(YR_PASS)]])
{
	TestVaryings out;
	out.position = yr_clip_position(input.position, pass);
	out.color = input.color;
	return out;
}

fragment float4 test_solid_fragment(TestVaryings input [[stage_in]])
{
	return input.color;
}

// Samples at the colour's red and green, so a solid quad gives the texel under them.
fragment float4 test_textured_fragment(TestVaryings input [[stage_in]], texture2d<float> Image [[texture(0)]], sampler ImageSampler [[sampler(0)]])
{
	return Image.sample(ImageSampler, input.color.xy);
}
"""

	/// Draws with and reads back from this context.
	let context: Context

	/// Writes each vertex colour straight to the target.
	let solidShader: Shader

	/// Samples `Image` at the vertex colour's red and green channels.
	let texturedShader: Shader

	/// The folder holding the shaders, deleted again in `deinit`.
	private let folder: URL

	/// Copies the engine's shaders next to a generated `test.metal` and opens an offscreen context on them.
	init() throws {
		let temporary = FileManager.default.temporaryDirectory.appendingPathComponent(UUID().uuidString)
		try FileManager.default.createDirectory(at: temporary, withIntermediateDirectories: true)
		folder = temporary

		// The engine's shaders live in the repository beside the sources that use them.
		let repositoryShaders = URL(fileURLWithPath: #filePath)
			.deletingLastPathComponent()
			.deletingLastPathComponent()
			.deletingLastPathComponent()
			.appendingPathComponent("Shaders", isDirectory: true)
		for name in ["common.metal", "clear.metal"] {
			try FileManager.default.copyItem(
				at: repositoryShaders.appendingPathComponent(name),
				to: folder.appendingPathComponent(name))
		}

		try GPURig.source.write(to: folder.appendingPathComponent("test.metal"), atomically: true, encoding: .utf8)

		context = try Context(view: nil, shaderDirectory: folder.path)
		solidShader = try context.makeShader(
			vertexName: "test", fragmentName: "test_solid", stride: 32, attributes: GPURig.attributes)
		texturedShader = try context.makeShader(
			vertexName: "test", fragmentName: "test_textured", stride: 32, attributes: GPURig.attributes)
	}

	/// Leaves nothing of the run behind.
	deinit {
		try? FileManager.default.removeItem(at: folder)
	}

	/// Makes a framebuffer of the given size and binds it, so later draws land in it.
	func framebuffer(width: Int, height: Int, clear: MTLClearColor = GPURig.black) throws -> Framebuffer {
		let framebuffer = try #require(context.makeFramebuffer(width: width, height: height, clearColor: clear))
		context.bind(framebuffer)
		return framebuffer
	}

	/// Two triangles covering the given rectangle in OpenGL clip space.
	static func quad(left: Float, bottom: Float, right: Float, top: Float, z: Float = 0, color: SIMD4<Float>) -> [Float] {
		let corners: [(x: Float, y: Float)] = [
			(left, bottom), (right, bottom), (right, top),
			(left, bottom), (right, top), (left, top),
		]
		return corners.flatMap { [$0.x, $0.y, z, 1, color.x, color.y, color.z, color.w] }
	}

	/// An empty vertex buffer big enough for the given number of 32-byte vertices.
	func buffer(vertexCount: Int) throws -> VertexBuffer {
		try #require(context.makeVertexBuffer(vertexSize: 32, vertexCount: vertexCount))
	}

	/// Copies the vertices into a buffer from its first slot.
	func upload(_ vertices: [Float], to buffer: VertexBuffer) {
		vertices.withUnsafeBufferPointer { pointer in
			context.write(buffer, first: 0, data: pointer.baseAddress, count: vertices.count / Self.floatsPerVertex)
		}
	}

	/// Draws the whole buffer with one shader and at most one texture.
	func draw(_ buffer: VertexBuffer, count: Int, shader: Shader, texture: Texture? = nil) {
		let call = DrawCall(
			shader: shader,
			vertices: buffer,
			indices: nil,
			primitive: Int32(YRM_PRIMITIVE_TRIANGLE_LIST),
			first: 0,
			count: count,
			vertexUniforms: UnsafeRawBufferPointer(start: nil, count: 0),
			fragmentUniforms: UnsafeRawBufferPointer(start: nil, count: 0),
			textureCount: texture == nil ? 0 : 1)
		context.draw(call) { _ in texture }
	}

	/// Uploads and draws the vertices in one go; the solid shader unless another is given.
	func fill(_ vertices: [Float], shader: Shader? = nil, texture: Texture? = nil) throws {
		let count = vertices.count / Self.floatsPerVertex
		let buffer = try buffer(vertexCount: count)
		upload(vertices, to: buffer)
		draw(buffer, count: count, shader: shader ?? solidShader, texture: texture)
	}

	/// Reads the framebuffer back as rows of `[R, G, B, A]` pixels, row 0 (OpenGL's bottom row) first.
	func pixels(of framebuffer: Framebuffer, width: Int, height: Int) throws -> [[[UInt8]]] {
		var bytes = [UInt8](repeating: 0, count: width * height * 4)
		try bytes.withUnsafeMutableBytes { pointer in
			try context.read(framebuffer.color, into: pointer)
		}
		let pixels = stride(from: 0, to: bytes.count, by: 4).map { offset in
			[bytes[offset + 2], bytes[offset + 1], bytes[offset], bytes[offset + 3]]
		}
		return stride(from: 0, to: pixels.count, by: width).map { Array(pixels[$0..<$0 + width]) }
	}
}

/// The renderer's OpenGL behaviour, checked on pixels that really went through Metal.
struct ContextGPUTests {
	/// Opaque colours, which no blending or rounding can change: a pixel holds exactly its quad's.
	private static let red = SIMD4<Float>(1, 0, 0, 1)
	private static let green = SIMD4<Float>(0, 1, 0, 1)
	private static let blue = SIMD4<Float>(0, 0, 1, 1)
	private static let white = SIMD4<Float>(1, 1, 1, 1)

	/// Those colours read back as `[R, G, B, A]` bytes; black is what the framebuffers clear to.
	private static let redPixel: [UInt8] = [255, 0, 0, 255]
	private static let greenPixel: [UInt8] = [0, 255, 0, 255]
	private static let whitePixel: [UInt8] = [255, 255, 255, 255]
	private static let blackPixel: [UInt8] = [0, 0, 0, 255]

	/// A row of `width` pixels of one colour.
	private static func row(_ pixel: [UInt8], width: Int) -> [[UInt8]] {
		Array(repeating: pixel, count: width)
	}

	/// A whole target of one colour.
	private static func filled(_ pixel: [UInt8], width: Int, height: Int) -> [[[UInt8]]] {
		Array(repeating: row(pixel, width: width), count: height)
	}

	/// A bound framebuffer must already hold its clear colour, before anything is drawn into it.
	@Test func bindingAFramebufferClearsItToItsColour() throws {
		let rig = try GPURig()
		let framebuffer = try rig.framebuffer(
			width: 2, height: 2, clear: MTLClearColor(red: 0.2, green: 0.4, blue: 0.6, alpha: 1))

		let pixels = try rig.pixels(of: framebuffer, width: 2, height: 2)
		// The clear colour quantised to bytes, with the alpha left at one.
		let cleared: [UInt8] = [51, 102, 153, 255]
		#expect(pixels == [[cleared, cleared], [cleared, cleared]])

		#expect(rig.context.nextMessage() == nil)
	}

	/// OpenGL keeps the first row in memory at clip-space y = -1, so a quad over the bottom half has to land there.
	@Test func aFramebufferStoresOpenGLsRowOrder() throws {
		let rig = try GPURig()
		let framebuffer = try rig.framebuffer(width: 4, height: 4)

		try rig.fill(GPURig.quad(left: -1, bottom: -1, right: 1, top: 0, color: Self.red))

		let pixels = try rig.pixels(of: framebuffer, width: 4, height: 4)
		let red = Self.row(Self.redPixel, width: 4)
		let black = Self.row(Self.blackPixel, width: 4)
		#expect(pixels == [red, red, black, black])

		#expect(rig.context.nextMessage() == nil)
	}

	/// A fragment at the stored depth has to pass and a farther one has to lose; OpenGL's z of -1 is depth 0.
	@Test func theDepthTestPassesEqualAndRejectsFartherFragments() throws {
		let rig = try GPURig()
		let framebuffer = try rig.framebuffer(width: 2, height: 2)
		rig.context.setDepthTest(true)

		try rig.fill(GPURig.quad(left: -1, bottom: -1, right: 1, top: 1, color: Self.red))
		// The same depth again: equal has to pass, or a quad drawn over an identical one would vanish.
		try rig.fill(GPURig.quad(left: -1, bottom: -1, right: 1, top: 1, z: 0, color: Self.green))
		// Farther than the depth red wrote, so it has to be rejected.
		try rig.fill(GPURig.quad(left: -1, bottom: -1, right: 1, top: 1, z: 0.5, color: Self.blue))

		let afterEqualAndFarther = try rig.pixels(of: framebuffer, width: 2, height: 2)
		#expect(afterEqualAndFarther == Self.filled(Self.greenPixel, width: 2, height: 2))

		// Nearer than the depth red wrote, so it has to win.
		try rig.fill(GPURig.quad(left: -1, bottom: -1, right: 1, top: 1, z: -0.5, color: Self.white))

		let afterNearer = try rig.pixels(of: framebuffer, width: 2, height: 2)
		#expect(afterNearer == Self.filled(Self.whitePixel, width: 2, height: 2))

		#expect(rig.context.nextMessage() == nil)
	}

	/// With the test off every fragment passes and nothing is written to depth, so red's stored depth survives.
	@Test func withTheDepthTestOffEveryFragmentPassesAndDepthStays() throws {
		let rig = try GPURig()
		let framebuffer = try rig.framebuffer(width: 2, height: 2)
		rig.context.setDepthTest(true)

		try rig.fill(GPURig.quad(left: -1, bottom: -1, right: 1, top: 1, color: Self.red))
		rig.context.setDepthTest(false)
		// Behind red's depth but still drawn, because nothing tests it.
		try rig.fill(GPURig.quad(left: -1, bottom: -1, right: 1, top: 1, z: 0.9, color: Self.green))
		rig.context.setDepthTest(true)
		// Now the same fragment would be rejected by the depth red wrote while the test was on.
		try rig.fill(GPURig.quad(left: -1, bottom: -1, right: 1, top: 1, z: 0.5, color: Self.blue))

		let pixels = try rig.pixels(of: framebuffer, width: 2, height: 2)
		#expect(pixels == Self.filled(Self.greenPixel, width: 2, height: 2))

		#expect(rig.context.nextMessage() == nil)
	}

	/// A depth-only clear has to bring the stored depths back without touching the colour already there.
	@Test func aDepthClearMidDrawingResetsOnlyDepth() throws {
		let rig = try GPURig()
		let framebuffer = try rig.framebuffer(width: 2, height: 2)
		rig.context.setDepthTest(true)

		try rig.fill(GPURig.quad(left: -1, bottom: -1, right: 1, top: 1, color: Self.red))
		rig.context.clear(color: false, depth: true)
		// Only the left half is covered now, and it passes because red's depth is gone.
		try rig.fill(GPURig.quad(left: -1, bottom: -1, right: 0, top: 1, z: 0.5, color: Self.green))

		let pixels = try rig.pixels(of: framebuffer, width: 2, height: 2)
		#expect(pixels == [[Self.greenPixel, Self.redPixel], [Self.greenPixel, Self.redPixel]])

		#expect(rig.context.nextMessage() == nil)
	}

	/// A clear obeys the scissor, so only the pixels inside it lose their colour.
	@Test func aClearInsideTheScissorClearsOnlyThere() throws {
		let rig = try GPURig()
		let framebuffer = try rig.framebuffer(width: 4, height: 4)

		try rig.fill(GPURig.quad(left: -1, bottom: -1, right: 1, top: 1, color: Self.green))
		rig.context.setScissor(x: 1, y: 1, width: 2, height: 2)
		rig.context.clear(color: true, depth: false)

		let pixels = try rig.pixels(of: framebuffer, width: 4, height: 4)
		#expect(pixels == [
			[Self.greenPixel, Self.greenPixel, Self.greenPixel, Self.greenPixel],
			[Self.greenPixel, Self.blackPixel, Self.blackPixel, Self.greenPixel],
			[Self.greenPixel, Self.blackPixel, Self.blackPixel, Self.greenPixel],
			[Self.greenPixel, Self.greenPixel, Self.greenPixel, Self.greenPixel]
		])

		#expect(rig.context.nextMessage() == nil)
	}

	/// The scissor's y counts rows from the first row in memory, which is OpenGL's bottom row.
	@Test func theScissorCountsRowsFromOpenGLsBottom() throws {
		let rig = try GPURig()
		let framebuffer = try rig.framebuffer(width: 4, height: 4)

		rig.context.setScissor(x: 0, y: 0, width: 4, height: 1)
		try rig.fill(GPURig.quad(left: -1, bottom: -1, right: 1, top: 1, color: Self.red))

		let pixels = try rig.pixels(of: framebuffer, width: 4, height: 4)
		let black = Self.row(Self.blackPixel, width: 4)
		#expect(pixels == [Self.row(Self.redPixel, width: 4), black, black, black])

		#expect(rig.context.nextMessage() == nil)
	}

	/// A scissor hanging over the edges is clamped to the target instead of being rejected.
	@Test func theScissorIsClampedToTheTarget() throws {
		let rig = try GPURig()
		let framebuffer = try rig.framebuffer(width: 2, height: 2)

		rig.context.setScissor(x: -5, y: -5, width: 100, height: 100)
		try rig.fill(GPURig.quad(left: -1, bottom: -1, right: 1, top: 1, color: Self.red))

		let pixels = try rig.pixels(of: framebuffer, width: 2, height: 2)
		#expect(pixels == Self.filled(Self.redPixel, width: 2, height: 2))

		#expect(rig.context.nextMessage() == nil)
	}

	/// A scissor that leaves no pixel inside the target has to drop the draw instead of drawing everywhere.
	@Test(arguments: [[10, 10, 4, 4], [1, 1, 0, 2], [-6, 0, 4, 4]])
	func aScissorWithNoPixelInsideDrawsNothing(box: [Int]) throws {
		let rig = try GPURig()
		let framebuffer = try rig.framebuffer(width: 4, height: 4)

		rig.context.setScissor(x: box[0], y: box[1], width: box[2], height: box[3])
		try rig.fill(GPURig.quad(left: -1, bottom: -1, right: 1, top: 1, color: Self.red))

		let pixels = try rig.pixels(of: framebuffer, width: 4, height: 4)
		#expect(pixels == Self.filled(Self.blackPixel, width: 4, height: 4))

		#expect(rig.context.nextMessage() == nil)
	}

	/// Rewriting a vertex buffer only changes the draws made after the write.
	@Test func rewritingAVertexBufferKeepsEarlierDraws() throws {
		let rig = try GPURig()
		let framebuffer = try rig.framebuffer(width: 2, height: 2)
		let buffer = try rig.buffer(vertexCount: 6)

		rig.upload(GPURig.quad(left: -1, bottom: -1, right: 0, top: 1, color: Self.red), to: buffer)
		rig.draw(buffer, count: 6, shader: rig.solidShader)
		rig.upload(GPURig.quad(left: 0, bottom: -1, right: 1, top: 1, color: Self.green), to: buffer)
		rig.draw(buffer, count: 6, shader: rig.solidShader)

		let pixels = try rig.pixels(of: framebuffer, width: 2, height: 2)
		#expect(pixels == [[Self.redPixel, Self.greenPixel], [Self.redPixel, Self.greenPixel]])

		#expect(rig.context.nextMessage() == nil)
	}

	/// Rewriting a texture only changes the draws made after the write.
	@Test func rewritingATextureKeepsEarlierDraws() throws {
		let rig = try GPURig()
		let framebuffer = try rig.framebuffer(width: 2, height: 2)
		let texture = rig.context.makeTexture()

		// BGRA bytes, so the red texel is stored as blue, green, red, alpha.
		let redTexel: [UInt8] = [0, 0, 255, 255]
		redTexel.withUnsafeBufferPointer { pointer in
			rig.context.write(texture, bgra: pointer.baseAddress, width: 1, height: 1)
		}
		try rig.fill(
			GPURig.quad(left: -1, bottom: -1, right: 0, top: 1, color: SIMD4<Float>(0.5, 0.5, 0, 1)),
			shader: rig.texturedShader, texture: texture)

		let greenTexel: [UInt8] = [0, 255, 0, 255]
		greenTexel.withUnsafeBufferPointer { pointer in
			rig.context.write(texture, bgra: pointer.baseAddress, width: 1, height: 1)
		}
		try rig.fill(
			GPURig.quad(left: 0, bottom: -1, right: 1, top: 1, color: SIMD4<Float>(0.5, 0.5, 0, 1)),
			shader: rig.texturedShader, texture: texture)

		let pixels = try rig.pixels(of: framebuffer, width: 2, height: 2)
		#expect(pixels == [[Self.redPixel, Self.greenPixel], [Self.redPixel, Self.greenPixel]])

		#expect(rig.context.nextMessage() == nil)
	}
}
