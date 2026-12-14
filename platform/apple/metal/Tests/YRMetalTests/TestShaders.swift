import CYRMetal
import Foundation

@testable import YRMetal

/// A throwaway shader folder: the engine's common and clear shaders beside a generated `test.metal`, whose program
/// writes each vertex's colour, or samples a texture at it. Deleted again once nothing holds it.
final class TestShaders {
	/// Bytes per vertex of the test program: `position`, then `color`, four floats each.
	static let stride = 32

	/// `position` at offset 0 and `color` at offset 16, the layout of `TestVertex`.
	static let attributes: [VertexAttribute] = [
		VertexAttribute(name: "position", type: Int32(YRM_ATTRIBUTE_FLOAT), components: 4, offset: 0),
		VertexAttribute(name: "color", type: Int32(YRM_ATTRIBUTE_FLOAT), components: 4, offset: 16)
	]

	/// The test program. The literal sits in the left margin so the Metal source keeps its own tabs.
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

	/// The folder a context opens.
	let folder: URL

	/// Copies the engine's shaders next to a generated `test.metal`, and `extraSource` into `extra.metal` when given.
	/// The files are compiled as one source, `extra.metal` before `test.metal`, so it declares its own types.
	init(extraSource: String? = nil) throws {
		folder = FileManager.default.temporaryDirectory.appendingPathComponent(UUID().uuidString)
		try FileManager.default.createDirectory(at: folder, withIntermediateDirectories: true)

		let shaders = URL(fileURLWithPath: repositoryShaders, isDirectory: true)
		for name in ["common.metal", "clear.metal"] {
			try FileManager.default.copyItem(at: shaders.appendingPathComponent(name), to: folder.appendingPathComponent(name))
		}

		try TestShaders.source.write(to: folder.appendingPathComponent("test.metal"), atomically: true, encoding: .utf8)
		try extraSource?.write(to: folder.appendingPathComponent("extra.metal"), atomically: true, encoding: .utf8)
	}

	/// Leaves nothing of the run behind.
	deinit {
		try? FileManager.default.removeItem(at: folder)
	}
}
