import CYRMetal
import Testing

// Uniforms drawn through the C API: the engine writes a program's uniforms into one block of bytes per stage, at the
// offsets `yrm_shader_uniform` reports, and hands both blocks to every draw. These tests show those blocks reach the
// shader's `[[buffer(1)]]`.

/// The extra source of these tests: a vertex that scales and shifts each position by its block's uniforms, and a
/// fragment that returns its block's colour. Compiled after `common.metal` and before `test.metal`, so it declares the
/// types it uses itself.
private let source = """
struct ShiftedVertex
{
	float4 position [[attribute(0)]];
	float4 color [[attribute(1)]];
};

struct ShiftedVaryings
{
	float4 position [[position]];
	float4 color;
};

struct Shift
{
	float2 Offset;
	float Scale;
};

struct Tint
{
	float4 Color;
};

vertex ShiftedVaryings shifted_vertex(ShiftedVertex input [[stage_in]], constant YRPass& pass [[buffer(YR_PASS)]],
	constant Shift& uniforms [[buffer(1)]])
{
	ShiftedVaryings out;
	float2 shifted = input.position.xy * uniforms.Scale + uniforms.Offset;
	out.position = yr_clip_position(float4(shifted, input.position.zw), pass);
	out.color = input.color;
	return out;
}

fragment float4 tinted_fragment(ShiftedVaryings input [[stage_in]], constant Tint& uniforms [[buffer(1)]])
{
	return uniforms.Color;
}
"""

/// The blocks a draw of `shader` carries: zeroed to the sizes `yrm_shader_block_size` gives, with each uniform the
/// shader reports stored at its offset in its own stage's block.
private func uniformBlocks(_ context: OpaquePointer, _ shader: OpaquePointer, offset: SIMD2<Float>, scale: Float,
	tint: SIMD4<Float>) throws -> (vertex: [UInt8], fragment: [UInt8]) {
	var vertex = [UInt8](repeating: 0, count: Int(yrm_shader_block_size(context, shader, Int32(YRM_STAGE_VERTEX))))
	var fragment = [UInt8](repeating: 0, count: Int(yrm_shader_block_size(context, shader, Int32(YRM_STAGE_FRAGMENT))))
	for index in 0..<yrm_shader_uniform_count(context, shader) {
		var info = yrm_uniform_info()
		try #require(yrm_shader_uniform(context, shader, index, &info), "no uniform at \(index)")

		let name = withUnsafeBytes(of: info.name) { String(decoding: $0.prefix { $0 != 0 }, as: UTF8.self) }
		let at = Int(info.offset)
		switch (name, info.stage) {
		case ("Offset", Int32(YRM_STAGE_VERTEX)):
			vertex.withUnsafeMutableBytes { $0.storeBytes(of: offset, toByteOffset: at, as: SIMD2<Float>.self) }
		case ("Scale", Int32(YRM_STAGE_VERTEX)):
			vertex.withUnsafeMutableBytes { $0.storeBytes(of: scale, toByteOffset: at, as: Float.self) }
		case ("Color", Int32(YRM_STAGE_FRAGMENT)):
			fragment.withUnsafeMutableBytes { $0.storeBytes(of: tint, toByteOffset: at, as: SIMD4<Float>.self) }
		default:
			Issue.record("no uniform \(name) in stage \(info.stage)")
		}
	}

	return (vertex, fragment)
}

/// Draws `quad` through the shifted program, carrying both uniform blocks with the draw as the engine does.
private func drawShifted(_ context: OpaquePointer, offset: SIMD2<Float>, scale: Float, tint: SIMD4<Float>,
	quad: [Float]) throws {
	let shader = try makeTestShader(context, vertexName: "shifted", fragmentName: "tinted")
	defer { yrm_shader_destroy(context, shader) }

	let buffer = try #require(yrm_vertex_buffer_create(context, Int32(TestShaders.stride), 6))
	defer { yrm_vertex_buffer_destroy(context, buffer) }

	yrm_vertex_buffer_write(context, buffer, 0, quad, 6)
	let blocks = try uniformBlocks(context, shader, offset: offset, scale: scale, tint: tint)
	blocks.vertex.withUnsafeBytes { vertex in
		blocks.fragment.withUnsafeBytes { fragment in
			var call = drawCall(shader, buffer, count: 6)
			call.vertex_uniforms = vertex.baseAddress
			call.vertex_uniforms_size = Int32(vertex.count)
			call.fragment_uniforms = fragment.baseAddress
			call.fragment_uniforms_size = Int32(fragment.count)
			yrm_draw(context, &call)
		}
	}
}

/// The engine sets every uniform in blocks that go with each draw, so each block must reach its stage's buffer 1 at
/// the offsets the renderer reported.
@Test func aDrawsVertexAndFragmentUniformsReachItsShader() throws {
	try withFrame(extraSource: source) { context, _, framebuffer in
		let quad = GPURig.quad(left: -1, bottom: -1, right: 0, top: 1, color: red)
		try drawShifted(context, offset: SIMD2(1, 0), scale: 1, tint: blue, quad: quad)

		#expect(nextMessage(context) == nil)
		let drawn = try pixels(context, ofFramebuffer: framebuffer)
		#expect(drawn == Array(repeating: [blackPixel, blackPixel, bluePixel, bluePixel], count: side))
	}
}

/// Each uniform of a block must arrive, not only its first: the scale sits after the offset.
@Test func aScaleInTheVertexBlockShrinksTheQuad() throws {
	try withFrame(extraSource: source) { context, _, framebuffer in
		let quad = GPURig.quad(left: -1, bottom: -1, right: 1, top: 1, color: red)
		try drawShifted(context, offset: SIMD2(0, 0), scale: 0.5, tint: blue, quad: quad)

		#expect(nextMessage(context) == nil)
		let drawn = try pixels(context, ofFramebuffer: framebuffer)
		#expect(drawn == [[blackPixel, blackPixel, blackPixel, blackPixel],
			[blackPixel, bluePixel, bluePixel, blackPixel],
			[blackPixel, bluePixel, bluePixel, blackPixel],
			[blackPixel, blackPixel, blackPixel, blackPixel]])
	}
}
