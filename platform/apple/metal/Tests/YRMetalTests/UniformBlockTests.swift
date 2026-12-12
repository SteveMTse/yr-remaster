import CYRMetal
import Metal
import Testing

@testable import YRMetal

/// `AVeryLongUniform` followed by enough `x`s to make a member's name 64 characters, one more than the engine's
/// interface holds with its NUL.
private let longUniformName = "AVeryLongUniform" + String(repeating: "x", count: 48)

/// `extra.metal`, compiled before `test.metal`, so it declares its own vertex and varyings types. Its four programs
/// take uniforms of every type the engine sets, of a type it can't set, with a name too long, and not in a struct.
/// Each uses every member of its uniforms, or reflection would drop the binding.
private let source = """
struct ExtraVertex
{
	float4 position [[attribute(0)]];
	float4 color [[attribute(1)]];
};

struct ExtraVaryings
{
	float4 position [[position]];
	float4 color;
};

struct EveryType
{
	bool Flag;
	float Scale;
	float2 Offset;
	float3 Tint;
	float4 Mask;
	float4x4 Projection;
};

vertex ExtraVaryings every_type_vertex(ExtraVertex input [[stage_in]], constant YRPass& pass [[buffer(YR_PASS)]],
	constant EveryType& uniforms [[buffer(1)]])
{
	ExtraVaryings out;
	out.position = yr_clip_position(input.position, pass);

	float4 colour = float4(uniforms.Mask.rgb * uniforms.Tint + float3(uniforms.Offset, 0.0), 1.0) * uniforms.Scale;
	colour += uniforms.Projection * float4(colour.xyz, 1.0);
	out.color = uniforms.Flag ? colour : input.color;
	return out;
}

struct BadType
{
	float2x2 Skew;
};

vertex ExtraVaryings bad_type_vertex(ExtraVertex input [[stage_in]], constant YRPass& pass [[buffer(YR_PASS)]],
	constant BadType& uniforms [[buffer(1)]])
{
	ExtraVaryings out;
	out.position = yr_clip_position(input.position, pass);
	out.color = input.color;
	out.color.xy += uniforms.Skew[0] + uniforms.Skew[1];
	return out;
}

struct LongName
{
	float \(longUniformName);
};

vertex ExtraVaryings long_name_vertex(ExtraVertex input [[stage_in]], constant YRPass& pass [[buffer(YR_PASS)]],
	constant LongName& uniforms [[buffer(1)]])
{
	ExtraVaryings out;
	out.position = yr_clip_position(input.position, pass);
	out.color = input.color * uniforms.\(longUniformName);
	return out;
}

vertex ExtraVaryings not_a_struct_vertex(ExtraVertex input [[stage_in]], constant YRPass& pass [[buffer(YR_PASS)]],
	constant float& Scale [[buffer(1)]])
{
	ExtraVaryings out;
	out.position = yr_clip_position(input.position, pass);
	out.color = input.color * Scale;
	return out;
}
"""

/// Makes `vertexName`'s shader on a folder of its own, kept alive until the shader has been made from it.
private func shader(_ vertexName: String) throws -> Shader {
	let shaders = try TestShaders(extraSource: source)
	let context = try Context(view: nil, shaderDirectory: shaders.folder.path)
	return try context.makeShader(vertexName: vertexName, fragmentName: "test_solid", stride: TestShaders.stride,
		attributes: TestShaders.attributes)
}

/// The engine sets a uniform by its name, type and offset, so all six types it knows must be read back in order.
@Test func everyTypeTheEngineSetsIsReadWithItsOffset() throws {
	let made = try shader("every_type")
	let uniforms = made.uniforms

	#expect(uniforms.map(\.name) == ["Flag", "Scale", "Offset", "Tint", "Mask", "Projection"])
	#expect(uniforms.allSatisfy { $0.stage == Int32(YRM_STAGE_VERTEX) })

	let expected: [Int32] = [
		Int32(YRM_UNIFORM_BOOL), Int32(YRM_UNIFORM_FLOAT), Int32(YRM_UNIFORM_FLOAT2),
		Int32(YRM_UNIFORM_FLOAT3), Int32(YRM_UNIFORM_FLOAT4), Int32(YRM_UNIFORM_FLOAT4X4)
	]
	#expect(uniforms.map(\.type) == expected)

	let offsets = uniforms.map(\.offset)
	for (earlier, later) in zip(offsets, offsets.dropFirst()) {
		#expect(earlier < later)
	}

	let last = try #require(uniforms.last)
	#expect(made.vertexBlockSize >= last.offset + 64)
}

/// A member the engine can't set would leave whatever was last in the buffer, so the shader is refused instead.
@Test func aUniformOfATypeTheEngineCantSetIsRefused() throws {
	let error = #expect(throws: RendererError.self) { _ = try shader("bad_type") }

	#expect(error?.description == "uniform Skew has a type the engine can't set")
}

/// The engine's interface holds 64 bytes for a name with its NUL, so a longer one is refused rather than truncated.
@Test func aUniformNameTooLongForTheEngineIsRefused() throws {
	let error = #expect(throws: RendererError.self) { _ = try shader("long_name") }

	#expect(error?.description == "uniform \(longUniformName)'s name is too long for the engine's interface")
}

/// Uniforms that aren't a struct have no members to read names and offsets from, so the shader is refused.
@Test func uniformsThatArentAStructAreRefused() throws {
	let error = #expect(throws: RendererError.self) { _ = try shader("not_a_struct") }

	#expect(error?.description == "the uniforms at buffer 1 aren't a struct")
}
