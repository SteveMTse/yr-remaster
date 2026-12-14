import CYRMetal
import Testing

/// Answers blue where the pass constants say a framebuffer is the target and green where they say the window is.
private let source = """
struct PassVertex
{
	float4 position [[attribute(0)]];
	float4 color [[attribute(1)]];
};

struct PassVaryings
{
	float4 position [[position]];
	float4 color;
};

vertex PassVaryings pass_vertex(PassVertex input [[stage_in]], constant YRPass& pass [[buffer(YR_PASS)]])
{
	PassVaryings out;
	out.position = yr_clip_position(input.position, pass);
	out.color = input.color;
	return out;
}

fragment float4 pass_fragment(PassVaryings input [[stage_in]], constant YRPass& pass [[buffer(YR_PASS)]])
{
	return pass.clipYSign < 0 ? float4(0, 0, 1, 1) : float4(0, 1, 0, 1);
}
"""

/// The engine's fragment functions read the pass constants to flip `dfdy` in a framebuffer, so a pass must bind them
/// for the fragment stage too, not only for the vertex stage.
@Test func aFragmentFunctionReadingThePassConstantsGetsThem() throws {
	try withFrame(extraSource: source) { context, _, framebuffer in
		let shader = try makeTestShader(context, vertexName: "pass", fragmentName: "pass")
		defer { yrm_shader_destroy(context, shader) }
		try drawQuad(context, shader, color: red)

		#expect(nextMessage(context) == nil)
		let drawn = try pixels(context, ofFramebuffer: framebuffer)
		#expect(drawn == filled(bluePixel))
	}
}
