// The engine's glsl/model.vert and glsl/model.frag, in MSL. Keep them in step: the
// parity test compares frames drawn with each (docs/design/metal-renderer.md, "Shaders").

struct ModelVertexIn
{
	float3 aVertexPosition [[attribute(0)]];
	float4 aVertexTexCoord [[attribute(1)]];
	float2 aVertexTexMetadata [[attribute(2)]];
};

struct ModelVertexUniforms
{
	float4x4 View;
	float4x4 TransformMatrix;
};

struct ModelVaryings
{
	float4 position [[position]];
	float4 vTexCoord;
	float4 vChannelMask;
	float4 vNormalsMask;
};

float4 DecodeMask(float x)
{
	if (x > 0.0)
		return (x > 0.5) ? float4(1,0,0,0) : float4(0,1,0,0);
	else
		return (x < -0.5) ? float4(0,0,0,1) : float4(0,0,1,0);
}

vertex ModelVaryings model_vertex(ModelVertexIn in [[stage_in]], constant ModelVertexUniforms& uniforms [[buffer(YR_UNIFORMS)]], constant YRPass& pass [[buffer(YR_PASS)]])
{
	ModelVaryings out;
	out.position = yr_clip_position(uniforms.View * uniforms.TransformMatrix * float4(in.aVertexPosition, 1.0), pass);
	out.vTexCoord = in.aVertexTexCoord;
	out.vChannelMask = DecodeMask(in.aVertexTexMetadata.x);
	out.vNormalsMask = DecodeMask(in.aVertexTexMetadata.y);

	return out;
}

struct ModelFragmentUniforms
{
	float2 Palettes;
	float PaletteRows;
	float4 LightDirection;
	float3 AmbientLight;
	float3 DiffuseLight;
};

fragment float4 model_fragment(ModelVaryings in [[stage_in]], constant ModelFragmentUniforms& uniforms [[buffer(YR_UNIFORMS)]], texture2d<float> Palette [[texture(0)]], sampler PaletteSampler [[sampler(0)]], texture2d<float> DiffuseTexture [[texture(1)]], sampler DiffuseTextureSampler [[sampler(1)]])
{
	float4 x = DiffuseTexture.sample(DiffuseTextureSampler, in.vTexCoord.xy);
	float4 color = Palette.sample(PaletteSampler, float2(dot(x, in.vChannelMask), (uniforms.Palettes.x + 0.5) / uniforms.PaletteRows));
	if (color.a < 0.01)
		discard_fragment();

	float4 y = DiffuseTexture.sample(DiffuseTextureSampler, in.vTexCoord.zw);
	float4 normal = (2.0 * Palette.sample(PaletteSampler, float2(dot(y, in.vNormalsMask), (uniforms.Palettes.y + 0.5) / uniforms.PaletteRows)) - 1.0);
	float3 intensity = uniforms.AmbientLight + uniforms.DiffuseLight * max(dot(normal, uniforms.LightDirection), 0.0);

	return float4(intensity * color.rgb, color.a);
}
